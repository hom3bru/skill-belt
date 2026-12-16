"""Pack selected pinned source into bounded reads and reconcile Claude Read receipts.

Selection is a trusted, frozen {owner/repo@sha: [path,...]} manifest.
Only trusted host events count. Delivery proves neither attention nor a verdict.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path
import re
import sys

import fast_evidence as ev
from fetch_donor import split_lines


def _missing():
    raise ValueError("missing capture")


def packets(cache, selection, byte_limit=28000, line_limit=650):
    """Reconstruct from immutable blobs on both publication and verification."""
    if not isinstance(selection, dict) or not selection or byte_limit < 1 or line_limit < 2:
        raise ValueError("empty selection or invalid bounds")
    result, rows, gaps = {}, [], {}
    size = 0

    def finish():
        nonlocal size
        if rows:
            data = payload(rows)
            result[ev.digest(data) + ".txt"] = rows.copy()
            rows.clear()
            size = 0

    for source, paths in sorted(selection.items()):
        repo, pin = source.split("@")
        ev.pinned(repo, pin)
        if not isinstance(paths, list) or not paths or any(not isinstance(p, str) or not p for p in paths):
            raise ValueError("expected selected paths")
        tree = json.loads(ev.capture(cache, "tree:" + source, _missing))
        if tree["sha"] != pin:
            raise ValueError("wrong tree pin")
        if tree.get("truncated"):
            gaps[source] = "truncated tree"
        blobs = {r["path"]: r["sha"] for r in tree["tree"] if r["type"] == "blob"}
        for path in sorted(set(paths)):
            key = source + ":" + path
            if path not in blobs:
                gaps[key] = "not in tree"
                continue
            try:
                data = ev.capture(cache, "blob:" + key, _missing)
            except (OSError, ValueError) as exc:
                gaps[key] = str(exc)
                continue
            if ev.blob_id(data) != blobs[path]:
                raise ValueError("blob mismatch " + key)
            try:
                lines = split_lines(data.decode("utf8"))
            except UnicodeDecodeError:
                gaps[key] = "non-UTF8 data"
                continue
            if not lines:
                gaps[key] = "empty file"
                continue
            for n, line in enumerate(lines, 1):
                header = "=== " + json.dumps(key, ensure_ascii=False)
                text = f"{n:5}: {line}"
                cost = len(text.encode()) + 1
                overhead = len(header.encode()) + 1
                if cost + overhead > byte_limit:
                    gaps[key] = "line exceeds packet size"
                    continue
                new = not rows or rows[-1][0] != key
                if size + cost + overhead * new > byte_limit or len(rows) + 1 + new > line_limit:
                    finish()
                    new = True
                if new:
                    rows.append((key, 0, header))
                    size += overhead
                rows.append((key, n, text))
                size += cost
    finish()
    return result, gaps


def payload(rows):
    return ("\n".join(row[2] for row in rows) + "\n").encode()


def publish(folder, batches):
    if folder.exists() or folder.is_symlink() or not batches:
        raise ValueError("need a fresh destination and nonempty packets")
    folder.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(dir=folder.parent, prefix=".pending-"))
    for name, rows in batches.items():
        (staging / name).write_bytes(payload(rows))
    staging.rename(folder)


def observed(folder, batches, logs):
    """Map exact numbered Read results back to source lines. Never trust printed receipts."""
    def normal(name):
        if not isinstance(name, str) or not name:
            return None
        return Path(os.path.abspath(folder.parent / name))

    files = {}
    for name, rows in batches.items():
        path = (folder / name).absolute()
        if path.is_symlink() or path.read_bytes() != payload(rows):
            raise ValueError("packet changed")
        files[Path(os.path.abspath(path))] = name
    seen = {}
    for log in logs:
        calls = {}
        with Path(log).open(encoding="utf-8-sig") as stream:
            for raw in stream:
                if not raw.strip():
                    continue
                event = json.loads(raw)
                if not isinstance(event, dict) or not isinstance(event.get("message"), dict):
                    continue
                blocks = event["message"].get("content")
                if not isinstance(blocks, list):
                    continue
                for block in blocks:
                    if not isinstance(block, dict):
                        continue
                    if (event.get("type") == "assistant" and block.get("type") == "tool_use"
                            and block.get("name") == "Read"):
                        call, args = block.get("id"), block.get("input")
                        if not isinstance(call, str) or not call or not isinstance(args, dict):
                            raise ValueError("invalid Read call")
                        if call in calls:
                            raise ValueError("duplicate Read id")
                        calls[call] = files.get(normal(args.get("file_path")))
                    if (event.get("type") != "user" or block.get("type") != "tool_result"
                            or block.get("is_error") or not isinstance(block.get("content"), str)):
                        continue
                    name = calls.pop(block.get("tool_use_id"), None)
                    if not name:
                        continue
                    result = event.get("tool_use_result")
                    if not isinstance(result, dict) or result.get("type") != "text":
                        continue
                    data = result.get("file")
                    if not isinstance(data, dict) or files.get(normal(data.get("filePath"))) != name:
                        continue
                    rows = batches[name]
                    for line in block["content"].replace("\r\n", "\n").split("\n"):
                        match = re.fullmatch(r" *(\d+)(?:\t|→)(.*)", line)
                        if match and 1 <= (pos := int(match[1])) <= len(rows):
                            key, n, wanted = rows[pos-1]
                            if n and wanted == match[2]:
                                seen.setdefault(key, set()).add(n)
    return seen


def reconcile(batches, gaps, seen):
    pending = {}
    for name, rows in batches.items():
        missing = [i for i, (key, n, _) in enumerate(rows, 1)
                   if n and n not in seen.get(key, set())]
        if missing:
            pending[name] = ev.line_ranges(missing)
    return {"complete": bool(batches) and not gaps and not pending,
            "unavailable": gaps, "pending": pending}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache")
    parser.add_argument("selection", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--logs", nargs="+")
    args = parser.parse_args()
    try:
        batches, gaps = packets(args.cache, json.loads(args.selection.read_bytes()))
        if not args.logs and not gaps:
            publish(args.folder, batches)
        seen = observed(args.folder, batches, args.logs) if args.logs else {}
        report = reconcile(batches, gaps, seen)
        print(json.dumps(report, sort_keys=True))
        return 0 if report["complete"] else 2
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print("INCOMPLETE:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
