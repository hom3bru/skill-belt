"""0.3.4: rules the documents state that the 0.3.3 checker left open.

Each case reached design-ready, or crashed, on 0.3.3 (reproduced 2026-11-21). Every blocked case is paired with
the same record in its accepted form, so a rule that refused everything would fail here too.
"""
import copy
import os

from fixture_builder import PACKAGE, fm, make_run, accept_review

TRACE = {"accept-game": ["once"], "accept-math": ["exact"], "integrate-game-math": ["once", "exact"]}


def run_tests(test, scratch):
    def ready(name, reviewer="Synthetic positive-control reviewer"):
        root = scratch / ("enforce-" + name)
        run = make_run(root)
        accept_review(run, root, reviewer=reviewer)
        run["unresolved"] = []
        assert fm.check(run, root) == [], fm.check(run, root)
        return root, run

    def traced(run):
        for t in run["tests"]:
            if t["id"] in TRACE:
                t["requirements"] = list(TRACE[t["id"]])
        run["unknowns"] = []
        return run

    def has(errors, needle):
        assert any(needle in e for e in errors), (needle, errors)

    def dropped_requirement_cannot_leave_by_dropping_the_trace_fields():
        root, prior = ready("continuation")
        traced(prior)
        prior["brief"]["requirements"].append(dict(id="audit", criterion="Every rejected event is logged with its identity"))
        prior["requirement_coverage"].append(dict(requirement="audit", by=["new:AuditLog"]))
        next(t for t in prior["tests"] if t["id"] == "accept-game")["requirements"] = ["once", "audit"]
        assert fm.check(prior, root) == [], fm.check(prior, root)
        (root / "prior.json").write_text(fm.encode(prior), encoding="utf-8")
        current = copy.deepcopy(prior)
        current["prior_record"] = dict(path="prior.json", sha256=fm.digest((root / "prior.json").read_bytes()))
        assert fm.check(current, root) == [], "a continuation that keeps every requirement stays ready"
        current["brief"]["requirements"] = [r for r in current["brief"]["requirements"] if r["id"] != "audit"]
        current["requirement_coverage"] = [e for e in current["requirement_coverage"] if e["requirement"] != "audit"]
        for t in current["tests"]:
            if "requirements" in t:
                t["requirements"] = [r for r in t["requirements"] if r != "audit"]
        has(fm.check(current, root), "prior requirement audit was dropped")
        del current["unknowns"]
        for t in current["tests"]:
            t.pop("requirements", None)
        assert not fm.uses_trace(current), "the continuation now carries no 0.3.2 field"
        has(fm.check(current, root), "prior requirement audit was dropped")
        return "a prior record that used the trace keeps its requirements listed in the next record"

    def legacy_continuation_of_a_legacy_record_keeps_its_result():
        root, prior = ready("legacy-continuation")
        (root / "prior.json").write_text(fm.encode(prior), encoding="utf-8")
        current = copy.deepcopy(prior)
        current["prior_record"] = dict(path="prior.json", sha256=fm.digest((root / "prior.json").read_bytes()))
        assert fm.check(current, root) == [], fm.check(current, root)
        return "neither record uses the trace, so the trace rules stay off"

    def oracle_independence_ignores_letter_case_and_separators():
        root, run = ready("oracle-case")
        data = (root / "donors/game_save/checkpoint.py").read_bytes()
        test_row = next(t for t in run["tests"] if t["id"] == "accept-game")
        for spelling in ("Donors/game_save/checkpoint.py", "donors/Game_Save/CHECKPOINT.py", "donors/./game_save/checkpoint.py"):
            test_row.update(oracle=spelling, oracle_sha256=fm.digest(data))
            if (root / spelling).is_file():  # a case-sensitive file system has no such file to open
                has(fm.check(run, root), "is a donor file or sits in a donor snapshot folder")
        return "an oracle that opens a donor snapshot is refused however its path is written"

    def package_guard_sees_other_spellings_of_the_skill_folder():
        assert fm.inside_package(PACKAGE / "x.json")
        assert not fm.inside_package(PACKAGE.parent / "elsewhere" / "x.json")
        if os.name != "nt":
            return "not applicable: Windows path spellings"
        package = str(PACKAGE)
        drive, rest = os.path.splitdrive(package)
        for spelling in ("\\\\?\\" + package + "\\x.json",
                         "\\\\localhost\\" + drive[0] + "$" + rest + "\\x.json",
                         package + " \\x.json",
                         "\\\\?\\" + package + "\\new-folder\\deeper\\x.json"):
            assert fm.inside_package(spelling), spelling
        assert not fm.inside_package("\\\\?\\" + str(PACKAGE.parent / "elsewhere") + "\\x.json")
        return "extended-length, local UNC and trailing-space spellings are inside the package"

    def review_report_must_name_the_reviewer_as_a_name():
        root, run = ready("review-name", reviewer="Ann")
        assert run["review"]["reviewer"] == "Ann"
        report = root / run["review"]["report"]["path"]
        level = run["review"]["independence"]
        report.write_text("Draft only. No reviewer has looked at this. Planning notes; " + level + " review still pending.\n", encoding="utf-8")
        run["review"]["report"]["sha256"] = fm.digest(report.read_bytes())
        has(fm.check(run, root), "review report does not name the recorded reviewer")
        report.write_text("Reviewer: Ann (" + level + "). Findings adjudicated below.\n", encoding="utf-8")
        run["review"]["report"]["sha256"] = fm.digest(report.read_bytes())
        assert fm.check(run, root) == [], fm.check(run, root)
        return "'planning' no longer stands in for reviewer Ann"

    def requirement_needs_a_naming_test_that_can_still_prove_it():
        for status in ("blocked", "skipped", "fail"):
            root, run = ready("trace-" + status)
            run["unknowns"] = []
            run["tests"].append(dict(id="trace-only", purpose="product", spec="Proves once and exact end to end",
                                     oracle="oracle.py", oracle_sha256=run["tests"][0]["oracle_sha256"], frozen=True,
                                     status=status, requirements=["once", "exact"]))
            errors = fm.check(run, root)
            has(errors, "requirement once: every frozen test naming it is failed, skipped or blocked")
            has(errors, "requirement exact: every frozen test naming it is failed, skipped or blocked")
        root, run = ready("trace-planned")
        traced(run)
        assert fm.check(run, root) == [], fm.check(run, root)
        return "a blocked, skipped or failed test alone does not trace a requirement; a planned one still does"

    def non_text_schema_version_is_a_message():
        for value in ([], {}, ["1.1"], 1.1, None, True):
            errors = fm.record_schema_errors({"schema_version": value})
            assert errors and "unsupported schema_version" in errors[0], (value, errors)
        return "a list or object schema_version is reported, not raised"

    def placeholder_commit_is_not_a_pin():
        assert not fm.is_real_pin("0" * 40)
        assert not fm.is_real_pin("0" * 64)
        assert fm.is_real_pin("1" + "0" * 39)
        assert fm.is_real_pin("a3f1c9" + "0" * 34)
        return "an all-zero hash is refused as a pin"

    test("0.3.4 trace: a continuation cannot drop a prior requirement by dropping every trace field",
         dropped_requirement_cannot_leave_by_dropping_the_trace_fields)
    test("0.3.4 trace: a legacy continuation of a legacy record keeps its result",
         legacy_continuation_of_a_legacy_record_keeps_its_result)
    test("0.3.4 oracle: independence ignores letter case and path spelling",
         oracle_independence_ignores_letter_case_and_separators)
    test("0.3.4 guard: other spellings of the skill folder are inside the package",
         package_guard_sees_other_spellings_of_the_skill_folder)
    test("0.3.4 review: the report names the reviewer as a name, not a substring",
         review_report_must_name_the_reviewer_as_a_name)
    test("0.3.4 trace: a requirement needs a naming test that can still prove it",
         requirement_needs_a_naming_test_that_can_still_prove_it)
    test("0.3.4 schema: a non-text schema_version is a message, not a traceback",
         non_text_schema_version_is_a_message)
    test("0.3.4 pin: an all-zero hash is not a pin", placeholder_commit_is_not_a_pin)
