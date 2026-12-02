"""0.3.2 authored controls for requirement tracing, unknowns, slices and oracle declarations.

Independently rebuilt researched ideas; no donor code copied. Written red first against b4f63c0 (0.3.1).
Only authored fixtures and this package helper run; writes stay under the caller results directory.
"""
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import traceback
import zipfile

from fixture_builder import PACKAGE, fm, make_run, accept_review

SCRIPT = PACKAGE / "scripts" / "frankenmine.py"
sys.path.insert(0, str(PACKAGE / "scripts"))
sys.path.insert(0, str(PACKAGE / "tests"))
import designs_tests  # noqa: E402  (reuses the 0.3 legacy-status digest and its record list)
import lite_check  # noqa: E402

# Which requirements each fixture test proves; the two negative controls name none.
NAMES = {"accept-game": ["once"], "accept-math": ["exact"], "integrate-game-math": ["once", "exact"]}
CASE_KINDS = ["positive", "boundary", "malformed", "missing", "conflict", "duplicate-reordered", "interruption-restart"]
PROOF_LEVELS = ["unit", "integration", "product-path", "observed"]


def flat(text):
    return " ".join(text.split()).casefold()


def section(text, heading):
    if "\n## " + heading + "\n" not in text:
        return None
    return text.split("\n## " + heading + "\n", 1)[1].split("\n## ", 1)[0]


def line(body, start):
    found = [x for x in body.splitlines() if x.startswith(start)]
    assert len(found) == 1, (start, body)
    return found[0]


