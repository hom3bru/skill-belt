"""Audit complete, captured fetch_donor output against run-local pinned bytes.

An exact display is evidence of emitted lines, never of model attention. Pass a
review JSON to validate source-only hits and list all still requiring disposition.
"""
import argparse
import json
import sys
from pathlib import Path

import fetch_donor as fetch
import fast_evidence as ev


def missing():
    raise ValueError("missing capture")


def check(cache, repo, sha, output, expected, review=None):
    source = ev.pinned(repo, sha)
    tree = json.loads(ev.capture(cache, "tree:" + source, missing))
    if tree.get("sha") != sha:
        raise ValueError("tree does not match requested commit")
    blobs = {t["path"]: t["sha"] for t in tree["tree"] if t["type"] == "blob"}
    emitted, hashes = {}, {}
    # Rebuild each displayed block from pinned bytes. A donor line cannot mint a receipt.
    cursor = 0
    for line in output.split("\n"):
        if line.startswith("AA-EVIDENCE "):
            rec = json.loads(line[len("AA-EVIDENCE "):])
            path = rec["path"]
            if rec["source"] != source or path not in blobs:
                raise ValueError("wrong pin or path")
            data = ev.capture(cache, f"blob:{source}:{path}", missing)
            if ev.blob_id(data) != blobs[path]:
                raise ValueError("blob mismatch")
            canonical, _, total = fetch.block(source, path, data, rec["ranges"])
            end = cursor + len(line)
            start = end - len(canonical)
            if start < 0 or (start and output[start-1] != "\n") or output[start:end] != canonical:
                raise ValueError("missing or altered display")
            if path in emitted:
                raise ValueError("duplicate display for one path; merge ranges before fetching")
            numbers = emitted.setdefault(path, set())
            for a, b in rec["lines"]:
                numbers.update(range(a, b+1))
            hashes[path] = (rec["sha256"], total)
        elif line.startswith(("FETCH-FAIL ", "PARTIAL ", "UNREAD ")):
            raise ValueError("incomplete fetch: " + line[:180])
        cursor += len(line) + 1
    if not expected or set(expected) != set(emitted):
        raise ValueError("missing or unexpected files")
    for path, spans in expected.items():
        if not emitted[path] or not isinstance(spans, list):
            raise ValueError("no displayed lines or invalid requirement")
        for a, b in spans:
            if not (1 <= a <= b <= hashes[path][1]) or not emitted[path].issuperset(range(a, b+1)):
                raise ValueError("required lines missing: " + path)
    result = {"source": source, "tree_truncated": bool(tree.get("truncated")),
              "displayed": {p: {"lines": ev.line_ranges(ns), "sha256": hashes[p][0],
                                "total": hashes[p][1]} for p, ns in emitted.items()}}
    if review is not None:
        hits = review["hits"]
        for hit in hits:
            p = hit["path"]
            a, b = hit["lines"]
            if (hit["source"] != source or hit["sha256"] != hashes[p][0]
                    or not 1 <= a <= b <= hashes[p][1] or not emitted[p].issuperset(range(a, b+1))
                    or not hit["need"].strip() or not hit["mechanism"].strip()):
                raise ValueError("ungrounded hit")
        result["unpaired"] = ev.disposition(hits, review["pairs"])
    return result


def check_quotes(inputs, citations):
    """Check exact text against previously authorized recipient files, never model paths."""
    if not isinstance(citations, list) or not citations:
        raise ValueError("no recipient citations")
    checked = {}
    for row in citations:
        path = row["path"]
        if path not in inputs or not Path(path).is_absolute() or Path(path).is_symlink():
            raise ValueError("recipient file outside snapshot")
        if path not in checked:
            data = Path(path).read_bytes()
            if ev.digest(data) != inputs[path]:
                raise ValueError("recipient file changed")
            checked[path] = data.decode("utf-8-sig").splitlines()
        lines = checked[path]
        a, b = row["lines"]
        if (type(a) is not int or type(b) is not int or not 1 <= a <= b <= len(lines)
                or not row["claim"].strip() or not row["quote"].strip()
                or row["quote"] != "\n".join(lines[a-1:b])):
            raise ValueError("unsupported recipient citation: " + path)
    return len(citations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", nargs="+", help="print a file fingerprint map and exit")
    parser.add_argument("--citations", help="check exact recipient quotes against --inputs")
    parser.add_argument("--inputs", help="previous input snapshot to recheck before reuse")
    for option in ("cache", "repo", "sha", "output", "expected", "review"):
        parser.add_argument("--" + option, required=False)
    args = parser.parse_args()
    def read(path):
        return Path(path).read_text(encoding="utf-8-sig")
    try:
        if args.citations and (not args.inputs or args.snapshot):
            parser.error("--citations requires --inputs without --snapshot")
        if args.citations and not any((args.cache, args.repo, args.sha, args.output, args.expected, args.review)):
            print(json.dumps({"quotes_checked": check_quotes(json.loads(read(args.inputs)),
                                                             json.loads(read(args.citations)))}))
            return 0
        if args.snapshot:
            print(json.dumps(ev.snapshot(args.snapshot), sort_keys=True))
            return 0
        if not all((args.cache, args.repo, args.sha, args.output, args.expected)):
            parser.error("provide --cache, --repo, --sha, --output and --expected")
        if args.inputs:
            previous = json.loads(read(args.inputs))
            if ev.snapshot(previous) != previous:
                raise ValueError("changed inputs; refresh affected index entries and recheck")
        report = check(args.cache, args.repo, args.sha, read(args.output),
                       json.loads(read(args.expected)), json.loads(read(args.review)) if args.review else None)
        if args.citations:
            report["quotes_checked"] = check_quotes(previous, json.loads(read(args.citations)))
        print(json.dumps(report, sort_keys=True))
        return 2 if report["tree_truncated"] else 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        print(f"INCOMPLETE: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
