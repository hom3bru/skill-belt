"""Fetch donor files at a pin and print them with line numbers, so whole-file reads do not depend on the caller.

usage: python -B fetch_donor.py (--repo OWNER/NAME --sha SHA | --root DIR) PATH[:A-B[,C-D]] ...

A file within both limits (250 lines, 16000 bytes) is printed whole, whatever ranges were asked for.
A larger file is printed as an outline (one line per top-level definition or method) plus the asked ranges.
Each file ends with a COVERAGE line; a file that cannot be fetched prints FETCH-FAIL and exits 2 at the end.
Read-only unless the orchestrator supplies a run-local --cache directory.
"""
import argparse, re, sys, urllib.parse, urllib.request
from pathlib import Path
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor

_spec = importlib.util.spec_from_file_location("fast_evidence", Path(__file__).with_name("fast_evidence.py"))
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

MAX_LINES, MAX_BYTES = 250, 16000
MD_EXTS = {".md", ".markdown", ".mdx"}
MD_HEADING, MD_FENCE = re.compile(r"^#{1,6} "), re.compile(r"^\s{0,3}(`{3,}|~{3,})")
OUTLINE = re.compile(
    r"^\s{0,4}(?:(?:export|default|async|public|private|protected|static|abstract|"
    r"declare|override|readonly|unsafe|const|pub(?:\([^)]*\))?)\s+)*"
    r"(?:(?:def|class|fn|struct|enum|trait|interface|mod)\s+|function\b|impl\b|"
    r"type\s+\w+(?:<[^>]*>)?\s*=|"
    r"(?:const|let|var)\s+\w+(?:\s*:[^=]+)?\s*=\s*(?:async\s+)?(?:<[^>]*>\s*)?(?:\(|function\b)|"
    r"(?!(?:if|for|while|switch|catch|with)\b)[A-Za-z_]\w*\([^;]*\)\s*(?::[^;{]+)?\{\s*$)"
)


def parse_spec(spec):
    """'path:1-50,80-99' -> (path, [(1, 50), (80, 99)]); a Windows drive colon is not a range separator."""
    path, _, tail = spec.rpartition(":")
    if not path or (len(path) == 1 and path.isalpha()) or not re.fullmatch(r"\d+-\d+(,\d+-\d+)*", tail):
        return spec, []
    ranges = [tuple(int(n) for n in part.split("-")) for part in tail.split(",")]
    return (spec, []) if any(a < 1 or a > b for a, b in ranges) else (path, ranges)


def load(source, path):
    if source["root"]:
        root = Path(source["root"]).resolve(strict=True)
        file = (root / path).resolve(strict=True)
        if not file.is_relative_to(root):
            raise ValueError("outside source root")
        return file.read_bytes()
    rel = urllib.parse.quote(path.replace("\\", "/").lstrip("/"), safe="/")
    url = f"https://raw.githubusercontent.com/{source['repo']}/{source['sha']}/{rel}"
    def read():
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.read()
    return ev.capture(source.get("cache"), f"blob:{source['repo']}@{source['sha']}:{path}", read)


def split_lines(text):
    """Split only on LF/CRLF so form feeds or U+2028/U+2029 do not shift physical line numbers."""
    if not text:
        return []
    text = text.replace("\r\n", "\n")
    return (text[:-1] if text.endswith("\n") else text).split("\n")


def outline_lines(path, lines):
    if Path(path).suffix.lower() not in MD_EXTS:
        return {i for i, line in enumerate(lines, 1) if OUTLINE.match(line)}
    keep, fence = set(), None
    for i, line in enumerate(lines, 1):
        match = MD_FENCE.match(line)
        if match:
            tok = match.group(1)
            if fence is None:
                fence = (tok[0], len(tok))
            elif tok[0] == fence[0] and len(tok) >= fence[1] and line.strip() == tok:
                fence = None
        elif fence is None and MD_HEADING.match(line):
            keep.add(i)
    return keep


def render(path, data, ranges, receipt=None):
    """Return (text, printed_line_count, total_line_count, mode)."""
    lines = split_lines(data.decode("utf-8", errors="replace"))
    total = len(lines)
    whole = total <= MAX_LINES and len(data) <= MAX_BYTES
    if whole:
        keep, mode = set(range(1, total + 1)), "whole"
    else:
        keep = outline_lines(path, lines)
        for start, end in ranges:
            keep.update(range(max(1, start), min(total, end) + 1))
        mode = "outline+ranges"
    if receipt is not None:
        receipt.update(sha256=ev.digest(data), lines=ev.line_ranges(keep), total=total)
    out, previous = [f"=== {path} ({total} lines, {len(data)} bytes, {mode})"], 0
    for i in sorted(keep):
        if i != previous + 1:
            out.append("   ...")
        out.append(f"{i:5}: {lines[i - 1]}")
        previous = i
    if previous != total:
        out.append("   ...")
    out.append(f"COVERAGE {path}: printed {len(keep)} of {total} lines ({mode})")
    return "\n".join(out), len(keep), total, mode


