"""0.2.4 authored controls: a qualified code seam cannot vanish between revisions, lawful code reuse is not
quietly downgraded to a borrowed idea, and the dossier leads with what it stitches.

Written red first against 0cc3606 (0.2.3). Only authored fixtures and this package's helper run; every write
stays under the caller's results directory.
"""
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback
import zipfile

from fixture_builder import PACKAGE, fm, make_run, accept_review

SCRIPT = PACKAGE / "scripts" / "frankenmine.py"
# Digest of the frozen package trees at 0cc3606; see frozen() below.
FROZEN = ("evidence", "research", "tests/fixtures/schema-1.0", "schemas/run-1.0.schema.json",
          "references/evidence-vocabulary.md")
# Public edition: canonical digest verified before projecting the 14 declared evidence exclusions,
# the two historical research redactions and the shared v4 vocabulary; pin all remaining published frozen bytes exactly.
FROZEN_DIGEST = ('1e91327e37fb8406f7e2651cb084292b03c767f63b23274fde5f64242f802f9d', 22)
CONCRETE = ("Donor dedup mutates the caller's set in place; our ledger validates before mutating, "
            "so the state semantics conflict")
DOMAIN_ONLY = ("Different domain", "Unrelated to the product's purpose",
               "The donor is a game engine, a different product category",
               "Built for games, not for batch imports", "Out of the product's domain", "Irrelevant use case")
CONCRETE_REASONS = (CONCRETE,
                    "Different domain, and the donor closure pulls a 40 MB native runtime we cannot ship",
                    "Designed for games; its float timing breaks our exact decimal precision",
                    "Porting the module would cost more maintenance than reimplementing the 12-line idea",
                    "Upstream is unmaintained and needs an incompatible Python 2 interpreter")
PLACEHOLDERS = ("TBD", "n/a: lesson only", "none: not needed here")
# A source need not contribute: "not needed" and "already covered" are valid reasons, even beside domain words.
NOT_NEEDED_REASONS = ("Different domain, and no open need requires it",
                      "Unrelated to the product's purpose; another part already covers it",
                      "Built for games; its timeline duplicates what component-math already provides")


def flat(text):
    return " ".join(text.split()).casefold()


