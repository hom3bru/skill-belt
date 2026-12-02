"""0.2.3 authored controls: licence exclusion must retain a concrete build-own option."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
import zipfile

from fixture_builder import PACKAGE, fm, make_run, accept_review


def run_tests(test, scratch):
    root = scratch / "licence-salvage"
    base = make_run(root)
    accept_review(base, root, reviewer="Synthetic positive-control reviewer")
    base["unresolved"] = []
    excluded = copy.deepcopy(base["candidates"][0])
    excluded.update(id="excluded-core", phase="rejected", route="defer",
                    alternative="Restrictive licence prevents reuse")
    excluded["rights"].update(status="restricted", route="unresolved")
    base["candidates"].append(excluded)
    plan = dict(route="reimplementation-idea",
                implementation_plan="Build our own membership ledger from the requirement; copy no donor material",
                acceptance="accept-game", negative_control="control-game")
    # Use the actual frozen authored test IDs, independently of future fixture naming changes.
    plan.update(acceptance=excluded["acceptance"], negative_control=excluded["negative_control"])

    def check(change=None, needle=None):
        r = copy.deepcopy(base)
        if change:
            change(r["candidates"][-1], r)
        errors = fm.check(r, root)
        if needle:
            assert any(needle in e for e in errors), (needle, errors)
        else:
            assert errors == [], errors
        return errors

    for phase in ("rejected", "deferred"):
        for spelling in ("licence", "license"):
            test("salvage: " + phase + " " + spelling + " cannot disappear", lambda p=phase, s=spelling:
                 check(lambda c, r: c.update(phase=p, alternative="Missing " + s), "licence_salvage"))
    test("salvage: structured restricted rights trigger without licence prose", lambda: check(
        lambda c, r: c.update(alternative="Build choice postponed"), "licence_salvage"))
    for status in ("unknown", "restricted"):
        test("salvage: explicit " + status + " overrides misleading nonlicence reason", lambda s=status: check(
            lambda c, r: (c.update(alternative="Cost only"), c["rights"].update(status=s, route="licensed-reuse")), "licence_salvage"))
    test("salvage: reviewed rights with licence-only reason still trigger", lambda: check(
        lambda c, r: c["rights"].update(status="reviewed", route="licensed-reuse"), "licence_salvage"))
    for spelling in ("licence", "license"):
        test("salvage: prose-only " + spelling + " triggers with reviewed rights", lambda s=spelling: check(
            lambda c, r: (c.update(alternative="Missing " + s),
                          c["rights"].update(status="reviewed", route="licensed-reuse")), "licence_salvage"))
    test("salvage: unresolved rights route triggers without prose", lambda: check(
        lambda c, r: (c.update(alternative="Cost only"), c["rights"].update(status="reviewed")), "licence_salvage"))
    test("salvage: explicit independent implementation plan passes", lambda: check(
        lambda c, r: c.update(licence_salvage=copy.deepcopy(plan))))
    test("salvage: pattern route with actual implementation plan passes", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(plan, route="pattern-only"))))
    test("salvage: mere pattern lesson fails without implementation plan", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(route="pattern-only")), "implementation_plan"))
    for key in ("implementation_plan", "acceptance", "negative_control"):
        def missing(c, r, k=key):
            c["licence_salvage"] = {a: b for a, b in plan.items() if a != k}
        test("salvage: missing " + key + " fails", lambda k=key, m=missing: check(m, k))
    for blocker in ("patent", "terms", "trademark", "hard-line"):
        test("salvage: named " + blocker + " blocker passes", lambda b=blocker: check(
            lambda c, r: c.update(licence_salvage=dict(route="blocked", blocker=b,
                detail="Owner prohibits automated access to the named source unit under section 4"))))
    test("salvage: copyright alone is not a noncopyright blocker", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(route="blocked", blocker="copyright", detail="No licence")),
        "blocker"))
    test("salvage: placeholder blocker fails", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(route="blocked", blocker="patent", detail="TODO")), "placeholder"))
    test("salvage: unknown build test reference fails", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(plan, acceptance="invented-test")), "invented-test"))
    test("salvage: same acceptance and control fails", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(plan, negative_control=plan["acceptance"])), "negative"))
    test("salvage: not-applicable independent plan fails", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(plan, implementation_plan="n/a: lesson only")), "implementation plan"))
    test("salvage: unfrozen build-own oracle fails", lambda: check(
        lambda c, r: (c.update(licence_salvage=copy.deepcopy(plan)),
                      next(t for t in r["tests"] if t["id"] == plan["acceptance"]).update(frozen=False)), "not frozen"))
    test("salvage: code route is not a build-own plan", lambda: check(
        lambda c, r: c.update(licence_salvage=dict(plan, route="narrow-port")), "route"))
    def legacy():
        path = PACKAGE / "schemas/run-1.0.schema.json"
        assert fm.digest(path.read_bytes()) == "3300aec48b685d99b17f4fb16c88f65f144467d852b284adfc9e340fbe81ba40", fm.digest(path.read_bytes())
        old = fm.load_json(PACKAGE / "tests/fixtures/schema-1.0/synthetic-run.json")
        assert fm.record_schema_errors(old) == []
        old["candidates"][0]["licence_salvage"] = plan
        assert any("unknown field licence_salvage" in e for e in fm.record_schema_errors(old))
        return "frozen 1.0 rejects the optional 1.1 extension"
    test("salvage: schema 1.0 stays byte frozen", legacy)
    test("salvage: licence option never clears selected restricted reuse", lambda: check(
        lambda c, r: (r["candidates"].pop(), r["candidates"][0]["rights"].update(status="restricted"),
                      r["candidates"][0].update(licence_salvage=copy.deepcopy(plan))), "rights unresolved"))
    test("salvage: nonlicence deferral retains backward compatibility", lambda: check(
        lambda c, r: (c.update(alternative="Runtime cost exceeds the product budget"),
                      c["rights"].update(status="reviewed", route="licensed-reuse"))))
    def report():
        r = copy.deepcopy(base)
        r["candidates"][-1]["licence_salvage"] = plan
        text = fm.report(r, fm.check(r, root)).replace("\\", "")
        assert "Build our own" in text and "Reuse donor" in text and plan["implementation_plan"] in text, text
        section = text.split("### excluded-core", 1)[1]
        assert section.index(plan["implementation_plan"]) < section.index("rejected"), section
        return "build-own and reuse are explicit"
    test("salvage: report distinguishes build our own from reuse", report)

    lite_base = (PACKAGE / "tests/fixtures/lite/DOSSIER.md").read_text(encoding="utf-8")
    donor = "| D3 | https://example.invalid/blocked | unpinned | Python | unknown | blocked: missing {spelling} |\n"
    header = ("\n| Excluded candidate | Donor | Phase | Reason | Route | Implementation plan or blocker detail | Acceptance | Negative control | Blocker |\n"
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
    buildrow = "| X1 | D3 | rejected | licence-only | {route} | Build our own membership ledger from requirements, copying no donor material | T1 | T2 | n/a: build option |\n"

    def lite(name, spelling="licence", row=None, needle=None):
        folder = root / name
        shutil.copytree(PACKAGE / "tests/fixtures/lite", folder)
        donor_line = next(line for line in lite_base.splitlines() if line.startswith("| D2 |"))
        text = lite_base.replace(donor_line + "\n", donor_line + "\n" + donor.format(spelling=spelling), 1)
        if row is not None:
            text += header + row
        path = folder / "DOSSIER.md"
        path.write_text(text, encoding="utf-8")
        p = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/frankenmine.py"), "check-lite", str(path)],
                           capture_output=True, text=True, timeout=30)
        data = json.loads(p.stdout)
        if needle:
            assert p.returncode != 0 and any(needle in x for x in data["problems"]), data
        else:
            assert p.returncode == 0 and data["status"] == "lite-complete", data
        return data["problems"]

    for spelling in ("licence", "license"):
        test("salvage lite: blocked " + spelling + " donor cannot disappear", lambda s=spelling:
             lite("missing-" + s, s, needle="excluded"))
    for route in ("reimplementation-idea", "pattern-only"):
        test("salvage lite: explicit build plan " + route, lambda rt=route:
             lite("build-" + rt, row=buildrow.format(route=rt)))
    test("salvage lite: pattern-only lesson alone fails", lambda: lite("pattern-no-plan",
        row=buildrow.format(route="pattern-only").replace("Build our own membership ledger from requirements, copying no donor material", "n/a: lesson only"),
        needle="implementation plan"))
    test("salvage lite: named terms blocker passes", lambda: lite("terms", row=
         "| X1 | D3 | rejected | licence-only | blocked | Source access prohibited by owner terms section 4 | n/a: source access blocked | n/a: source access blocked | terms |\n"))
    test("salvage lite: unknown tests fail", lambda: lite("bad-test",
        row=buildrow.format(route="reimplementation-idea").replace("| T1 |", "| invented-test |"), needle="invented-test"))
    test("salvage lite: fake other reason cannot mask blocked licence", lambda: lite("masked",
        row=buildrow.format(route="pattern-only").replace("licence-only", "other").replace("Build our own membership ledger from requirements, copying no donor material", "n/a: lesson only"), needle="implementation plan"))

    def policy():
        text = (PACKAGE / "references/seams-and-bridges.md").read_text(encoding="utf-8")
        for phrase in ("Restrictive or missing licences never silently drop salvage", "no copied code, text, weights or assets",
                       "Reading code is not clean-room", "patent", "terms", "trademark", "hard-line",
                       "pattern-only lesson alone", "own acceptance and negative-control tests"):
            assert phrase in text, phrase
        assert "licence salvage" in (PACKAGE / "SKILL.md").read_text(encoding="utf-8").casefold()
        assert "Excluded candidate" in (PACKAGE / "examples/lite-dossier.md").read_text(encoding="utf-8")
        return "rule, exposure limits and lite authoring path are discoverable"
    test("salvage: policy preserves copyright and noncopyright boundaries", policy)

    def package_version():
        archive_path = root / "frankenmine-0.3.4.skill"
        result = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/package.py"),
                                 "--output", str(archive_path)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("frankenmine/MANIFEST.json"))
            assert manifest.get("version") == "0.3.4", manifest.get("version")
            names = {r["path"] for r in manifest["files"]}
            assert {"tests/licence_salvage_tests.py", "tests/licence_salvage_controls.py"} <= names
        return "0.3.4 archive manifest includes salvage tests and controls"
    test("salvage: package manifest carries release version and controls", package_version)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--only", help="run only test names containing this text (for targeted broken-copy controls)")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    def test(name, fn):
        if args.only and args.only not in name:
            return
        try:
            records.append(dict(name=name, status="pass", detail=fn()))
        except Exception:
            records.append(dict(name=name, status="fail", raw=traceback.format_exc()))
    run_tests(test, args.output)
    result = dict(total=len(records), passed=sum(x["status"] == "pass" for x in records),
                  failed=sum(x["status"] == "fail" for x in records), tests=records)
    (args.output / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("total", "passed", "failed")}))
    raise SystemExit(bool(result["failed"]) or not result["total"])
