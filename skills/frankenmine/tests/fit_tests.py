"""Offline paired controls. No model launch or third-party donor execution."""
import copy
import json

import fit
import frankenmine as fm
import seams
import source_review as sr
from fixture_builder import make_run, accept_review


def refuses(fn):
    try:
        fn()
    except (ValueError, FileExistsError):
        return
    raise AssertionError("invalid comparison, edit or receipt accepted")


def paired():
    # A normalizer and an exact deduplicator are useful together. A second
    # normalization would destroy identifiers in the case-sensitive control.
    cases = {"alias": (["A", "a"], ["a"]), "duplicate": (["a", "a"], ["a"]),
             "case-sensitive": (["A"], ["A"])}
    parts = ["component-game", "component-math"]

    def run(normalize, dedupe):
        results = {}
        for case, (data, wanted) in cases.items():
            data = [s.lower() for s in data] if normalize else data
            data = list(dict.fromkeys(data)) if dedupe else data
            results[case] = int(data == wanted)
        return results

    a, b = parts
    alone = {a: run(True, False), b: run(False, True)}
    metric = dict(direction="higher", additive=True, empty=run(False, False), existing=alone[b],
                  fresh=alone[a], full=run(True, True), alone=alone, without={a: alone[b], b: alone[a]})
    return dict(parts=parts, cases=list(cases), metrics={"correct": metric})