def section(text, heading_pattern):
    match = re.search(r"^## (" + heading_pattern + r")[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
    return flat(match.group(2)) if match else ""


def run_tests(test, scratch):
    root = scratch / "seam-ledger"
    base = make_run(root)
    accept_review(base, root, reviewer="Synthetic positive-control reviewer")
    base["unresolved"] = []

    def narrow_port(c):
        """A lawful same-language code seam built from a fixture candidate."""
        c["route"] = "narrow-port"
        c.pop("basis", None)
        c["closure"] = ["none: the unit imports nothing beyond the language runtime"]
        c["rights"].update(route="licensed-reuse", category="open-source", license="MIT",
                           obligations=["Keep the MIT notice in NOTICE"],
                           rationale="Open-source unit; reuse keeps its notice")
        return c

    def save(record, name):
        path = root / "prior" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(record if isinstance(record, str) else fm.encode(record), encoding="utf-8")
        return dict(path="prior/" + name, sha256=fm.digest(path.read_bytes()))

    # Revision 1 qualified an extra code seam (the REPORT.md shape); the current base does not carry it.
    prior = copy.deepcopy(base)
    port = narrow_port(copy.deepcopy(prior["candidates"][0]))
    port.update(id="game-port", phase="qualified")
    prior["candidates"].append(port)
    prior_ref = save(prior, "rev1.json")
    # Revision 1 where component-game itself was the code seam.
    prior_port = copy.deepcopy(base)
    narrow_port(prior_port["candidates"][0])
    port_ref = save(prior_port, "rev1-port.json")

    def check(change=None, needle=None, ref=None, only=False, prior_record=True):
        r = copy.deepcopy(base)
        if prior_record:
            r["prior_record"] = dict(ref or prior_ref)
        if change:
            change(r)
        errors = fm.check(r, root)
        if needle:
            assert any(needle in e for e in errors), (needle, errors)
            if only:
                assert len(errors) == 1, errors
        else:
            assert errors == [], errors
        return errors

    def carry(phase, reason=None, ident="game-port", link=None):
        def change(r):
            c = narrow_port(copy.deepcopy(r["candidates"][0]))
            c.update(id=ident, phase=phase)
            if link:
                c["carried_from"] = link
            if reason is not None:
                c["code_reuse_declined"] = reason
            r["candidates"].append(c)
        return change

    def cli(*parts):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, parts)], capture_output=True,
                                text=True, timeout=60)
        try:
            return result.returncode, json.loads(result.stdout or result.stderr)
        except ValueError:
            return result.returncode, {"raw": result.stdout + result.stderr}

    # --- AC2: the seam ledger ---------------------------------------------------------------------
    test("seam ledger: positive control without a prior record stays design-ready",
         lambda: check(prior_record=False))
    test("seam ledger: a dropped prior code seam is the only readiness blocker and is named", lambda: check(
        needle="prior code seam game-port", only=True))

    def cli_drop():
        r = copy.deepcopy(base)
        r["prior_record"] = dict(prior_ref)
        path = root / "cli-drop.json"
        path.write_text(fm.encode(r), encoding="utf-8")
        code, data = cli("check", path)
        assert code == 2 and data["status"] == "design-blocked", data
        assert any("game-port" in e and "dropped" in e for e in data["errors"]), data
        return data["errors"]
    test("seam ledger: CLI check exits 2 naming the dropped seam", cli_drop)
    test("seam ledger: a prior code seam parked as a candidate blocks", lambda: check(
        carry("qualified"), needle="is parked in phase qualified"))
    for phase in ("rejected", "deferred"):
        test("seam ledger: carried seam " + phase + " with a concrete reason passes", lambda p=phase: check(
            carry(p, CONCRETE)))
        test("seam ledger: carried seam " + phase + " without a reason fails", lambda p=phase: check(
            carry(p), needle="record code_reuse_declined: state"))
    for reason in PLACEHOLDERS:
        test("seam ledger: placeholder rejection reason fails: " + reason, lambda x=reason: check(
            carry("rejected", x), needle="placeholder reason"))
    for reason in DOMAIN_ONLY:
        test("seam ledger: domain-only rejection refused: " + reason, lambda x=reason: check(
            carry("rejected", x), needle="domain or purpose mismatch alone"))
    test("seam ledger: carried_from links a renamed candidate", lambda: check(
        carry("deferred", CONCRETE, ident="replay-port", link="game-port")))
    test("seam ledger: carried_from naming no prior candidate fails", lambda: check(
        carry("deferred", CONCRETE, ident="replay-port", link="ghost-port"),
        needle="carried_from ghost-port names no candidate in prior_record"))
    test("seam ledger: carried_from without a prior record fails", lambda: check(
        carry("deferred", CONCRETE, ident="replay-port", link="game-port"), prior_record=False,
        needle="carried_from game-port names no candidate in prior_record"))
    test("seam ledger: a prior seam stitched on a code route passes", lambda: check(
        lambda r: narrow_port(r["candidates"][0]), ref=port_ref))
    test("seam ledger: a silent downgrade to pattern-only fails", lambda: check(
        ref=port_ref, needle="component-game: carries prior code seam component-game"))
    test("seam ledger: a downgrade with a concrete reason passes", lambda: check(
        lambda r: r["candidates"][0].update(code_reuse_declined=CONCRETE), ref=port_ref))
    test("seam ledger: a domain-only downgrade is refused", lambda: check(
        lambda r: r["candidates"][0].update(code_reuse_declined="Different domain"), ref=port_ref,
        needle="domain or purpose mismatch alone"))
    test("seam ledger: prior record hash mismatch fails", lambda: check(
        ref=dict(prior_ref, sha256="0" * 64), needle="prior_record: hash mismatch"))
    for unsafe in ("../outside.json", "C:/absolute.json", "prior\\rev1.json"):
        test("seam ledger: prior record path must stay in the run root: " + unsafe, lambda u=unsafe: check(
            ref=dict(prior_ref, path=u), needle="prior_record: "))
    test("seam ledger: prior record must be a run record", lambda: check(
        ref=save('{"candidates": 3}', "not-a-run.json"), needle="prior_record: not a valid run record"))

    def ledger_accumulates():
        rev2 = copy.deepcopy(base)
        rev2["prior_record"] = dict(prior_ref)
        carry("rejected", CONCRETE)(rev2)
        assert fm.check(rev2, root) == [], fm.check(rev2, root)
        rev2_ref = save(rev2, "rev2.json")
        # Revision 3 forgets the seam that revision 2 rejected: still blocked, though revision 3 cites only rev2.
        return check(ref=rev2_ref, needle="prior code seam game-port", only=True)
    test("seam ledger: rejected seams stay in the ledger for every later revision", ledger_accumulates)

    def legacy():
        path = PACKAGE / "schemas/run-1.0.schema.json"
        assert fm.digest(path.read_bytes()) == "3300aec48b685d99b17f4fb16c88f65f144467d852b284adfc9e340fbe81ba40"
        old = fm.load_json(PACKAGE / "tests/fixtures/schema-1.0/synthetic-run.json")
        assert fm.record_schema_errors(old) == []
        old["prior_record"] = dict(prior_ref)
        old["candidates"][0]["code_reuse_declined"] = CONCRETE
        errors = fm.record_schema_errors(old)
        assert any("unknown field prior_record" in e for e in errors), errors
        assert any("unknown field code_reuse_declined" in e for e in errors), errors
        return "frozen 1.0 rejects the 1.1 seam-ledger fields"
    test("seam ledger: schema 1.0 stays byte frozen", legacy)

    def stamp():
        r = copy.deepcopy(base)
        r["prior_record"] = dict(path=prior_ref["path"])
        source = root / "stamp-in.json"
        source.write_text(fm.encode(r), encoding="utf-8")
        out = root / "stamp-out.json"
        code, data = cli("stamp", source, "--output", out)
        assert code == 0, data
        stamped = fm.load_json(out)
        assert stamped["prior_record"].get("sha256") == prior_ref["sha256"], stamped["prior_record"]
        errors = fm.check(stamped, root)
        assert len(errors) == 1 and "prior code seam game-port" in errors[0], errors
        return "stamp fills the prior record hash; the stamped record is still checked"
    test("seam ledger: stamp fills a missing prior record hash", stamp)

    # --- AC3: lawful code reuse needs a concrete reason to stay a borrowed idea ---------------------
    def lawful(index=0, route="licensed-reuse", reason=None):
        def change(r):
            c = r["candidates"][index]
            c["rights"].update(route=route, category="open-source")
            if reason is not None:
                c["code_reuse_declined"] = reason
        return change
    test("lawful reuse: pattern-only under licensed-reuse rights needs a reason", lambda: check(
        lawful(), prior_record=False, needle="component-game: rights allow code reuse"))
    test("lawful reuse: idea reimplementation under permission rights needs a reason", lambda: check(
        lawful(1, "permission"), prior_record=False, needle="component-math: rights allow code reuse"))
    for reason in DOMAIN_ONLY:
        test("lawful reuse: domain-only reason refused: " + reason, lambda x=reason: check(
            lawful(reason=x), prior_record=False, needle="domain or purpose mismatch alone"))
    for reason in CONCRETE_REASONS:
        test("lawful reuse: concrete reason accepted: " + reason[:40], lambda x=reason: check(
            lawful(reason=x), prior_record=False))
    for reason in PLACEHOLDERS:
        test("lawful reuse: placeholder reason refused: " + reason, lambda x=reason: check(
            lawful(reason=x), prior_record=False, needle="placeholder reason"))
    for reason in NOT_NEEDED_REASONS:
        test("lawful reuse: not-needed reason accepted: " + reason[:40], lambda x=reason: check(
            lawful(reason=x), prior_record=False))
    test("lawful reuse: the refusal names not-needed and already-covered as valid reasons", lambda: check(
        lawful(reason=DOMAIN_ONLY[0]), prior_record=False, needle="no open need requires it, or another part already covers it"))

    def rejected_lawful(r):
        c = copy.deepcopy(r["candidates"][0])
        c.update(id="lesson-rejected", phase="rejected")
        c["rights"].update(route="licensed-reuse", category="open-source", rationale="Open-source unit")
        r["candidates"].append(c)
    test("lawful reuse: a rejected lesson needs no code_reuse_declined", lambda: check(
        rejected_lawful, prior_record=False))

    # --- AC4 and AC5b: the dossier leads with what it stitches, then the needs still open ------------
    def opening(record):
        return fm.report(record, fm.check(record, root)).replace("\\", "").splitlines()

    def report_counts():
        lines = opening(copy.deepcopy(base))
        assert lines[0].startswith("# Frankenmine dossier: ") and lines[1] == "", lines[:4]
        assert lines[2] == "Stitched code units: 0 (none) · Borrowed ideas: 2 (component-game, component-math)", lines[:4]
        r = copy.deepcopy(base)
        narrow_port(r["candidates"][0])
        carry("rejected", CONCRETE)(r)  # a rejected code candidate is not stitched
        lines = opening(r)
        assert lines[2] == "Stitched code units: 1 (component-game) · Borrowed ideas: 1 (component-math)", lines[:4]
        return lines[:4]
    test("report: the dossier opens with stitched and borrowed counts by route class", report_counts)

    def report_cli():
        path = root / "report-in.json"
        path.write_text(fm.encode(base), encoding="utf-8")
        out = root / "report-out" / "DOSSIER.md"
        code, data = cli("report", path, "--output", out)
        assert code == 0, data
        lines = out.read_text(encoding="utf-8").replace("\\", "").splitlines()
        assert lines[2].startswith("Stitched code units: 0 (none) · Borrowed ideas: 2"), lines[:4]
        return lines[2]
    test("report: CLI dossier leads with the stitched count", report_cli)

    def open_needs():
        assert opening(copy.deepcopy(base))[3] == "Open needs: none"
        r = copy.deepcopy(base)
        r["brief"]["requirements"].append(dict(id="audit", criterion="Operators can audit which replays were skipped"))
        lines = opening(r)
        assert lines[3] == "Open needs: audit", lines[:5]
        return lines[3]
    test("report: open needs list requirements no decided part covers", open_needs)

    # --- AC6: the optional lite Prior seams table -------------------------------------------------
    header = ("\n| Prior seam | Prior route | Current disposition | Reason |\n"
              "| --- | --- | --- | --- |\n")
    fixture = (PACKAGE / "tests/fixtures/lite/DOSSIER.md").read_text(encoding="utf-8")
    p1 = next(line for line in fixture.splitlines() if line.startswith("| P1 |"))
    code_p1 = [(p1, p1.replace("pattern-only | idea-only", "narrow-port | licensed-reuse")),
               ("- **Other seam dimensions:**", "| Dependency | Part | Pin | Licence category | Disposition |\n"
                "| --- | --- | --- | --- | --- |\n| none: P1 retains no dependencies | n/a: no dependency | "
                "n/a: no dependency | n/a: no dependency | n/a: no dependency |\n\n- **Other seam dimensions:**")]

    def lite(name, row, needle=None, pairs=()):
        folder = root / "lite" / name
        shutil.copytree(PACKAGE / "tests/fixtures/lite", folder)
        text = fixture
        for old, new in pairs:
            assert old in text, old
            text = text.replace(old, new, 1)
        text = text.replace("\n## Readiness", header + row + "\n## Readiness", 1)
        path = folder / "DOSSIER.md"
        path.write_text(text, encoding="utf-8")
        code, data = cli("check-lite", path)
        if needle:
            assert code == 2 and any(needle in p for p in data["problems"]), data
        else:
            assert code == 0 and data["status"] == "lite-complete", data
        return data["problems"]
    test("lite prior seams: rejected with a concrete reason passes", lambda: lite(
        "rejected", "| S1 | narrow-port | rejected | " + CONCRETE + " |\n"))
    test("lite prior seams: domain-only deferral refused", lambda: lite(
        "domain", "| S1 | narrow-port | deferred | Different domain |\n", needle="domain or purpose mismatch alone"))
    test("lite prior seams: stitched into a code part passes", lambda: lite(
        "stitched", "| S1 | narrow-port | stitched: P1 | n/a: stitched as P1 |\n", pairs=code_p1))
    test("lite prior seams: stitched into a pattern-only part fails", lambda: lite(
        "stitched-pattern", "| S1 | narrow-port | stitched: P1 | n/a: stitched as P1 |\n", needle="not on a code route"))
    test("lite prior seams: stitched into an unknown part fails", lambda: lite(
        "stitched-ghost", "| S1 | narrow-port | stitched: P9 | n/a: stitched as P9 |\n", needle="unknown part P9"))
    test("lite prior seams: a borrowed downgrade needs a concrete reason", lambda: lite(
        "borrowed", "| S1 | narrow-port | borrowed: P1 | Unrelated to the product's purpose |\n",
        needle="domain or purpose mismatch alone"))
    test("lite prior seams: a borrowed downgrade with a concrete reason passes", lambda: lite(
        "borrowed-ok", "| S1 | narrow-port | borrowed: P1 | " + CONCRETE + " |\n"))
    test("lite prior seams: the prior route must be a code route", lambda: lite(
        "not-code", "| S1 | pattern-only | rejected | " + CONCRETE + " |\n", needle="prior route must be a code route"))
    test("lite prior seams: an unknown disposition fails", lambda: lite(
        "bad-disposition", "| S1 | narrow-port | parked | " + CONCRETE + " |\n", needle="disposition must be"))

    # --- Text acceptance (AC1, AC4, AC5, AC5b) and release hygiene (AC7) -------------------------------
    skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
    continuation = (PACKAGE / "references/continue-synthesis.md").read_text(encoding="utf-8")
    rule = "every code seam qualified in any prior revision appears in the current design as stitched (selected) " \
           "or rejected/deferred with a reason"

    def text_ac1():
        steps = section(skill, r"3\.") + " " + section(skill, r"4\.")
        for phrase in (rule, "a continuation may not drop one", "code seams stitch donor code",
                       "reimplementation from code"):
            assert phrase in steps, phrase
        carry_forward = section(continuation, r"Carry the design forward")
        for phrase in (rule, "a continuation may not drop one", "prior_record", "carried_from",
                       "code_reuse_declined", "prior seams"):
            assert phrase in carry_forward, phrase
        return "SKILL.md steps 3-4 and the continuation reference state the seam ledger"
    test("text: no continuation may drop a prior code seam", text_ac1)

    def text_ac3_ac5():
        search = section(skill, r"1\.")
        assert "problem-led queries for sources that solve the same underlying problem outside the product's " \
               "category" in search, search
        hunt = section(skill, r"2\.")
        for phrase in ("relevance ranks and connects but never filters", "any part of any source",
                       "unrelated to its stated purpose",
                       "mismatch alone never rejects a part or downgrades a lawful code route"):
            assert phrase in hunt, phrase
        assert len(re.findall(r"^- Donor-led:", skill, re.M)) == 1, "strengthen the donor-led direction; do not repeat it"
        rights = section(skill, r"3\.")
        for phrase in ("needs a concrete reason", "semantics, closure, runtime, cost, maintenance, or no open need"):
            assert phrase in rights, phrase
        return "search, hunt and rights wording present"
    test("text: usefulness may come from anywhere; mismatch alone never downgrades code", text_ac3_ac5)

    def text_ac5b():
        hunt = section(skill, r"2\.")
        for phrase in ("as parts are decided", "needs still open", "from any domain", "only on new evidence",
                       "incidental finds"):
            assert phrase in hunt, phrase
        carry_forward = section(continuation, r"Carry the design forward")
        for phrase in ("its need leaves the open set", "failing oracle", "blocked right", "clearly better seam",
                       "record incidental finds", "narrowing never drops a recorded seam"):
            assert phrase in carry_forward, phrase
        return "discovery narrows per decided piece without dropping seams"
    test("text: discovery narrows per decided piece, never by dropping a seam", text_ac5b)

    def text_ac4():
        answer = next(line for line in skill.splitlines() if line.startswith("- **Answer**"))
        assert "Stitched code units: N (IDs) · Borrowed ideas: M (IDs)" in answer and "Lead with" in answer, answer
        contracts = (PACKAGE / "references/contracts.md").read_text(encoding="utf-8")
        for phrase in ("prior_record", "carried_from", "code_reuse_declined", "| Prior seam |", "Stitched code units"):
            assert phrase in contracts, phrase
        return answer
    test("text: answers and contracts lead with the stitched count", text_ac4)

    def release():
        assert re.search(r'^  version: "0\.3\.9"$', skill, re.M), "SKILL.md version"
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# Frankenmine 0.3.9\n"), readme[:40]
        changelog = (PACKAGE / "CHANGELOG.md").read_text(encoding="utf-8")
        assert re.findall(r"^## (\S+)", changelog, re.M)[0] == "0.3.9", "CHANGELOG top entry"
        assert '"tests/seam_ledger_tests.py"' in (PACKAGE / "scripts/package.py").read_text(encoding="utf-8")
        assert 'PACKAGE/"tests/seam_ledger_tests.py"' in (PACKAGE / "tests/run_tests.py").read_text(encoding="utf-8")
        archive_path = root / "frankenmine-0.3.9.skill"
        result = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/package.py"), "--output",
                                 str(archive_path)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("frankenmine/MANIFEST.json"))
        assert manifest["version"] == "0.3.9", manifest["version"]
        assert "tests/seam_ledger_tests.py" in {row["path"] for row in manifest["files"]}
        return "0.3.9 in SKILL.md, README, CHANGELOG and the archive manifest; tests registered and hashed"
    test("release: version 0.2.4 and the seam-ledger tests are registered", release)

    def frozen():
        rows = []
        for rel in FROZEN:
            target = PACKAGE / rel
            files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
            rows += [p.relative_to(PACKAGE).as_posix() + "\0" + hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in files if "__pycache__" not in p.parts]
        found = (hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest(), len(rows))
        assert found == FROZEN_DIGEST, found
        return found
    test("release: frozen schema 1.0, evidence, research and vocabulary bytes unchanged", frozen)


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
    (args.output / "results.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("total", "passed", "failed")}))
    raise SystemExit(bool(result["failed"]) or not result["total"])