def block(source, path, data, ranges):
    receipt = {"source": source, "path": path, "ranges": ranges}
    text, printed, total, _ = render(path, data, ranges, receipt)
    receipt["display_sha256"] = ev.digest(text.encode())
    return text + "\nAA-EVIDENCE " + json.dumps(receipt, sort_keys=True), printed, total


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo")
    parser.add_argument("--sha")
    parser.add_argument("--root")
    parser.add_argument("--cache")
    parser.add_argument("--needs")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--sweep", type=int, default=0, help="additional independent inventory picks")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    parser.add_argument("specs", nargs="*")
    args = parser.parse_args(argv)
    if args.root and (args.repo or args.sha):
        parser.error("choose one source")
    if not args.root and not (args.repo and args.sha):
        parser.error("give --root, or both --repo and --sha")
    if not args.specs and not args.needs:
        parser.error("name files or provide --needs")
    if args.limit < 1:
        parser.error("positive limit required")
    if args.needs and not args.needs.strip():
        parser.error("empty needs")
    if args.sweep < 0 or (args.sweep and not args.needs):
        parser.error("--sweep requires --needs and a nonnegative count")
    source = vars(args)
    identity = str(Path(args.root).resolve()) if args.root else ev.pinned(args.repo, args.sha)
    requests, paths, failed = {}, [], False
    for spec in args.specs:
        path, ranges = parse_spec(spec)
        requests.setdefault(path, []).extend(ranges)
    if args.needs:
        if args.root or not args.cache:
            parser.error("automatic reads require a pinned repository and --cache from discovery")
        def missing():
            raise ValueError("run discovery first")
        tree = json.loads(ev.capture(args.cache, "tree:" + identity, missing))
        if tree.get("sha") != args.sha:
            raise ValueError("tree does not match requested pin")
        blobs = {t["path"]: t["sha"] for t in tree["tree"] if t["type"] == "blob"}
        paths = ev.source_paths(tree)
        if tree.get("truncated") or not paths:
            print("PARTIAL inventory: incomplete tree or no supported source files")
            failed = True
        for path in ev.select(paths, args.needs, args.limit):
            requests.setdefault(path, [])
        if args.sweep:
            for path in ev.sweep(paths, requests, args.sweep):
                requests[path] = []

    def fetch(path):
        try:
            if any(part in ("", ".", "..") for part in path.replace("\\", "/").split("/")) or any(
                    ord(c) < 32 for c in path):
                raise ValueError("invalid path")
            if args.needs and path not in blobs:
                raise ValueError("not in pinned tree")
            data = load(source, path)
            if args.needs:
                if ev.blob_id(data) != blobs[path]:
                    raise ValueError("pinned tree blob mismatch")
            return data, None
        except Exception as error:
            return None, str(error) or "file not in pinned tree"

    followed = set()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for wave in (list(requests), followed):
            batch = sorted(wave)
            for path, (data, error) in zip(batch, pool.map(fetch, batch)):
                if error:
                    print(f"FETCH-FAIL {path}: {error}")
                    failed = True
                    continue
                ranges = requests.get(path, [])
                if ranges:
                    total = len(split_lines(data.decode("utf-8", errors="replace")))
                    if any(a > total for a, _ in ranges):
                        print("PARTIAL requested range starts beyond file:", path)
                        failed = True
                if args.needs:
                    lines = split_lines(data.decode("utf-8", errors="replace"))
                    terms = ev.tokens(args.needs) - set("for the and are with that this from its".split())
                    matches = [i for i, line in enumerate(lines, 1) if ev.tokens(line) & terms]
                    ranges = ranges + [(max(1, n - 6), min(len(lines), n + 6)) for n in matches[:6]]
                    if wave is not followed:
                        followed.update(set(ev.dependencies(path, "\n".join(lines), paths)) - requests.keys())
                text, printed, total = block(identity, path, data, ranges)
                print(text)
                if printed == 0 and total:
                    failed = True
                    print("PARTIAL no lines selected, request explicit ranges")
            if wave is not followed and len(followed) > args.limit:
                ranked = ev.select(followed, args.needs, args.limit)
                print("UNREAD imports", json.dumps(sorted(followed - set(ranked))))
                followed.intersection_update(ranked)
                failed = True
    if args.needs:
        remaining = set(paths) - requests.keys() - followed
        print("UNSELECTED", len(remaining), "source paths; consult pinned tree for remaining reads")
    return 2 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"invalid evidence input: {error}")