def run_tests(test, scratch):
    root = scratch / "fit"
    run = make_run(root)
    accept_review(run, root, reviewer="Synthetic positive-control field")
    run["unresolved"] = []
    findings = [dict(id="finding-" + c["id"], candidate=c["id"], evidence=c["evidence"][0],
                     mechanism=c["id"] + " contribution", action="link") for c in run["candidates"]]
    run["source_review"] = dict(findings=findings)

    def reads():
        assert any("missing verified" in e for e in fm.check(run, root))
        proof, pending = sr.audit(run, root, [])
        assert not proof["complete"] and len(pending) == 2
        events = []

        def add(e, start, bad=False, wrong=False, error=False):
            path = root / e["snapshot"]
            lines = path.read_text(encoding="utf-8").splitlines()
            ident = str(len(events))
            text = "\r\n".join(f"{n}\t{line}" for n, line in enumerate(lines, 1) if n >= start)
            if bad:
                text = "1\tfabrication"
            call = dict(type="tool_use", name="Read", id=ident, input=dict(file_path=str(path)))
            reply = dict(type="tool_result", tool_use_id=ident, content=text, is_error=error)
            file = dict(filePath=str(path) + ("x" if wrong else ""))
            events.extend([dict(type="assistant", message=dict(content=[call])),
                           dict(type="user", message=dict(content=[reply]), tool_use_result=dict(type="text", file=file))])

        first, second = run["evidence"][:2]
        add(first, 2)
        add(first, 1, bad=True)
        add(first, 1, wrong=True)
        add(first, 1, error=True)
        add(second, 1)
        log = root / "events.jsonl"

        def audit():
            log.write_text("\n\n".join(map(json.dumps, [dict(message=None)] + events)), encoding="utf-8")
            return sr.audit(run, root, [log])

        proof, pending = audit()
        assert len(proof["complete"]) == 1 and pending == [dict(path=str(root / first["snapshot"]), start=1, end=1)]
        add(first, 1)
        proof, pending = audit()
        assert not pending and len(proof["complete"]) == 2
        data = fm.encode(proof).encode()
        (root / "proof.json").write_bytes(data)
        run["source_review"]["receipt"] = dict(path="proof.json", sha256=fm.digest(data))
        assert not fm.check(run, root), fm.check(run, root)
        assert sr.audit(run, root, [])[1] == []
        changed = copy.deepcopy(run)
        changed["evidence"][0]["revision"] += "-new"
        refuses(lambda: sr.checked(changed, root))
        changed = copy.deepcopy(run)
        changed["source_review"]["receipt"]["sha256"] = "0"*64
        refuses(lambda: sr.checked(changed, root))
        events.extend(events[:2])
        refuses(audit)
        return "one missing line, repaired on retry, two reusable ranges and stale controls"

    test("source coverage verifies exact path, successful reads, text, revision and deduplication", reads)

    def orphan():
        alt = copy.deepcopy(run)
        row = alt["source_review"]["findings"][0]
        row["candidate"] = "wrong"
        refuses(lambda: sr.plan(alt))
        row.pop("candidate")
        row.update(action="reject", reason="The feature duplicates an existing adapter")
        refuses(lambda: sr.plan(alt))
        alt["source_review"]["findings"].append(findings[0] | {"id": "other"})
        sr.plan(alt)
        row["reason"] = "TBD"
        refuses(lambda: sr.plan(alt))
        return "declines need reasons and selected sources still need a linked finding"

    test("findings cannot disappear behind a decline or cross-donor candidate", orphan)

    def discover():
        folder = root / "sample"
        folder.mkdir()
        (folder / "entry.py").write_text("from parser import parse\n", encoding="utf-8")
        (folder / "parser.py").write_text("def parse(): pass\n", encoding="utf-8")
        (folder / "elsewhere.py").write_text("def rollback(): pass\n", encoding="utf-8")
        (folder / "test_api.py").write_text("import parser\n", encoding="utf-8")
        graph = fm.inspect_python(folder, "pin")
        result = fit.discover(graph, "parse", 3, True)
        assert result["requirements"][0]["unit"] == "parser.py"
        assert any(r["unit"] == "elsewhere.py" for r in result["mechanisms"])
        units = [x["unit"] for x in result["boundaries"]]
        assert result["report"] == seams.seam_report(graph, units)
        assert "test_api.py" in result["boundaries"][0]["tests"]
        (folder / "cache.ts").write_text("export function invalidateCache() {}", encoding="utf-8")
        js = fit.discover(seams.inspect_js(folder, "pin"), "cache", 2)
        assert js["boundaries"][0]["unit"] == "cache.ts"
        return units

    test("discovery recovers an unrelated rollback and reuses the graph for an identical cut report", discover)

    def edits():
        source = root / "before.py"
        original = b"def apply(text):\r\n    return text.strip()\r\n"
        source.write_bytes(original)
        output = root / "after.py"
        spec = dict(sha256=fm.digest(original), edits=[
            dict(before="apply(text)", after="apply(text, decode)", contract="caller supplies conversion"),
            dict(before="text.strip()", after="decode(text.strip())", contract="trim before converting")])
        receipt = fit.stage(source, spec, output)
        assert output.read_bytes().count(b"\r\n") == 2 and source.read_bytes() == original
        assert receipt["staged"] == fm.digest(output.read_bytes())
        # Only the literal authored fixture above is evaluated.
        ns = {}
        exec(compile(output.read_bytes(), "authored-adapter", "exec"), ns)
        assert ns["apply"]("  Ab ", str.upper) == "AB"
        refuses(lambda: fit.stage(source, spec, output))
        bad = root / "bad.py"
        refuses(lambda: fit.stage(source, spec | {"sha256": "0"*64}, bad))
        for before, after in [("text", "t"), ("apply(text)", "("), ("missing", "other")]:
            edit = dict(before=before, after=after, contract="inject conversion")
            refuses(lambda: fit.stage(source, spec | {"edits": [edit]}, bad))
        refuses(lambda: fit.stage(source, spec | {"edits": spec["edits"] * 2}, bad))
        assert not bad.exists()
        return receipt["staged"]

    test("staged adapter works, preserves bytes and rejects stale, ambiguous, overlapping and invalid edits", edits)

    def measure():
        record = paired()
        metric = fit.impact(record)["metrics"]["correct"]
        assert metric["interaction"]["mean"] == 1/3
        assert metric["marginal"]["component-game"]["losses"] == ["case-sensitive"]
        assert metric["vs"]["existing"]["mean"] == 0
        row = record["metrics"]["correct"]
        row.update(direction="lower", additive=False)
        result = fit.impact(record)["metrics"]["correct"]
        assert "interaction" not in result and result["vs"]["existing"]["losses"] == ["alias"]
        for field, value in [("without", {}), ("alone", row["without"]), ("full", {}),
                             ("fresh", row["fresh"] | {"alias": True}), ("direction", "fast")]:
            refuses(lambda: fit.impact(record | {"metrics": {"bad": row | {field: value}}}))
        refuses(lambda: fit.impact(record, {"missing"}))
        return metric

    test("real fixture ablations expose synergy, a tie and a regression that the mean hides", measure)

    def artifacts():
        alt = copy.deepcopy(run)
        alt["mode"] = "implementation"
        assert any("paired impact" in e for e in fm.check(alt, root))
        data = b"authored fixture"
        (root / "product.txt").write_bytes(data)
        artifacts = {"product.txt": fm.digest(data)}
        alt["artifacts"] = [dict(path="product.txt", sha256=fm.digest(data), origin="authored",
                                 candidates=paired()["parts"])]
        raw = fm.encode(paired() | dict(artifacts=artifacts)).encode()
        (root / "measurements.json").write_bytes(raw)
        alt["impact"] = dict(path="measurements.json", sha256=fm.digest(raw))
        assert not fm.record_schema_errors(alt), fm.record_schema_errors(alt)
        assert fm.measured_impact(alt, root)["cases"] == 3
        assert r"case\-sensitive" in fm.report(alt, [], root=root)
        alt["artifacts"][0]["sha256"] = "a"*64
        refuses(lambda: fm.measured_impact(alt, root))
        return "bound to product hash and selected IDs"

    test("reviewed implementations require measurements and reject stale product bindings", artifacts)
