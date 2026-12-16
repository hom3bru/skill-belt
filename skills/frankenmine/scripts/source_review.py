"""Reconcile decision-critical source reads. Never retain the host transcript."""
from collections import defaultdict
from pathlib import Path
import re

import frankenmine as fm


def plan(run):
    evidence = {e["id"]: e for e in run["evidence"] if e.get("type") != "video-frame"}
    candidates = {c["id"]: c for c in run["candidates"]}
    critical = {i for c in candidates.values() if c["phase"] in ("selected", "design-reviewed")
                for i in c["evidence"] if i in evidence}
    findings = run["source_review"]["findings"]
    seen = set()
    linked = set()
    for row in findings:
        name, ident = row["id"], row["evidence"]
        if name in seen or not name.strip() or fm.text_issue(row["mechanism"]):
            raise ValueError("duplicate or incomplete finding " + name)
        seen.add(name)
        if ident not in evidence:
            raise ValueError(name + ": missing source evidence")
        critical.add(ident)
        if row["action"] == "link":
            c = candidates.get(row.get("candidate"))
            if not c or ident not in c["evidence"] or c["donor"] != evidence[ident]["donor"]:
                raise ValueError(name + ": candidate must cite this donor evidence")
            linked.add((c["id"], ident))
        elif "candidate" in row or fm.text_issue(row.get("reason", "")):
            raise ValueError(name + ": decline or defer needs a reason and no candidate")
    for c in candidates.values():
        if c["phase"] in ("selected", "design-reviewed"):
            for ident in c["evidence"]:
                if ident in evidence and (c["id"], ident) not in linked:
                    raise ValueError(c["id"] + ": untraced source " + ident)
    return [evidence[i] for i in sorted(critical)]


def fingerprint(e):
    return fm.digest(fm.encode([e[k] for k in ("donor", "revision", "path", "sha256",
                                                "start_line", "end_line")]).encode())


def receipt(review, root):
    if "receipt" not in review:
        return set()
    ref = review["receipt"]
    data = fm.local_bytes(root, ref["path"])
    if fm.digest(data) != ref["sha256"]:
        raise ValueError("read receipt hash mismatch")
    proof = fm.parse_json_bytes(data)
    if (not isinstance(proof, dict) or proof.get("format") != "frankenmine-reads-1"
            or not isinstance(proof.get("complete"), list)
            or any(not isinstance(k, str) or not re.fullmatch("[a-f0-9]{64}", k) for k in proof["complete"])):
        raise ValueError("invalid read receipt")
    return set(proof["complete"])


def checked(run, root):
    proof = receipt(run["source_review"], root)
    missing = [e["id"] for e in plan(run) if fingerprint(e) not in proof]
    if missing:
        raise ValueError("missing verified source ranges: " + ", ".join(missing))


def path_key(value):
    if isinstance(value, str) and Path(value).is_absolute():
        return Path(value).resolve()


def observe(log, files, needed, seen):
    calls, ids = {}, set()
    with log.open("rb") as stream:
        while raw := stream.readline(fm.LIMIT + 1):
            if len(raw) > fm.LIMIT:
                raise ValueError("oversized host event")
            if not raw.strip():
                continue
            event = fm.parse_json_bytes(raw)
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
                    key, args = block.get("id"), block.get("input")
                    if not isinstance(key, str) or not key or key in ids or not isinstance(args, dict):
                        raise ValueError("invalid or repeated Read id")
                    ids.add(key)
                    calls[key] = path_key(args.get("file_path"))
                key = block.get("tool_use_id")
                if event.get("type") != "user" or block.get("type") != "tool_result" or not isinstance(key, str):
                    continue
                path = calls.pop(key, None)
                result = event.get("tool_use_result")
                if (path not in files or block.get("is_error") or not isinstance(result, dict)
                        or result.get("type") != "text" or not isinstance(result.get("file"), dict)
                        or path_key(result["file"].get("filePath")) != path
                        or not isinstance(block.get("content"), str)):
                    continue
                for line in block["content"].replace("\r\n", "\n").split("\n"):
                    match = re.fullmatch(r" *([0-9]{1,9})(?:\t|→)(.*)", line)
                    if match and (n := int(match[1])) in needed[path] and files[path][n-1] == match[2]:
                        seen[path].add(n)


def audit(run, root, logs):
    if "source_review" not in run:
        raise ValueError("declare source_review findings first")
    cache = receipt(run["source_review"], root)
    files, hashes, entries = {}, {}, {}
    needed, seen = defaultdict(set), defaultdict(set)
    revisions = {d["id"]: d["revision"] for d in run["donors"]}
    complete = set()
    for e in plan(run):
        path = root.resolve() / e["snapshot"]
        if path not in files:
            raw = fm.local_bytes(root, e["snapshot"])
            hashes[path] = fm.digest(raw)
            files[path] = raw.decode("utf-8").splitlines()
        if (hashes[path] != e["sha256"] or revisions.get(e["donor"]) != e["revision"]
                or not 1 <= e["start_line"] <= e["end_line"] <= len(files[path])):
            raise ValueError(e["id"] + ": stale or invalid source range")
        key = fingerprint(e)
        if key in cache:
            complete.add(key)
            continue
        numbers = range(e["start_line"], e["end_line"] + 1)
        entries[key] = (path, numbers)
        needed[path].update(numbers)
    for log in logs:
        observe(log, files, needed, seen)
    for key, (path, numbers) in entries.items():
        if all(n in seen[path] for n in numbers):
            complete.add(key)
    pending = []
    for path, lines in needed.items():
        for n in sorted(lines - seen[path]):
            if (pending and pending[-1]["path"] == str(path) and pending[-1]["end"] == n - 1
                    and n - pending[-1]["start"] < 200):
                pending[-1]["end"] = n
            else:
                pending.append(dict(path=str(path), start=n, end=n))
    return dict(format="frankenmine-reads-1", complete=sorted(complete)), pending