def run_tests(test, scratch):
    root = scratch / "trace"
    base = make_run(root)
    accept_review(base, root, reviewer="Synthetic positive-control reviewer")
    base["unresolved"] = []
    legacy_base = copy.deepcopy(base)  # the 0.3.1 shape: no 0.3.2 field anywhere
    traced = copy.deepcopy(base)
    for t in traced["tests"]:
        if t["id"] in NAMES:
            t["requirements"] = list(NAMES[t["id"]])
    traced["unknowns"] = []
    sha = base["tests"][0]["oracle_sha256"]

    def check(change=None, needle=None, only=False, record=None, absent=None, needles=()):
        r = copy.deepcopy(traced if record is None else record)
        if change:
            change(r)
        errors = fm.check(r, root)
        for text in ([needle] if needle else []) + list(needles):
            assert any(text in e for e in errors), (text, errors)
        if only:
            assert len(errors) == 1, errors
        if not needle and not needles:
            assert errors == [], errors
        if absent:
            assert not any(absent in e for e in errors), (absent, errors)
        return errors

    def tst(r, ident):
        return next(t for t in r["tests"] if t["id"] == ident)

    def req(r, ident):
        return next(x for x in r["brief"]["requirements"] if x["id"] == ident)

    def with_r2(r, named=False):
        """REA's case: R2 met only by new:Store. With named=True a frozen, not-yet-run test names it."""
        r["brief"]["requirements"].append(dict(id="R2", criterion="Keep the ledger between runs in a local store"))
        r["requirement_coverage"].append(dict(requirement="R2", by=["new:Store"]))
        if named:
            r["tests"].append(dict(id="accept-store", purpose="product", spec="Restart and read the stored ledger back",
                                   oracle="oracle.py", oracle_sha256=sha, frozen=True, status="not-run",
                                   requirements=["R2"]))
        return r

    def ran(r, ident, status="pass"):
        """Record an executed status with a receipt whose raw output is a real hashed file."""
        t = tst(r, ident)
        t["status"] = status
        rel = "raw/" + ident + "-" + status + ".txt"
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ident + " " + status + " (authored trace fixture)\n", encoding="utf-8")
        counts = {"pass": (1, 1, 0, 0), "fail": (1, 0, 1, 1), "inconclusive": (2, 1, 1, 1)}[status]
        r["receipts"].append(dict(id="receipt-" + ident, test=ident, command="authored trace fixture",
                                  environment="synthetic authored fixture", raw_output=rel,
                                  raw_sha256=fm.digest(path.read_bytes()), exit_code=counts[3], cases=counts[0],
                                  passed=counts[1], failed=counts[2], skipped=0,
                                  control_detected=t["purpose"] == "negative-control"))
        return r

    def all_ran(r, *idents, status="pass"):
        for ident in idents:
            ran(r, ident, status)
        return r

    def unknown(ident="U1", affects=("once",), blocks=False, status="open", **extra):
        item = dict(id=ident, question="Does a restart between two batches replay the last checkpoint twice?",
                    affects=list(affects), next_evidence="Run the restart case against the frozen oracle",
                    blocks=blocks, status=status)
        item.update(extra)
        return item

    def rendered(record):
        return fm.report(record, fm.check(record, root)).replace("\\", "")

    def cli(*parts):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, parts)], capture_output=True,
                                text=True, timeout=60)
        try:
            return result.returncode, json.loads(result.stdout or result.stderr)
        except ValueError:
            return result.returncode, {"raw": result.stdout + result.stderr}

    def save(record, name):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fm.encode(record), encoding="utf-8")
        return path

    # --- AC6: backwards compatibility and the trigger ---------------------------------------------------------------
    test("trace: a 0.3.2 record whose frozen tests name every requirement is design-ready", lambda: check())
    test("trace: without 0.3.2 fields, R2 met only by new:Store keeps its 0.3.1 result (passes)", lambda: check(
        record=with_r2(copy.deepcopy(legacy_base))))

    def legacy():
        found = {}
        for rel, folder in designs_tests.LEGACY_RECORDS:
            found[rel] = fm.check(fm.load_json(PACKAGE / rel), PACKAGE / folder)
        lite = lite_check.check_lite(PACKAGE / "tests/fixtures/lite/DOSSIER.md")
        found["tests/fixtures/lite/DOSSIER.md"] = dict(status=lite["status"], problems=lite["problems"],
                                                       escalate=lite["escalate"])
        digest = hashlib.sha256(json.dumps(found, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        assert digest == designs_tests.LEGACY_DIGEST, (digest, found)
        return {k: (len(v) if isinstance(v, list) else v["status"]) for k, v in found.items()}
    test("trace: every shipped record keeps exactly its current validation result (legacy digest)", legacy)

    def frozen_schema():
        old = fm.load_json(PACKAGE / "tests/fixtures/schema-1.0/synthetic-run.json")
        old.update(unknowns=[], slices=[])
        old["tests"][0]["requirements"] = ["once"]
        old["tests"][1]["status"] = "inconclusive"
        old["brief"]["requirements"][0]["proof"] = "unit"
        errors = fm.record_schema_errors(old)
        for text in ("unknown field unknowns", "unknown field slices", "tests[0]: unknown field requirements",
                     "tests[1].status: invalid enum", "unknown field proof"):
            assert any(text in e for e in errors), (text, errors)
        return "frozen 1.0 rejects every 0.3.2 field and the inconclusive status"
    test("trace: schema 1.0 stays frozen and rejects the 0.3.2 fields", frozen_schema)

    def init_scaffolds():
        path = root / "init" / "run.json"
        code, data = cli("init", path)
        assert code == 0, data
        run = fm.load_json(path)
        assert run.get("unknowns") == [] and run.get("designs") == [], sorted(run)
        assert fm.record_schema_errors(run) == [], fm.record_schema_errors(run)
        run["brief"]["requirements"] = [dict(id="R1", criterion="Totals stay exact beyond 2**53")]
        errors = fm.check(run, path.parent)
        assert any(e.startswith("requirement R1: no frozen test names it") for e in errors), errors
        run.pop("unknowns")
        errors = fm.check(run, path.parent)
        assert not any("no frozen test names it" in e for e in errors), errors
        return "init writes unknowns: [], whose presence switches the trace rule on"
    test("trace: init scaffolds the unknowns block that switches the 0.3.2 rules on", init_scaffolds)
    test("trace: one test naming a requirement switches the rule on without an unknowns block", lambda: check(
        lambda r: tst(r, "accept-game").update(requirements=["once"]), record=legacy_base,
        needle="requirement exact: no frozen test names it", only=True))

    # --- AC1: requirement -> test trace --------------------------------------------------------------------------------
    test("trace: R2 met only by new:Store with no frozen test naming it fails (REA test)", lambda: check(
        with_r2, needle="requirement R2: no frozen test names it", only=True))
    test("trace: R2 named by a frozen planned test passes", lambda: check(lambda r: with_r2(r, named=True)))
    test("trace: a test naming an unknown requirement is refused", lambda: check(
        lambda r: tst(r, "accept-game")["requirements"].append("nope"),
        needle="accept-game: names unknown requirement nope", only=True))
    test("trace: an unfrozen test does not count toward the trace", lambda: check(
        lambda r: (tst(r, "accept-math").update(frozen=False), tst(r, "integrate-game-math").update(
            requirements=["once"])), needles=("requirement exact: no frozen test names it", "oracle not frozen")))
    test("trace: a negative control alone does not prove a requirement", lambda: check(
        lambda r: (tst(r, "accept-math").pop("requirements"), tst(r, "integrate-game-math").update(
            requirements=["once"]), tst(r, "control-math").update(requirements=["exact"])),
        needle="requirement exact: no frozen test names it", only=True))

    def out_of_scope(r, disposition="out-of-scope", reason="The operator exports sync, so this product leaves it out"):
        r["brief"]["requirements"].append(dict(id="R3", criterion="Sync totals across machines",
                                               disposition=disposition, reason=reason))
        return r
    test("trace: an out-of-scope requirement needs no test or coverage", lambda: check(out_of_scope))
    test("trace: a deferred requirement needs no test or coverage in this design", lambda: check(
        lambda r: out_of_scope(r, "deferred", "Deferred to the next release once the store exists")))
    test("trace: an out-of-scope or deferred requirement needs a reason", lambda: check(
        lambda r: (out_of_scope(r, "deferred"), req(r, "R3").pop("reason")),
        needle="requirement R3: disposition deferred needs a reason", only=True))
    test("trace: a disposition reason cannot be a placeholder", lambda: check(
        lambda r: out_of_scope(r, reason="TBD"), needle="placeholder text in brief.requirements[2].reason", only=True))
    test("trace: an in-scope requirement still needs coverage", lambda: check(
        lambda r: (out_of_scope(r, "in-scope", "Kept in scope"), tst(r, "accept-game")["requirements"].append("R3")),
        needle="does not account for every requirement: R3", only=True))

    prior = out_of_scope(copy.deepcopy(traced))
    prior_path = save(prior, "prior/trace-rev1.json")
    prior_ref = dict(path="prior/trace-rev1.json", sha256=fm.digest(prior_path.read_bytes()))
    test("trace: a continuation that keeps every prior requirement passes", lambda: check(
        lambda r: (out_of_scope(r), r.update(prior_record=dict(prior_ref)))))
    test("trace: a continuation may not drop a prior requirement", lambda: check(
        lambda r: r.update(prior_record=dict(prior_ref)), needle="prior requirement R3 was dropped", only=True))

    # --- AC2: per-requirement acceptance profile ----------------------------------------------------------------------
    def profile(cases=None, proof=None, tests=()):
        def change(r):
            if cases is not None:
                req(r, "exact")["cases"] = list(cases)
            if proof is not None:
                req(r, "exact")["proof"] = proof
            for ident, fields in tests:
                tst(r, ident).update(fields)
        return change
    rea_tests = (("accept-math", dict(proof="unit", cases=["positive"])),
                 ("integrate-game-math", dict(proof="unit", cases=["positive"])))
    test("profile: declared malformed and product-path with only unit tests and no malformed case fail (REA test)",
         lambda: check(profile(["malformed"], "product-path", rea_tests), needles=(
             "requirement exact: declared case kinds not covered by the tests naming it: malformed",
             "requirement exact: no test naming it reaches proof level product-path")))
    test("profile: a test with the case at the declared level passes", lambda: check(profile(
        ["malformed"], "product-path", (("accept-math", dict(proof="product-path", cases=["positive", "malformed"])),))))
    test("profile: a higher proof level meets a lower one", lambda: check(profile(
        proof="integration", tests=(("accept-math", dict(proof="observed")),))))
    test("profile: a test without a proof level reaches none", lambda: check(profile(proof="unit"),
         needle="requirement exact: no test naming it reaches proof level unit (highest: none)", only=True))
    test("profile: case kinds may be split across the tests naming the requirement", lambda: check(profile(
        ["malformed", "boundary"], tests=(("accept-math", dict(cases=["malformed"])),
                                          ("integrate-game-math", dict(cases=["boundary"]))))))
    test("profile: a negative control's cases do not cover a requirement", lambda: check(profile(
        ["malformed"], tests=(("accept-math", dict(cases=["positive"])),
                              ("control-math", dict(requirements=["exact"], cases=["malformed"])))),
        needle="declared case kinds not covered by the tests naming it: malformed", only=True))
    test("profile: case kinds are verification.md's list", lambda: check(profile(["fuzz"]),
         needle="brief.requirements[1].cases[0]: invalid enum", only=True))
    test("profile: proof levels are neutral (no app-shaped level)", lambda: check(
        profile(proof="renderer", tests=(("accept-math", dict(proof="packaged-process")),)),
        needles=("brief.requirements[1].proof: invalid enum", "tests[2].proof: invalid enum")))

    def neutral_levels():
        schema = fm.load_json(PACKAGE / "schemas/run.schema.json")
        item = schema["properties"]["brief"]["properties"]["requirements"]["items"]["properties"]
        test_def = schema["$defs"]["test"]["properties"]
        for where, props in (("requirement", item), ("test", test_def)):
            assert props.get("proof", {}).get("enum") == PROOF_LEVELS, (where, props.get("proof"))
            assert props.get("cases", {}).get("items", {}).get("enum") == CASE_KINDS, (where, props.get("cases"))
        assert item.get("disposition", {}).get("enum") == ["in-scope", "out-of-scope", "deferred"], item
        return PROOF_LEVELS
    test("profile: the schema holds exactly the neutral proof levels and the verification case kinds", neutral_levels)
    test("profile: an out-of-scope requirement's profile is not enforced", lambda: check(
        lambda r: (out_of_scope(r), req(r, "R3").update(cases=["conflict"], proof="observed"))))

    # --- AC3: unknowns register ----------------------------------------------------------------------------------------
    test("unknowns: a blocking open unknown blocks readiness", lambda: check(
        lambda r: r["unknowns"].append(unknown(blocks=True)), needle="unknown U1 is open and blocks readiness",
        only=True))
    test("unknowns: a non-blocking open unknown does not block readiness", lambda: check(
        lambda r: r["unknowns"].append(unknown())))
    test("unknowns: a resolved blocking unknown no longer blocks", lambda: check(
        lambda r: r["unknowns"].append(unknown(blocks=True, status="resolved",
                                               resolution="The restart case passed against the frozen oracle"))))
    test("unknowns: a resolved unknown needs a resolution", lambda: check(
        lambda r: r["unknowns"].append(unknown(status="resolved")), needle="unknown U1: resolved needs a resolution",
        only=True))
    test("unknowns: affects must name known requirements", lambda: check(
        lambda r: r["unknowns"].append(unknown(affects=("nope",))), needle="unknown U1: affects unknown requirement nope",
        only=True))
    test("unknowns: an unknown names at least one requirement it affects", lambda: check(
        lambda r: r["unknowns"].append(unknown(affects=())), needle="unknowns[0].affects: too few items", only=True))
    test("unknowns: the question cannot be a placeholder", lambda: check(
        lambda r: r["unknowns"].append(unknown(question="TBD")), needle="placeholder text in unknowns[U1].question",
        only=True))
    test("unknowns: the next evidence cannot be a placeholder", lambda: check(
        lambda r: r["unknowns"].append(unknown(next_evidence="TODO")),
        needle="placeholder text in unknowns[U1].next_evidence", only=True))
    test("unknowns: IDs share the stable-ID namespace", lambda: check(
        lambda r: r["unknowns"].append(unknown(ident="accept-game")), needle="duplicate stable IDs"))

    def passing(r):
        return all_ran(r, "accept-game", "accept-math", "integrate-game-math")

    def trace_body(record):
        body = section(rendered(record), "Requirement trace")
        assert body is not None, rendered(record)[:600]
        return body

    def report_unknown():
        record = passing(copy.deepcopy(traced))
        record["unknowns"].append(unknown())
        assert fm.check(record, root) == [], fm.check(record, root)
        body = trace_body(record)
        once = line(body, "- once:")
        assert once.startswith("- once: unknown — open unknown U1"), once
        assert "tested" not in once.split("—")[0], once
        assert line(body, "- exact:").startswith("- exact: tested — tests accept-math (pass)"), body
        return once
    test("report: an open unknown shows its requirement as unknown even when its tests pass (REA test)",
         report_unknown)

    def report_tested():
        body = trace_body(passing(copy.deepcopy(traced)))
        once = line(body, "- once:")
        assert once == "- once: tested — tests accept-game (pass), integrate-game-math (pass)", once
        return once
    test("report: with every naming test passed and no open unknown a requirement reads tested", report_tested)

    def report_resolved():
        record = passing(copy.deepcopy(traced))
        record["unknowns"].append(unknown(status="resolved", resolution="Restart case passed against the oracle"))
        assert line(trace_body(record), "- once:").startswith("- once: tested"), trace_body(record)
        return "a resolved unknown leaves the requirement tested"
    test("report: a resolved unknown does not hold a requirement at unknown", report_resolved)

    def report_states():
        record = with_r2(copy.deepcopy(traced))
        out_of_scope(record)
        all_ran(record, "accept-game", "integrate-game-math")
        ran(record, "accept-math", "fail")
        body = trace_body(record)
        assert line(body, "- once:").startswith("- once: tested"), body
        assert line(body, "- exact:") == "- exact: failed — tests accept-math (fail), integrate-game-math (pass)", body
        assert line(body, "- R2:") == "- R2: untraced — no frozen test names it", body
        assert line(body, "- R3:") == ("- R3: out-of-scope — The operator exports sync, so this product leaves it "
                                       "out"), body
        return body.strip().splitlines()
    test("report: the trace shows tested, failed, untraced and out-of-scope requirements", report_states)

    def report_planned():
        body = trace_body(copy.deepcopy(traced))
        assert line(body, "- exact:") == "- exact: untested — tests accept-math (not-run), integrate-game-math (not-run)"
        return body.strip().splitlines()
    test("report: planned tests leave a requirement untested", report_planned)

    def report_profile_unmet():
        record = passing(copy.deepcopy(traced))
        profile(["malformed"], "product-path")(record)
        exact = line(trace_body(record), "- exact:")
        assert exact.startswith("- exact: untested — tests accept-math (pass), integrate-game-math (pass); "), exact
        assert "cases missing: malformed" in exact and "proof below product-path" in exact, exact
        return exact
    test("report: passing tests that miss the declared profile leave a requirement untested", report_profile_unmet)

    def report_unknowns_section():
        record = copy.deepcopy(traced)
        record["unknowns"] += [unknown(blocks=True), unknown("U2", ("exact",), status="resolved",
                                                              resolution="The oracle sums values above 2**53")]
        body = section(rendered(record), "Unknowns")
        assert body is not None, rendered(record)[-900:]
        u1 = line(body, "- U1")
        assert u1.startswith("- U1 (open, blocks readiness): Does a restart between two batches"), u1
        assert "affects once" in u1 and "next evidence: Run the restart case against the frozen oracle" in u1, u1
        u2 = line(body, "- U2")
        assert u2.startswith("- U2 (resolved): ") and "resolution: The oracle sums values above 2**53" in u2, u2
        return [u1, u2]
    test("report: the unknowns section lists status, blocking, affected requirements and next evidence",
         report_unknowns_section)

    def report_inert():
        record = copy.deepcopy(traced)
        record["unknowns"].append(unknown(question="Restart | replay <b>twice</b>?"))
        text = fm.report(record, fm.check(record, root))
        assert section(text, "Unknowns") is not None, text[-600:]
        u1 = line(section(text, "Unknowns"), "- U1")
        assert "Restart \\| replay &lt;b&gt;twice&lt;/b&gt;?" in u1, u1
        return u1
    test("report: unknown text renders inertly", report_inert)

    def report_test_line():
        body = section(rendered(copy.deepcopy(traced)), "Tests and receipts")
        row = line(body, "- integrate-game-math (integration)")
        assert row.endswith("; proves once, exact"), row
        assert line(body, "- control-game (negative-control)").endswith("Disconnect duplicate protection"), body
        return row
    test("report: a test line names the requirements it proves", report_test_line)

    def report_legacy():
        text = rendered(copy.deepcopy(legacy_base))
        for heading in ("Requirement trace", "Unknowns", "Slices"):
            assert section(text, heading) is None, heading
        assert "proves" not in section(text, "Tests and receipts"), section(text, "Tests and receipts")
        return "no 0.3.2 sections for a record without 0.3.2 fields"
    test("report: a record without 0.3.2 fields gets no new sections", report_legacy)

    def report_coverage_disposition():
        record = out_of_scope(copy.deepcopy(traced))
        text = rendered(record)
        assert line(section(text, "Requirement coverage"), "- R3:") == "- R3: out-of-scope (not required)", text
        assert "Open needs: none" in text, text[:400]
        return "out-of-scope requirements are neither open needs nor 'not covered'"
    test("report: an out-of-scope requirement is not an open need", report_coverage_disposition)

    # --- AC4: slice closure boundary -----------------------------------------------------------------------------------
    def sliced(deferred=("R2",), allowed=(), slice_tests=("accept-game", "accept-math", "integrate-game-math")):
        record = passing(with_r2(copy.deepcopy(traced), named=True))
        s = dict(id="S1", requirements=["once", "exact"], tests=list(slice_tests))
        if deferred is not None:
            s["deferred"] = list(deferred)
        if allowed:
            s["allowed_unknowns"] = list(allowed)
        record["slices"] = [s]
        return record

    def slice_line(record, ident="S1"):
        body = section(rendered(record), "Slices")
        assert body is not None, rendered(record)[-900:]
        return line(body, "- " + ident + ":")

    def slice_ready():
        record = sliced()
        assert fm.check(record, root) == [], fm.check(record, root)
        row = slice_line(record)
        assert row == "- S1: ready — closes once, exact; deferred R2", row
        return row
    test("slices: S1 is ready when R2 is listed as deferred (REA test)", slice_ready)

    def slice_partial():
        row = slice_line(sliced(deferred=None))
        assert row.startswith("- S1: partial — ") and "R2 is open and not listed in deferred" in row, row
        return row
    test("slices: S1 is partial when R2 is open and not listed (REA test)", slice_partial)

    def slice_closed_elsewhere():
        record = sliced(deferred=None)
        ran(record, "accept-store")
        assert slice_line(record) == "- S1: ready — closes once, exact", slice_line(record)
        return "a requirement tested outside the slice is not open"
    test("slices: a requirement already tested outside the slice is not open", slice_closed_elsewhere)

    def slice_failed():
        record = sliced()
        record["receipts"] = [x for x in record["receipts"] if x["test"] != "accept-game"]
        ran(record, "accept-game", "fail")
        row = slice_line(record)
        assert row.startswith("- S1: failed — ") and "test accept-game failed" in row, row
        return row
    test("slices: a failing slice test makes the slice failed", slice_failed)

    def slice_unknown():
        record = sliced()
        record["unknowns"].append(unknown())
        row = slice_line(record)
        assert row.startswith("- S1: unknown — ") and "open unknown U1 affects once" in row, row
        record["slices"][0]["allowed_unknowns"] = ["U1"]
        allowed = slice_line(record)
        assert allowed.startswith("- S1: ready — ") and "allowed unknown U1" in allowed, allowed
        return [row, allowed]
    test("slices: an open unknown on a slice requirement makes it unknown unless allowed", slice_unknown)

    def slice_inconclusive():
        record = sliced()
        record["receipts"] = [x for x in record["receipts"] if x["test"] != "accept-math"]
        ran(record, "accept-math", "inconclusive")
        row = slice_line(record)
        assert row.startswith("- S1: unknown — ") and "test accept-math is inconclusive" in row, row
        return row
    test("slices: an inconclusive slice test makes the slice unknown", slice_inconclusive)

    def slice_not_run():
        record = sliced()
        record["receipts"] = [x for x in record["receipts"] if x["test"] != "accept-math"]
        tst(record, "accept-math")["status"] = "not-run"
        row = slice_line(record)
        assert row.startswith("- S1: partial — ") and "exact: test accept-math is not-run" in row, row
        return row
    test("slices: a not-run slice test leaves the slice partial", slice_not_run)

    def slice_missing_test():
        row = slice_line(sliced(slice_tests=("accept-game",)))
        assert row.startswith("- S1: partial — ") and "exact: no slice test names it" in row, row
        return row
    test("slices: a slice requirement no slice test names leaves the slice partial", slice_missing_test)

    def slice_profile():
        record = sliced()
        profile(["malformed"])(record)
        row = slice_line(record)
        assert row.startswith("- S1: partial — ") and "exact: cases missing: malformed" in row, row
        return row
    test("slices: a slice requirement whose profile is unmet leaves the slice partial", slice_profile)

    def slice_finding():
        record = sliced()
        next(x for x in record["receipts"] if x["test"] == "accept-game")["raw_sha256"] = "0" * 64
        errors = fm.check(record, root)
        assert any(e.startswith("receipt-accept-game raw: hash mismatch") for e in errors), errors
        row = slice_line(record)
        assert row.startswith("- S1: unknown — ") and "record finding on receipt-accept-game" in row, row
        return row
    test("slices: a record finding on a slice test or its receipt keeps the slice from ready", slice_finding)

    def slice_refs(field, value, needle):
        return lambda: check(lambda r: r.update(slices=[dict(dict(id="S1", requirements=["once"],
                                                                     tests=["accept-game"]), **{field: value})]),
                             needle=needle, only=True)
    test("slices: a slice requirement must be known", slice_refs("requirements", ["nope"],
                                                                 "slice S1: names unknown requirement nope"))
    test("slices: a slice test must be known", slice_refs("tests", ["nope"], "slice S1: names unknown test nope"))
    test("slices: an allowed unknown must be recorded", slice_refs("allowed_unknowns", ["nope"],
                                                                   "slice S1: allows unknown nope, which is not in unknowns"))
    test("slices: a deferred requirement must be known", slice_refs("deferred", ["nope"],
                                                                    "slice S1: deferred names unknown requirement nope"))
    test("slices: a requirement cannot be both closed and deferred", slice_refs(
        "deferred", ["once"], "slice S1: requirement once is both closed and deferred"))
    test("slices: a blocking unknown cannot be allowed", lambda: check(
        lambda r: (r["unknowns"].append(unknown(blocks=True)), r.update(slices=[dict(
            id="S1", requirements=["exact"], tests=["accept-math"], allowed_unknowns=["U1"])])),
        needles=("slice S1: allows blocking unknown U1", "unknown U1 is open and blocks readiness")))
    test("slices: IDs share the stable-ID namespace", lambda: check(
        lambda r: r.update(slices=[dict(id="accept-game", requirements=["once"], tests=["accept-game"])]),
        needle="duplicate stable IDs"))

    def slice_precedence():
        # Written after green (test-after); the severity-order control shows it detects a wrong precedence.
        record = sliced(deferred=None)
        record["unknowns"].append(unknown())
        record["receipts"] = [x for x in record["receipts"] if x["test"] != "accept-game"]
        ran(record, "accept-game", "fail")
        row = slice_line(record)
        assert row.startswith("- S1: failed — "), row
        for reason in ("test accept-game failed", "open unknown U1 affects once", "R2 is open and not listed"):
            assert reason in row, (reason, row)
        record["receipts"] = [x for x in record["receipts"] if x["test"] != "accept-game"]
        ran(record, "accept-game")
        row = slice_line(record)
        assert row.startswith("- S1: unknown — ") and "R2 is open and not listed" in row, row
        return row
    test("slices: failed outranks unknown, and unknown outranks partial", slice_precedence)

    def slice_gate():
        record = sliced()
        record["unresolved"] = ["Production baseline comparison not run"]
        errors = fm.check(record, root)
        assert errors == [fm.UNRESOLVED_MESSAGE], errors
        text = rendered(record)
        assert "Design readiness: design-blocked (1 findings)" in text, text[:500]
        assert line(section(text, "Slices"), "- S1:").startswith("- S1: ready"), section(text, "Slices")
        return "the record stays design-blocked while its declared slice is ready"
    test("slices: a declared boundary replaces the all-or-nothing gate only for that slice", slice_gate)

    # --- AC5: inconclusive and honest oracles --------------------------------------------------------------------------
    def probe(r, status="inconclusive"):
        r["tests"].append(dict(id="probe-restart", purpose="product", spec="Restart between two batches",
                               oracle="oracle.py", oracle_sha256=sha, frozen=True, status="not-run",
                               requirements=["once"]))
        return ran(r, "probe-restart", status)

    def inconclusive_accepted():
        record = probe(passing(copy.deepcopy(traced)))
        assert fm.check(record, root) == [], fm.check(record, root)
        once = line(trace_body(record), "- once:")
        assert once.startswith("- once: untested — ") and "probe-restart (inconclusive)" in once, once
        return once
    test("inconclusive: a test recorded inconclusive is accepted and never counts as tested (REA test)",
         inconclusive_accepted)
    test("inconclusive: a required test that is inconclusive blocks readiness", lambda: check(
        lambda r: ran(r, "accept-game", "inconclusive"), needle="component-game acceptance: required test is "
                                                                "inconclusive", only=True))
    test("inconclusive: an inconclusive status needs its receipt", lambda: check(
        lambda r: (probe(r), r.update(receipts=[])),
        needle="probe-restart: executed status needs exactly one receipt", only=True))

    def never_promotes():
        record = copy.deepcopy(traced)
        record["mode"] = "implementation"
        for c in record["candidates"]:
            c["implementation"] = "tested"
        all_ran(record, "control-game", "accept-math", "control-math", "integrate-game-math")
        settled = ran(copy.deepcopy(record), "accept-game")
        assert fm.implementation_state(settled)["state"] == "recorded-checks-pass", fm.implementation_state(settled)
        ran(record, "accept-game", "inconclusive")
        errors = fm.check(record, root)
        assert any("component-game: runtime promotion without passed acceptance/control" in e for e in errors), errors
        assert fm.implementation_state(record)["state"] == "unverified", fm.implementation_state(record)
        return errors
    test("inconclusive: an inconclusive acceptance never promotes a part to tested", never_promotes)

    def oracle(**fields):
        return lambda r: tst(r, "accept-math").update(fields)
    test("oracle: a normalisation that removes a claimed field is refused", lambda: check(
        oracle(claims=["total"], normalisation=[dict(field="total", rule="Mask the total before comparing")]),
        needle="accept-math: normalisation removes claimed field total", only=True))
    test("oracle: a normalised claim is matched without case or spacing", lambda: check(
        oracle(claims=["Total Amount"], normalisation=[dict(field="total  amount", rule="Mask it before comparing")]),
        needle="normalisation removes claimed field total  amount", only=True))
    test("oracle: normalising an unclaimed volatile field, with ordering and repeats, passes", lambda: check(oracle(
        claims=["total"], normalisation=[dict(field="timestamp", rule="Drop the run timestamp before comparing")],
        ordering="unordered", repeats=3)))
    test("oracle: a normalisation needs the claims it must keep", lambda: check(
        oracle(normalisation=[dict(field="timestamp", rule="Drop the run timestamp before comparing")]),
        needle="accept-math: normalisation needs claims", only=True))
    test("oracle: a normalisation rule cannot be a placeholder", lambda: check(
        oracle(claims=["total"], normalisation=[dict(field="timestamp", rule="TBD")]),
        needle="placeholder text in tests[accept-math].normalisation[0].rule", only=True))
    test("oracle: ordering is ordered or unordered", lambda: check(
        oracle(ordering="random"), needle="tests[2].ordering: invalid enum", only=True))
    test("oracle: repeats is at least one", lambda: check(
        oracle(repeats=0), needle="tests[2].repeats: below minimum", only=True))
    test("oracle: there is no clock-based expiry field", lambda: check(
        oracle(max_age="P7D"), needle="tests[2]: unknown field max_age", only=True))

    # --- CLI ------------------------------------------------------------------------------------------------------------
    def cli_flow():
        record = sliced()
        record["unknowns"].append(unknown("U2", ("exact",), blocks=True))
        saved = save(record, "cli-run.json")  # inside the run root, so its relative evidence paths resolve
        code, data = cli("check", saved)
        assert code == 2 and len(data["errors"]) == 1 and "unknown U2 is open and blocks readiness" in \
            data["errors"][0], data
        out = root / "cli" / "DOSSIER.md"
        code, data = cli("report", saved, "--output", out)
        assert code == 2 and out.is_file(), data  # a blocked but valid record still gets its dossier, exit 2
        text = out.read_text(encoding="utf-8").replace("\\", "")
        for heading in ("Requirement trace", "Unknowns", "Slices"):
            assert section(text, heading) is not None, heading
        assert line(section(text, "Slices"), "- S1:").startswith("- S1: unknown"), section(text, "Slices")
        return "CLI check names the blocking unknown; the dossier renders the trace, unknowns and slices"
    test("report: CLI check and dossier carry the trace, unknowns and slices", cli_flow)

    # --- AC7 and AC8: documentation --------------------------------------------------------------------------------
    def need(text, phrases, where):
        missing = [p for p in phrases if flat(p) not in text]
        assert not missing, (where, missing)

    contracts = flat((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"))
    verification = flat((PACKAGE / "references/verification.md").read_text(encoding="utf-8"))
    designs = flat((PACKAGE / "references/designs.md").read_text(encoding="utf-8"))

    def text_contracts():
        body = flat(section((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"),
                            "Requirement trace (0.3.2)") or "")
        need(body, ["`test.requirements`", "frozen", "negative control", "`cases`", "`proof`", "`disposition`",
                    "out-of-scope", "deferred", "stays visible", "`unknowns`", "`question`", "`affects`",
                    "`next_evidence`", "`blocks`", "`resolution`", "`slices`", "`allowed_unknowns`", "ready",
                    "partial", "failed", "unknown", "`inconclusive`", "`claims`", "`normalisation`", "`ordering`",
                    "`repeats`", "when the rules apply", "`init`", "its limit", "blind_spots", "`unresolved`",
                    "byte hashes", "no clock"], "contracts.md Requirement trace")
        need(contracts, ["Test status is not-run, pass, fail, inconclusive, skipped or blocked"], "contracts.md status")
        return "contracts.md documents every 0.3.2 field, the trigger and its limit"
    test("text: contracts.md documents the 0.3.2 fields, the trigger and its limit", text_contracts)

    def text_verification():
        need(verification, ["positive, boundary, malformed, missing, conflict, duplicate/reordered and "
                            "interruption/restart", "`cases`", "unit, integration, product-path and observed",
                            "names the requirements it proves", "`inconclusive`", "never counts as passed",
                            "slice boundary", "`deferred`", "`allowed_unknowns`", "ready, partial, failed or unknown",
                            "normalisation", "claims"], "verification.md")
        return "verification.md documents cases, proof levels, slices and inconclusive"
    test("text: verification.md documents case kinds, proof levels, slices and inconclusive", text_verification)

    def text_designs():
        need(designs, ["capability → requirement → test", "`test.requirements`"], "designs.md")
        return "designs.md connects capabilities to requirements to tests"
    test("text: designs.md connects capability, requirement and test", text_designs)

    def text_not_adopted():
        body = flat(section((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"),
                            "Requirement trace (0.3.2)") or "")
        need(body, ["never generated from donor surfaces", "no interface-kind table"], "contracts.md not adopted")
        for word in ("renderer", "packaged-process", "native-abi"):
            assert word not in body, word
        return "donor-surface requirements and REA's app-shaped taxonomy stay out"
    test("text: requirements are never generated from donor surfaces and no app-shaped levels exist",
         text_not_adopted)

    def text_lite():
        body = flat(section((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"),
                            "Requirement trace (0.3.2)") or "")
        need(body, ["lite", "725 of its 726", "3,136 of 3,137", "full record"], "contracts.md lite")
        template = (PACKAGE / "examples/lite-dossier.md").read_text(encoding="utf-8")
        assert "| Test | Part | Purpose | Specification | Oracle file | SHA-256 |" in template, "lite template changed"
        return "lite carries no trace column; contracts.md says why"
    test("text: the lite template carries no trace column and contracts.md says why", text_lite)

    # --- AC9: release ------------------------------------------------------------------------------------------------
    def release():
        skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
        assert re.search(r'^  version: "0\.3\.4"$', skill, re.M), "SKILL.md version"
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# Frankenmine 0.3.4\n"), readme[:40]
        changelog = (PACKAGE / "CHANGELOG.md").read_text(encoding="utf-8")
        assert re.findall(r"^## (\S+)", changelog, re.M)[0] == "0.3.4", "CHANGELOG top entry"
        package_py = (PACKAGE / "scripts/package.py").read_text(encoding="utf-8")
        assert '"tests/trace_tests.py"' in package_py, "package completeness does not require trace_tests.py"
        runner = (PACKAGE / "tests/run_tests.py").read_text(encoding="utf-8")
        assert 'PACKAGE/"tests/trace_tests.py"' in runner, "trace tests are not hashed by run_tests.py"
        assert "from trace_tests import run_tests" in runner and "trace_tests(test, scratch)" in runner
        archive_path = root / "frankenmine-0.3.4.skill"
        result = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/package.py"), "--output",
                                 str(archive_path)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("frankenmine/MANIFEST.json"))
        assert manifest["version"] == "0.3.4", manifest["version"]
        assert "tests/trace_tests.py" in {row["path"] for row in manifest["files"]}
        return "0.3.4 in SKILL.md, README, CHANGELOG and the archive manifest; trace tests registered and hashed"
    test("release: version 0.3.2 and the trace tests are registered", release)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--only", action="append", help="run only test names containing this text; repeatable (for "
                                                   "targeted broken-copy controls)")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []

    def test(name, fn):
        if args.only and not any(text in name for text in args.only):
            return
        try:
            records.append(dict(name=name, status="pass", detail=fn()))
        except Exception:
            records.append(dict(name=name, status="fail", raw=traceback.format_exc()))
    run_tests(test, args.output)
    result = dict(total=len(records), passed=sum(x["status"] == "pass" for x in records),
                  failed=sum(x["status"] == "fail" for x in records), tests=records)
    (args.output / "results.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("total", "passed", "failed")}))
    raise SystemExit(bool(result["failed"]) or not result["total"])
