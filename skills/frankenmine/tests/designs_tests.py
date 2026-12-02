"""0.3 authored controls: map capabilities across donors, diverge into 2-3 contrasting designs, converge on one,
and keep the product's shape open while the process and dossier stay fixed.

The failing run this release answers produced one design, shaped by the old "default to an in-process modular
monolith" line, never mapped which donor capabilities overlapped, and needed a human to notice that a far lighter
shape fitted better. Written red first against 7500887 (0.2.4). Only authored fixtures and this package's helper
run; every write stays under the caller's results directory.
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
sys.path.insert(0, str(PACKAGE / "scripts"))
import lite_check  # noqa: E402

# check()/check-lite results of every shipped record at 7500887 (0.2.4), as canonical JSON; see legacy() below.
LEGACY_DIGEST = "bc511b45119c2f2323bb08623dbe575d5bb40613f88a30a903ce645ebd4c75c4"
LEGACY_RECORDS = (("examples/synthetic/run.json", "examples/synthetic"),
                  ("examples/no-fusion/run.json", "examples/no-fusion"),
                  ("tests/fixtures/schema-1.0/synthetic-run.json", "tests/fixtures/schema-1.0"),
                  ("tests/fixtures/schema-1.0/no-fusion-run.json", "tests/fixtures/schema-1.0"),
                  ("evidence/synthetic-run/worked-run.json", "evidence/synthetic-run"))
GAME_UNIT, MATH_UNIT = "donors/game_save/checkpoint.py", "donors/exact_math/total.js"
CAPABILITIES = [
    dict(id="cap-once", capability="Apply each replayed identity at most once",
         providers=[dict(donor="game", unit=GAME_UNIT)], kind="unique", chosen="component-game",
         reason="Serves requirement once; one small in-process check, so its usefulness outweighs its bloat"),
    dict(id="cap-exact", capability="Exact integer totals beyond 2**53",
         providers=[dict(donor="math", unit=MATH_UNIT)], kind="unique", chosen="component-math",
         reason="Serves requirement exact; no other source provides exact arithmetic"),
    dict(id="cap-validate", capability="Reject malformed input before any state change",
         providers=[dict(donor="game", unit=GAME_UNIT), dict(donor="math", unit=MATH_UNIT)], kind="similar",
         chosen="component-math",
         reason="One validation owner: the canonical-string rule covers the amount format the oracle exercises; "
                "the game check duplicates it"),
    dict(id="cap-novelty", capability="Report whether a call changed state",
         providers=[dict(donor="game", unit=GAME_UNIT)], kind="unique", chosen=None,
         reason="No open need: the replay counter is a hypothesis outside both requirements, and dropping it keeps "
                "the class small")]
DESIGNS = [
    dict(id="design-ledger",
         starting_point=dict(kind="anchor-donor", donor="game",
                             detail="Start from the checkpoint's identity-once lesson and add only what both "
                                    "requirements need"),
         shape="One in-process Python class the batch importer uses as a library", shape_family="library",
         scope="narrow", focus="Exact, replay-safe batch totals for one importer",
         leaves_out=["Operator replay counter", "Checkpoint persistence, which the caller owns"],
         parts=["component-game", "component-math", "new:ReplayTotal"],
         costs=dict(dependencies="none: standard library only", persistent_state="none: the caller persists checkpoints",
                    processes="One in-process class; no extra process", maintenance="One small class and its frozen oracle"),
         reason_against="Operators get no replay counter, so the donor-led novelty signal goes unused"),
    dict(id="design-service",
         starting_point=dict(kind="scope-width", detail="Widest scope: both requirements plus the operator audit hypothesis"),
         shape="Local import service with a SQLite ledger and an audit endpoint", shape_family="service", scope="broad",
         focus="Totals plus an operator-facing replay audit",
         leaves_out=["none: covers both requirements and the audit hypothesis"],
         parts=["game-port", "component-math", "new:ImportService", "new:SQLite ledger"],
         costs=dict(dependencies="SQLite through the standard library sqlite3 module",
                    persistent_state="A SQLite ledger file the service owns",
                    processes="One long-running local service process",
                    maintenance="Service lifecycle, schema migrations and the ported donor module"),
         reason_against="A process and a database for one in-memory ledger, with no isolation, runtime or scaling evidence",
         shape_changes=["changes the shape because the ported dedup module mutates shared state, which pushed the "
                        "ledger into its own process"]),
    dict(id="design-cli",
         starting_point=dict(kind="user-journey", detail="An operator runs one command over an export and reads the total"),
         shape="Single-file command-line script", shape_family="cli", scope="medium",
         focus="One-shot exact totals for operators who write no code",
         leaves_out=["A library API for other importers"],
         parts=["component-math", "new:replay-total CLI"],
         costs=dict(dependencies="none: standard library only", persistent_state="A checkpoint file beside the export",
                    processes="One short-lived process per run", maintenance="Argument parsing and the frozen oracle"),
         reason_against="Duplicates the ledger the importer already embeds, and resume needs a file convention")]
CHOSEN = dict(design="design-ledger", rationale="Narrowest shape that meets both requirements with no extra runtime; "
                                                "the service's audit is a hypothesis, not a requirement")
# 0.3.3: the 0.3.2 video rerun's pattern on the authored candidates. DS1 is a parent skill with two subskills, and DS2
# and DS3 are each subskill alone: same shape family, candidate parts a subset of DS1's. check passed it as design-ready.
SKILL_COSTS = dict(dependencies="none: standard library only", persistent_state="none: the caller persists checkpoints",
                   processes="none: runs inside the agent's own session", maintenance="Skill text and its frozen oracle")
SLICED = [
    dict(id="DS1", starting_point=dict(kind="product-shape", detail="A parent skill with a replay subskill and a totals "
                                                                    "subskill"),
         shape="Parent skill with replay and totals subskills", scope="broad",
         focus="Replay-safe exact totals through one parent skill", leaves_out=["A long-running import service"],
         parts=["component-game", "component-math", "new:Parent router"], costs=dict(SKILL_COSTS),
         reason_against="A parent and two subskills to maintain for two requirements"),
    dict(id="DS2", starting_point=dict(kind="scope-width", detail="Close the replay journey before adding totals"),
         shape="Focused replay skill", scope="narrow", focus="Apply each replayed identity at most once",
         leaves_out=["Exact totals"], parts=["component-game", "new:Replay skill"], costs=dict(SKILL_COSTS),
         reason_against="Meets only the replay requirement"),
    dict(id="DS3", starting_point=dict(kind="user-journey", detail="An operator totals one export and reads the sum"),
         shape="Focused totals skill", scope="narrow", focus="Exact totals beyond 2**53",
         leaves_out=["Replay safety"], parts=["component-math", "new:Totals skill"], costs=dict(SKILL_COSTS),
         reason_against="Meets only the exact-totals requirement")]
SLICED_CHOSEN = dict(design="DS1", rationale="The parent skill covers both requirements")
SLICE_DS2 = "design DS2 is a slice of design DS1: its candidate parts are a subset of DS1's in the same shape family"
SLICE_DS3 = "design DS3 is a slice of design DS1: its candidate parts are a subset of DS1's in the same shape family"
EXTRA_DONOR = dict(id="extra", url="fixture://extra", revision="unpinned", languages=["Python"], status="deferred",
                   reason="Deferred: outside this run's inspection budget", scope="Registration only",
                   blind_spots=["Not inspected"])
# Lite: the fixture's parts are P1 (pattern-only) and P2 (reimplementation from idea): 0 stitched, 2 borrowed.
LITE_HEADER = ("\n| Design | Starting point | Shape | Scope | Focus and exclusions | Parts | Stitched / borrowed | Costs | "
               "Strongest reason against |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
LITE_DS1 = ("| DS1 | anchor-donor: D1 membership lesson | One Python module | narrow | One deduplicated list; leaves "
            "out sync and tags | P1, P2, new:Store | 0 / 2 | none: standard library, one file, no process | Reports only "
            "a count of new entries |\n")
LITE_DS2 = ("| DS2 | user-journey: import, review, then export | Local web app with a database | broad | Review and "
            "tagging; leaves out sync | X1, P2, new:Web UI | 0 / 2 | A server process, a SQLite file and a UI to "
            "maintain | A process and a database without runtime evidence |\n")


def flat(text):
    return " ".join(text.split()).casefold()


def section(text, heading_pattern):
    match = re.search(r"^## (" + heading_pattern + r")[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
    return flat(match.group(2)) if match else ""


def run_tests(test, scratch):
    root = scratch / "designs"
    base = make_run(root)
    accept_review(base, root, reviewer="Synthetic positive-control reviewer")
    base["unresolved"] = []
    legacy_base = copy.deepcopy(base)  # the 0.2.4 shape: no capability map, no designs
    # A lawful code seam that belongs to the design not chosen; it stays in the record, rejected with a reason.
    port = copy.deepcopy(base["candidates"][0])
    port.update(id="game-port", phase="rejected", route="narrow-port",
                closure=["none: the unit imports nothing beyond the language runtime"],
                code_reuse_declined="Belongs to design-service, which was not chosen: a process and a database are not "
                                    "justified for one in-memory ledger")
    port["rights"].update(route="licensed-reuse", category="open-source", license="MIT",
                          obligations=["Keep the MIT notice in NOTICE"], rationale="Open-source unit; reuse keeps its notice")
    base["candidates"].append(port)
    base["capability_map"] = copy.deepcopy(CAPABILITIES)
    base["designs"] = copy.deepcopy(DESIGNS)
    base["chosen_design"] = copy.deepcopy(CHOSEN)

    def check(change=None, needle=None, only=False, record=None, absent=None):
        r = copy.deepcopy(base if record is None else record)
        if change:
            change(r)
        errors = fm.check(r, root)
        if needle:
            assert any(needle in e for e in errors), (needle, errors)
            if only:
                assert len(errors) == 1, errors
        else:
            assert errors == [], errors
        if absent:
            assert not any(absent in e for e in errors), (absent, errors)
        return errors

    def cap(ident):
        return lambda r: next(c for c in r["capability_map"] if c["id"] == ident)

    def design(ident):
        return lambda r: next(d for d in r["designs"] if d["id"] == ident)

    def cand(ident):
        return lambda r: next(c for c in r["candidates"] if c["id"] == ident)

    def edit(getter, **fields):
        return lambda r: getter(r).update(fields)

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

    # --- Backwards compatibility: the 0.3 rules apply only to a record that carries a designs block ----------------
    test("designs: a 0.3 record with a capability map and three designs is design-ready", lambda: check())
    test("designs: a 0.2.4-shaped record without a designs block stays design-ready", lambda: check(record=legacy_base))

    def legacy():
        found = {}
        for rel, folder in LEGACY_RECORDS:
            found[rel] = fm.check(fm.load_json(PACKAGE / rel), PACKAGE / folder)
        lite = lite_check.check_lite(PACKAGE / "tests/fixtures/lite/DOSSIER.md")
        found["tests/fixtures/lite/DOSSIER.md"] = dict(status=lite["status"], problems=lite["problems"],
                                                       escalate=lite["escalate"])
        digest = hashlib.sha256(json.dumps(found, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        assert digest == LEGACY_DIGEST, (digest, found)
        return {k: (len(v) if isinstance(v, list) else v["status"]) for k, v in found.items()}
    test("designs: every shipped 1.0 and 1.1 record keeps exactly its 0.2.4 validation result", legacy)

    def frozen_schema():
        old = fm.load_json(PACKAGE / "tests/fixtures/schema-1.0/synthetic-run.json")
        old.update(capability_map=[], designs=[], chosen_design=dict(CHOSEN))
        errors = fm.record_schema_errors(old)
        for field in ("capability_map", "designs", "chosen_design"):
            assert any("unknown field " + field in e for e in errors), (field, errors)
        return "frozen 1.0 rejects the 0.3 fields"
    test("designs: schema 1.0 stays frozen and rejects the 0.3 fields", frozen_schema)

    def init_scaffolds():
        path = root / "init" / "run.json"
        code, data = cli("init", path)
        assert code == 0, data
        run = fm.load_json(path)
        assert run.get("capability_map") == [] and run.get("designs") == [], sorted(run)
        assert fm.record_schema_errors(run) == [], fm.record_schema_errors(run)
        code, data = cli("check", path)
        assert code == 2 and any(e.startswith("designs: record 2-3 contrasting designs") for e in data["errors"]), data
        return "init writes empty capability_map and designs blocks; check names the missing designs"
    test("designs: init at 0.3 scaffolds the blocks that switch the 0.3 rules on", init_scaffolds)

    # --- AC1: the capability map ---------------------------------------------------------------------------------
    test("capability map: a designs record needs one", lambda: check(
        lambda r: r.pop("capability_map"), needle="capability_map: map capabilities across the reviewed donors",
        only=True))
    test("capability map: an empty map in a designs record blocks", lambda: check(
        lambda r: r.update(capability_map=[]), needle="capability_map: map capabilities across the reviewed donors"))
    test("capability map: similar needs two or more distinct providers", lambda: check(
        edit(cap("cap-once"), kind="similar"), needle="capability cap-once: kind similar needs two or more distinct "
        "providers", only=True))
    test("capability map: the same provider twice is still one provider", lambda: check(
        edit(cap("cap-validate"), providers=[dict(donor="math", unit=MATH_UNIT), dict(donor="math", unit=MATH_UNIT)]),
        needle="capability cap-validate: kind similar needs two or more distinct providers"))
    test("capability map: unique needs exactly one provider", lambda: check(
        edit(cap("cap-validate"), kind="unique"), needle="capability cap-validate: kind unique needs exactly one "
        "provider", only=True))
    test("capability map: a provider must name a known donor", lambda: check(
        lambda r: cap("cap-novelty")(r)["providers"].append(dict(donor="ghost", unit="ghost.py")),
        needle="capability cap-novelty: provider names unknown donor ghost"))

    def unreviewed(r):
        r["donors"].append(dict(EXTRA_DONOR))
        cap("cap-novelty")(r)["providers"] = [dict(donor="extra", unit="extra.py")]
    test("capability map: a provider must be a reviewed donor", lambda: check(
        unreviewed, needle="capability cap-novelty: provider donor extra is not reviewed", only=True))
    test("capability map: chosen must name a known candidate", lambda: check(
        edit(cap("cap-novelty"), chosen="ghost"), needle="capability cap-novelty: chosen names unknown candidate ghost"))
    test("capability map: the chosen implementation must be selected", lambda: check(
        edit(cap("cap-novelty"), chosen="game-port"), needle="capability cap-novelty: chosen candidate game-port is not "
        "selected", only=True))
    test("capability map: the chosen implementation must come from a provider", lambda: check(
        edit(cap("cap-once"), chosen="component-math"), needle="capability cap-once: chosen candidate component-math "
        "comes from donor math, not one of its providers", only=True))
    test("capability map: one capability cannot be listed twice to keep two implementations", lambda: check(
        lambda r: r["capability_map"].append(dict(copy.deepcopy(cap("cap-validate")(r)), id="cap-validate-2",
                                                  capability="  reject MALFORMED input before any state change ",
                                                  chosen="component-game")),
        needle="capability cap-validate-2: listed twice (same capability as cap-validate)", only=True))
    test("capability map: chosen is one candidate or null, never a list", lambda: check(
        edit(cap("cap-validate"), chosen=["component-game", "component-math"]), needle="chosen: expected string|null"))
    test("capability map: a dropped capability with a not-needed reason passes", lambda: check(
        edit(cap("cap-novelty"), reason="Not needed: no requirement asks for it")))
    for reason, needle in (("TBD", "placeholder reason"), ("n/a: lesson only", "placeholder reason"),
                           ("Different domain", "domain or purpose mismatch alone"),
                           ("Built for games, not for batch imports", "domain or purpose mismatch alone")):
        test("capability map: a dropped capability needs a concrete reason: " + reason, lambda x=reason, n=needle: check(
            edit(cap("cap-novelty"), reason=x), needle="capability cap-novelty: dropped; " + n))
    test("capability map: a kept capability needs a real reason", lambda: check(
        edit(cap("cap-once"), reason="TBD"), needle="capability cap-once: kept without a real reason", only=True))
    test("capability map: capability text cannot be a placeholder", lambda: check(
        edit(cap("cap-once"), capability="TODO"), needle="placeholder text in capability_map[cap-once].capability"))
    test("capability map: capability IDs share the stable-ID namespace", lambda: check(
        edit(cap("cap-once"), id="component-game"), needle="duplicate stable IDs"))
    test("capability map: a map without a designs block is still checked", lambda: check(
        lambda r: (r.pop("designs"), r.pop("chosen_design"), cap("cap-once")(r).update(kind="similar")),
        needle="capability cap-once: kind similar needs two or more distinct providers", only=True))

    # --- AC2: several designs, diverge then converge -----------------------------------------------------------------
    test("designs: an empty designs block blocks readiness", lambda: check(
        lambda r: (r.update(designs=[]), r.pop("chosen_design")), needle="designs: record 2-3 contrasting designs"))
    test("designs: two designs are enough", lambda: check(
        lambda r: r.update(designs=[d for d in r["designs"] if d["id"] != "design-cli"])))

    def one(reason=None):
        def change(r):
            r["designs"] = [d for d in r["designs"] if d["id"] == "design-ledger"]
            if reason is not None:
                r["chosen_design"]["one_design_reason"] = reason
        return change
    test("designs: one design needs a stated reason", lambda: check(
        one(), needle="designs: one design needs chosen_design.one_design_reason", only=True))
    test("designs: one design with a stated reason passes", lambda: check(one("The user asked for one design")))
    test("designs: a placeholder one-design reason fails", lambda: check(
        one("TBD"), needle="placeholder text in chosen_design.one_design_reason"))

    def four(r):
        extra = copy.deepcopy(design("design-cli")(r))
        extra.update(id="design-lib", shape="Reusable library package", parts=["component-game", "new:Library"],
                     starting_point=dict(kind="product-shape", detail="A reusable library other importers install"))
        r["designs"].append(extra)
    test("designs: at most three designs", lambda: check(four, needle="designs: at most three designs", only=True))
    test("designs: chosen_design is required", lambda: check(
        lambda r: r.pop("chosen_design"), needle="chosen_design: name the recommended design", only=True))
    test("designs: chosen_design must name a recorded design", lambda: check(
        lambda r: r["chosen_design"].update(design="design-ghost"), needle="chosen_design: names unknown design "
        "design-ghost"))
    test("designs: chosen_design rationale cannot be a placeholder", lambda: check(
        lambda r: r["chosen_design"].update(rationale="TBD"), needle="placeholder text in chosen_design.rationale"))
    test("designs: chosen_design without a designs block fails", lambda: check(
        lambda r: r.pop("designs"), needle="chosen_design: needs a designs block"))
    test("designs: the chosen design's parts must be selected", lambda: check(
        lambda r: design("design-ledger")(r)["parts"].append("game-port"),
        needle="chosen design design-ledger: part game-port is not selected", only=True))
    test("designs: every selected candidate is a part of the chosen design", lambda: check(
        lambda r: design("design-ledger")(r)["parts"].remove("component-game"),
        needle="chosen design design-ledger: selected candidate component-game is not one of its parts", only=True))
    test("designs: a part must name a candidate, new:<component> or existing:<product>", lambda: check(
        lambda r: design("design-cli")(r)["parts"].append("ghost"),
        needle="design design-cli: part ghost names no candidate", only=True))
    test("designs: new: needs a component name", lambda: check(
        lambda r: design("design-cli")(r)["parts"].append("new:"), needle="design design-cli: part new: needs a name"))
    test("designs: existing:<product> is a valid part", lambda: check(
        lambda r: design("design-cli")(r)["parts"].append("existing:Spreadsheet import")))
    # Every design passes the same checks: a design not chosen cannot rest on parts the chosen one could not use.
    test("designs: an unchosen design's code part needs code-reuse rights", lambda: check(
        lambda r: cand("game-port")(r)["rights"].update(route="idea-only"),
        needle="design design-service: part game-port route narrow-port reuses donor code; rights route idea-only "
               "does not permit it", only=True))
    test("designs: an unchosen design's source-available code needs permission", lambda: check(
        lambda r: cand("game-port")(r)["rights"].update(category="source-available"),
        needle="design design-service: part game-port: source-available code needs rights route permission",
        only=True))
    test("designs: an unchosen design's part needs resolved rights", lambda: check(
        lambda r: cand("game-port")(r)["rights"].update(route="unresolved"),
        needle="design design-service: part game-port rights unresolved or restricted"))
    test("designs: a deferred-route part cannot be a design part", lambda: check(
        lambda r: cand("game-port")(r).update(route="defer"),
        needle="design design-service: part game-port is on route defer"))

    def unreviewed_part(r):
        r["donors"].append(dict(EXTRA_DONOR))
        c = copy.deepcopy(cand("component-game")(r))
        c.update(id="extra-idea", donor="extra", phase="deferred")
        r["candidates"].append(c)
        design("design-cli")(r)["parts"].append("extra-idea")
    test("designs: a design part's donor must be reviewed", lambda: check(
        unreviewed_part, needle="design design-cli: part extra-idea donor extra is not reviewed", only=True))
    test("designs: an anchor-donor start names its donor", lambda: check(
        lambda r: design("design-ledger")(r)["starting_point"].pop("donor"),
        needle="design design-ledger: an anchor-donor starting point needs donor", only=True))
    test("designs: a starting-point donor must be known", lambda: check(
        lambda r: design("design-ledger")(r)["starting_point"].update(donor="ghost"),
        needle="design design-ledger: starting point names unknown donor ghost", only=True))
    test("designs: two designs may not share a starting point", lambda: check(
        lambda r: design("design-cli")(r).update(starting_point=copy.deepcopy(design("design-service")(r)
                                                                              ["starting_point"])),
        needle="designs design-service and design-cli start from the same point", only=True))
    test("designs: two designs with the same parts and shape are one design", lambda: check(
        lambda r: design("design-cli")(r).update(parts=list(design("design-ledger")(r)["parts"]),
                                                 shape=design("design-ledger")(r)["shape"].upper()),
        needle="designs design-ledger and design-cli have the same parts and shape", only=True))
    test("designs: the same parts in a different shape are a different design", lambda: check(
        lambda r: design("design-cli")(r).update(parts=list(design("design-ledger")(r)["parts"]))))

    def same_scope(reason=None):
        def change(r):
            for d in r["designs"]:
                d["scope"] = "broad"
            if reason is not None:
                r["chosen_design"]["same_scope_reason"] = reason
        return change
    test("designs: a narrow-and-deep and a broader design, or a reason", lambda: check(
        same_scope(), needle="designs: include a narrow-and-deep design and a broader one", only=True))
    test("designs: one scope with a stated reason passes", lambda: check(
        same_scope("The need is a single fixed job, so no narrower useful design exists")))
    test("designs: only medium and broad designs still lack a narrow one", lambda: check(
        lambda r: design("design-ledger")(r).update(scope="medium"),
        needle="designs: include a narrow-and-deep design and a broader one"))
    for field in ("reason_against", "focus", "shape"):
        test("designs: " + field + " cannot be a placeholder", lambda f=field: check(
            edit(design("design-cli"), **{f: "TBD"}), needle="placeholder text in designs[design-cli]." + f))
    test("designs: costs cannot be placeholders", lambda: check(
        lambda r: design("design-cli")(r)["costs"].update(processes="Unknown"),
        needle="placeholder text in designs[design-cli].costs.processes"))
    test("designs: leaves_out cannot be a placeholder", lambda: check(
        edit(design("design-cli"), leaves_out=["TODO"]), needle="placeholder text in designs[design-cli].leaves_out"))
    test("designs: a shape change must say why", lambda: check(
        lambda r: design("design-service")(r)["shape_changes"].append("moved to a service"),
        needle="design design-service: a shape change must read 'changes the shape because <reason>'", only=True))
    test("designs: a shape change with only the stem fails", lambda: check(
        lambda r: design("design-service")(r)["shape_changes"].append("changes the shape because "),
        needle="design design-service: a shape change must read 'changes the shape because <reason>'"))
    test("designs: design IDs share the stable-ID namespace", lambda: check(
        edit(design("design-cli"), id="component-math"), needle="duplicate stable IDs"))

    # A design not chosen stays recorded, and its code seams stay in the 0.2.4 ledger, across revisions.
    prior_path = save(base, "prior/rev1.json")
    prior_ref = dict(path="prior/rev1.json", sha256=fm.digest(prior_path.read_bytes()))
    test("designs: a revision that keeps every prior design passes", lambda: check(
        lambda r: r.update(prior_record=dict(prior_ref))))
    test("designs: a continuation may not drop a prior design", lambda: check(
        lambda r: (r.update(prior_record=dict(prior_ref)),
                   r.update(designs=[d for d in r["designs"] if d["id"] != "design-cli"])),
        needle="prior design design-cli was dropped", only=True))

    def drop_service(r):
        r["prior_record"] = dict(prior_ref)
        r["designs"] = [d for d in r["designs"] if d["id"] != "design-service"]
        r["candidates"] = [c for c in r["candidates"] if c["id"] != "game-port"]
    test("designs: an unchosen design's code seam stays in the 0.2.4 seam ledger", lambda: check(
        drop_service, needle="prior code seam game-port"))
    test("designs: dropping the unchosen design is named too", lambda: check(
        drop_service, needle="prior design design-service was dropped"))

    def cli_check():
        record = copy.deepcopy(base)
        record["chosen_design"]["design"] = "design-ghost"
        code, data = cli("check", save(record, "cli-design.json"))
        assert code == 2 and data["status"] == "design-blocked", data
        assert any("design-ghost" in e for e in data["errors"]), data
        return data["errors"]
    test("designs: CLI check exits 2 naming the design problem", cli_check)

    # --- Report: capability map and a side-by-side design comparison, recommended first ------------------------------
    def rendered(record):
        return fm.report(record, fm.check(record, root)).replace("\\", "")

    def report_capabilities():
        text = rendered(copy.deepcopy(base))
        assert "\n## Capability map\n" in text, text[:400]
        body = text.split("## Capability map", 1)[1].split("\n## ", 1)[0]
        assert "Similar: 1 · Unique: 3 · Kept: 3 · Dropped: 1" in body, body
        row = next(line for line in body.splitlines() if line.startswith("| cap-validate"))
        assert "similar" in row and "game: " + GAME_UNIT in row and "math: " + MATH_UNIT in row, row
        assert "component-math" in row and "One validation owner" in row, row
        dropped = next(line for line in body.splitlines() if line.startswith("| cap-novelty"))
        assert "| dropped |" in dropped and "No open need" in dropped, dropped
        return body.strip().splitlines()[:4]
    test("report: renders the capability map with similar, unique, kept and dropped", report_capabilities)

    def table(text):
        assert "\n## Designs\n" in text, text[:400]
        body = text.split("## Designs", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in body.splitlines() if line.startswith("|")]
        return body, {cells[0]: cells[1:] for cells in
                      ([c.strip() for c in row.strip("|").split(" | ")] for row in rows)}

    def report_designs():
        record = copy.deepcopy(base)
        record["designs"].reverse()  # the recommended design is listed last in the record
        body, rows = table(rendered(record))
        assert rows["Design"] == ["design-ledger (recommended)", "design-cli", "design-service"], rows["Design"]
        assert rows["Scope"] == ["narrow", "medium", "broad"], rows["Scope"]
        assert rows["Stitched · borrowed · new"] == ["0 · 2 · 1", "0 · 1 · 1", "1 · 1 · 2"], rows
        for label in ("Starting point", "Shape", "Focus", "Leaves out", "Parts", "Dependencies", "Persistent state",
                      "Processes", "Maintenance", "Strongest reason against", "Shape changes"):
            assert label in rows and len(rows[label]) == 3, (label, rows.get(label))
        assert rows["Starting point"][0].startswith("anchor-donor (game): Start from the checkpoint"), rows
        assert rows["Shape changes"][2].startswith("changes the shape because"), rows["Shape changes"]
        assert "- Recommended: design-ledger — Narrowest shape" in body, body
        return rows["Design"]
    test("report: a side-by-side design comparison puts the recommended design first", report_designs)

    def report_inert():
        record = copy.deepcopy(base)
        design("design-cli")(record)["focus"] = "Totals | audit <b>bold</b>"
        text = fm.report(record, fm.check(record, root))
        assert "\n## Designs\n" in text, text[:400]
        row = next(line for line in text.split("## Designs", 1)[1].splitlines() if line.startswith("| Focus"))
        assert "Totals \\| audit &lt;b&gt;bold&lt;/b&gt;" in row, row
        assert row.count(" | ") == 3, row
        return row
    test("report: design text renders inertly inside the comparison table", report_inert)

    def report_legacy():
        text = rendered(copy.deepcopy(legacy_base))
        assert "## Designs" not in text and "## Capability map" not in text, text[:300]
        return "no 0.3 sections for a record without them"
    test("report: a record without designs or a capability map gets no new sections", report_legacy)

    def report_cli():
        out = root / "report-out" / "DOSSIER.md"
        code, data = cli("report", save(base, "report-in.json"), "--output", out)
        assert code == 0, data
        text = out.read_text(encoding="utf-8").replace("\\", "")
        assert "## Capability map" in text and "| Design | design-ledger (recommended) |" in text, text[:600]
        return "CLI dossier carries both 0.3 sections"
    test("report: CLI dossier renders the capability map and designs", report_cli)

    def packet():
        record = copy.deepcopy(base)
        record["chosen_design"]["rationale"] = "SECRET-DESIGN-RATIONALE chosen because it is best"
        cap("cap-validate")(record)["reason"] = "SECRET-CAPABILITY-REASON for keeping one owner"
        out = root / "packet"
        code, data = cli("review-packet", save(record, "packet-run.json"), "--output", out)
        assert code == 0, data
        text = (out / "PACKET.md").read_text(encoding="utf-8")
        assert "SECRET-DESIGN-RATIONALE" not in text and "SECRET-CAPABILITY-REASON" not in text, text
        assert "\n## Candidate designs\n" in text and "\n## Capabilities across donors\n" in text, text[-600:]
        body = text.split("## Candidate designs", 1)[1].split("\n## ", 1)[0]
        order = re.findall(r"^- (design-\w+):", body, re.M)
        assert order == ["design-cli", "design-ledger", "design-service"], order  # by ID, never recommended first
        assert "recommended" not in body.casefold(), body
        assert "Local import service with a SQLite ledger" in body and "reason against" in body, body
        caps = text.split("## Capabilities across donors", 1)[1].split("\n## ", 1)[0]
        assert "cap-validate (similar)" in caps and "math: " + MATH_UNIT in caps, caps
        assert "the chosen design and its rationale" in text, text[:800]
        return order
    test("review-packet: shows every design by ID and withholds the choice", packet)

    # --- AC7: the optional lite Designs table, checked when present --------------------------------------------------
    fixture = (PACKAGE / "tests/fixtures/lite/DOSSIER.md").read_text(encoding="utf-8")

    def lite(name, rows=LITE_DS1 + LITE_DS2, bullets="- **Chosen design:** DS1\n", needle=None):
        folder = root / "lite" / name
        shutil.copytree(PACKAGE / "tests/fixtures/lite", folder)
        text = fixture.replace("\n## Readiness", LITE_HEADER + rows + "\n" + bullets + "\n## Readiness", 1)
        path = folder / "DOSSIER.md"
        path.write_text(text, encoding="utf-8")
        code, data = cli("check-lite", path)
        if needle:
            assert code == 2 and any(needle in p for p in data["problems"]), (needle, data)
        else:
            assert code == 0 and data["status"] == "lite-complete", data
        return data["problems"]
    test("lite designs: two contrasting designs with a chosen one pass", lambda: lite("ok"))
    test("lite designs: the chosen design must be named", lambda: lite(
        "no-chosen", bullets="", needle="designs table: name the recommended design in a 'Chosen design' bullet"))
    test("lite designs: the chosen design must be a row", lambda: lite(
        "ghost", bullets="- **Chosen design:** DS9\n", needle="chosen design DS9 is not a row of the designs table"))
    test("lite designs: one design needs a reason", lambda: lite(
        "one", rows=LITE_DS1, needle="designs table: one design needs a 'One design reason' bullet"))
    test("lite designs: one design with a reason passes", lambda: lite(
        "one-ok", rows=LITE_DS1, bullets="- **Chosen design:** DS1\n- **One design reason:** the user asked for one\n"))
    test("lite designs: at most three designs", lambda: lite(
        "four", rows=LITE_DS1 + LITE_DS2 + LITE_DS2.replace("DS2", "DS3").replace("user-journey", "product-shape") +
        LITE_DS2.replace("DS2", "DS4").replace("user-journey", "scope-width"),
        needle="designs table: record one to three designs"))
    test("lite designs: a starting point names its kind", lambda: lite(
        "kind", rows=LITE_DS1 + LITE_DS2.replace("user-journey:", "vibes:"),
        needle="design DS2 starting point must read '<kind>: <detail>'"))
    test("lite designs: an anchor donor must be known", lambda: lite(
        "anchor", rows=LITE_DS1.replace("anchor-donor: D1", "anchor-donor: D9"),
        needle="design DS1 anchor-donor starting point names unknown donor D9"))
    test("lite designs: two designs may not share a starting point", lambda: lite(
        "same-start", rows=LITE_DS1 + LITE_DS2.replace("user-journey: import, review, then export",
                                                       "anchor-donor: D1 membership lesson"),
        needle="designs DS1 and DS2 start from the same point"))
    test("lite designs: scope is narrow, medium or broad", lambda: lite(
        "scope", rows=LITE_DS1 + LITE_DS2.replace("| broad |", "| huge |"), needle="design DS2 scope must be narrow, "
        "medium or broad"))
    test("lite designs: a narrow and a broader design, or a reason", lambda: lite(
        "same-scope", rows=LITE_DS1 + LITE_DS2.replace("| broad |", "| narrow |"),
        needle="designs table: include a narrow-and-deep design and a broader one"))
    test("lite designs: one scope with a reason passes", lambda: lite(
        "same-scope-ok", rows=LITE_DS1 + LITE_DS2.replace("| broad |", "| narrow |"),
        bullets="- **Chosen design:** DS1\n- **Same scope reason:** both readings of the need are equally narrow\n"))
    test("lite designs: the chosen design names only known parts", lambda: lite(
        "ghost-part", rows=LITE_DS1.replace("P1, P2, new:Store", "P1, P2, P9") + LITE_DS2,
        needle="chosen design DS1 names unknown part P9"))
    test("lite designs: the chosen design carries every part", lambda: lite(
        "omits", rows=LITE_DS1.replace("P1, P2, new:Store", "P1, new:Store") + LITE_DS2,
        needle="chosen design DS1 omits part P2"))
    test("lite designs: counts read 'N / M'", lambda: lite(
        "count-form", rows=LITE_DS1 + LITE_DS2.replace("| 0 / 2 |", "| some |"),
        needle="design DS2 'Stitched / borrowed' must read 'N / M'"))
    test("lite designs: the chosen design's counts match its parts", lambda: lite(
        "count-wrong", rows=LITE_DS1.replace("| 0 / 2 |", "| 1 / 1 |") + LITE_DS2,
        needle="chosen design DS1 counts 1 / 1 but its parts stitch 0 and borrow 2"))

    # --- Text acceptance: AC3 to AC6, contracts and release hygiene ---------------------------------------------------
    skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
    designs_ref = PACKAGE / "references/designs.md"
    designs_text = flat(designs_ref.read_text(encoding="utf-8")) if designs_ref.is_file() else ""

    def need(text, phrases, where):
        missing = [p for p in phrases if p not in text]
        assert not missing, (where, missing)

    def text_ac3():
        answer = next(line for line in skill.splitlines() if line.startswith("- **Answer**"))
        need(flat(answer), ["then the designs, recommended first, for the user to pick or mix",
                            "stitched code units: n (ids) · borrowed ideas: m (ids)"], "SKILL.md Answer")
        need(section(designs_ref.read_text(encoding="utf-8") if designs_ref.is_file() else "", r"Present and choose"),
             ["present 2-3 designs, recommendation first", "focus and exclusions", "stitched and borrowed counts",
              "costs", "strongest reason against", "the user picks one or mixes them",
              "the best-existing, minimal-fresh and fusion comparison stays",
              "sanity check by ablation, applied to the chosen design", "not a replacement for the design step",
              "show the pareto set instead of a universal score", "choose `fusion` only when a donor unit is reused"],
             "designs.md Present and choose")
        return answer
    test("text: answers present the designs, recommended first, for the user to pick or mix", text_ac3)

    def text_ac4():
        assert "modular monolith" not in flat(skill), "SKILL.md still names a default product shape"
        seams = flat((PACKAGE / "references/seams-and-bridges.md").read_text(encoding="utf-8"))
        assert "modular monolith" not in seams, "seams-and-bridges still names a default product shape"
        need(seams, ["within the chosen product shape, prefer in-process routes"], "seams-and-bridges")
        need(section(skill, r"4\."), ["no product shape is the default", "within the chosen shape use the fewest "
              "moving parts", "only on isolation, runtime or scaling evidence", "sketch 2-3 contrasting designs"],
             "SKILL.md step 4")
        need(designs_text, ["a skill with scripts, a cli, an extension or app, a library, or a service",
                            "chosen by trade-offs, never by default", "there is no app-shaped template",
                            "the dossier's sections and process steps stay fixed"], "designs.md")
        return "no default product shape; fewest moving parts within the chosen one"
    test("text: a fixed process with an open product shape", text_ac4)

    def text_ac5():
        opening = re.search(r"^# Frankenmine\n\n([^\n]+)", skill, re.M).group(1)
        need(flat(opening), ["strongest at the job its design picks, narrow or broad"], "SKILL.md opening")
        assert "serving a real need" not in flat(opening), opening
        need(section(skill, r"4\."), ["breadth is a design choice: capabilities earn their place against the chosen "
                                      "focus"], "SKILL.md step 4")
        need(designs_text, ["strongest means strongest at the job the design picks",
                            "a do-everything design is a valid candidate and wins only when the comparison shows it is "
                            "most valuable", "a narrow design can win",
                            "trims a broad design as readily as it keeps a narrow one narrow",
                            "the smallest coherent product is the smallest one for the job its design picks"],
             "designs.md")
        return opening
    test("text: scope is a design choice, consistent with the smallest coherent product", text_ac5)

    def text_ac6():
        need(section(skill, r"4\."), ["re-rank remaining parts as each is decided"], "SKILL.md step 4")
        need(designs_text, ["after each part is decided, re-rank the remaining candidates by fit with the decided "
                            "collection", "shared runtime, data shapes and interfaces make a part cheaper",
                            "needed bridges make it costlier", "changes the shape because",
                            "per-piece narrowing", "neither drops a recorded seam"], "designs.md")
        assert "](continue-synthesis.md#carry-the-design-forward)" in designs_ref.read_text(encoding="utf-8")
        return "re-rank by fit as seams connect; redirect only with an explicit note"
    test("text: direction re-ranks as seams connect", text_ac6)

    def text_ac2():
        need(section(skill, r"4\."), ["read [designs](references/designs.md)"], "SKILL.md step 4")
        need(designs_text, ["anchor donor, a product shape, a user journey or a scope width",
                            "at least one narrow-and-deep design and one broader design",
                            "randomness lives only in ideation; evidence, rights and tests stay deterministic",
                            "every design passes the same checks", "similar (two or more providers)",
                            "unique (one provider)", "at most one implementation, one owner, with a reason",
                            "usefulness for the chosen focus outweighs its bloat", "\"no open need\" is valid"],
             "designs.md")
        need(section(skill, r"6\."), ["capabilities, designs, alternatives and decision"], "SKILL.md step 6")
        contracts = (PACKAGE / "references/contracts.md").read_text(encoding="utf-8")
        need(contracts, ["## Designs (0.3)", "capability_map", "chosen_design", "one_design_reason", "same_scope_reason",
                         "shape_changes", "| Design | Starting point |"], "contracts.md")
        return "designs reference, contract and SKILL.md links"
    test("text: capability map and designs are documented and linked", text_ac2)

    # --- 0.3.3: designs differ in kind; a same-family subset of another design is a slice, not an alternative --------
    # Written red first against e2665de (0.3.2). The failing fixture is the video rerun's DS1/DS2/DS3 pattern.
    def sliced(change=None, **chosen):
        r = copy.deepcopy(base)
        r["designs"] = copy.deepcopy(SLICED)
        r["chosen_design"] = dict(SLICED_CHOSEN, **chosen)
        if change:
            change(r)
        return r

    def family(**families):
        return lambda r: [d.update(shape_family=families[d["id"]]) for d in r["designs"] if d["id"] in families]

    def video_pattern():
        errors = check(record=sliced(), needle=SLICE_DS2)
        assert len(errors) == 2 and any(e.startswith(SLICE_DS3) for e in errors), errors
        assert all("(not declared on both, so taken as shared)" in e and "chosen_design.slice_reason" in e
                   for e in errors), errors
        return errors
    test("slices: the video rerun's parent skill and its two halves are refused", video_pattern)

    def video_cli():
        code, data = cli("check", save(sliced(), "sliced-run.json"))
        assert code == 2 and data["status"] == "design-blocked", data
        assert sorted(e.split(":")[0] for e in data["errors"]) == ["design DS2 is a slice of design DS1",
                                                                   "design DS3 is a slice of design DS1"], data
        return data["errors"]
    test("slices: CLI check calls the video pattern design-blocked, not design-ready", video_cli)
    test("slices: a family both designs declare is shared", lambda: check(
        record=sliced(family(DS1="skill", DS2="skill", DS3="skill")), needle=SLICE_DS2 + " (skill)"))
    test("slices: declared different shape families are alternatives, not slices", lambda: check(
        record=sliced(family(DS1="skill", DS2="cli", DS3="library"))))
    test("slices: a family declared on one side only is taken as shared", lambda: check(
        record=sliced(family(DS1="skill", DS2="cli")), needle=SLICE_DS3, only=True))
    test("slices: chosen_design.slice_reason lets a slice stand", lambda: check(
        record=sliced(slice_reason="The user asked to see the whole product beside each of its first slices")))
    test("slices: a placeholder slice_reason fails", lambda: check(
        record=sliced(slice_reason="TBD"), needle="placeholder text in chosen_design.slice_reason"))
    test("slices: existing: parts do not turn a slice into an alternative", lambda: check(
        record=sliced(lambda r: design("DS2")(r)["parts"].append("existing:Spreadsheet import")), needle=SLICE_DS2))

    def no_candidates(r):
        design("DS2")(r)["parts"] = ["existing:Spreadsheet import", "new:Replay skill"]
        r["designs"].remove(design("DS3")(r))
    test("slices: a design with no candidate parts is never a slice", lambda: check(record=sliced(no_candidates)))

    def overlap(r):
        design("DS2")(r)["parts"] = ["component-game", "game-port", "new:Replay skill"]
        r["designs"].remove(design("DS3")(r))
    test("slices: designs that each carry a candidate the other lacks are alternatives", lambda: check(
        record=sliced(overlap)))

    def same_candidates(r):
        design("DS2")(r)["parts"] = ["component-math", "component-game", "new:Replay skill"]
        r["designs"].remove(design("DS3")(r))
    test("slices: equal candidate parts in one shape family are one design", lambda: check(
        record=sliced(same_candidates), needle="designs DS1 and DS2 carry the same candidate parts in the same shape "
                                               "family", only=True))

    def same_parts_and_shape(r):
        cli_design, ledger = design("design-cli")(r), design("design-ledger")(r)
        cli_design.update(parts=list(ledger["parts"]), shape=ledger["shape"])
        for d in r["designs"]:
            d.pop("shape_family")
    test("slices: the same parts and shape are reported once, not again as a slice", lambda: check(
        same_parts_and_shape, needle="designs design-ledger and design-cli have the same parts and shape", only=True))

    def undeclared():
        errors = check(lambda r: [d.pop("shape_family") for d in r["designs"]],
                       needle="design design-cli is a slice of design design-ledger")
        assert any(e.startswith("design design-cli is a slice of design design-service") for e in errors), errors
        assert all("declare each design's shape_family if their shapes differ" in e for e in errors), errors
        return errors
    test("slices: nested designs without declared families are refused, and the error names the fix", undeclared)

    def schema_fields():
        for name in ("skill", "cli", "library", "service", "extension", "app"):
            good = sliced(family(DS1=name), slice_reason="The user asked to see the whole beside its first slices")
            assert fm.record_schema_errors(good) == [], (name, fm.record_schema_errors(good))
        errors = fm.record_schema_errors(sliced(family(DS1="microservice")))
        assert any(e.endswith("shape_family: invalid enum") for e in errors), errors
        return "six shape families and slice_reason accepted; any other family refused"
    test("slices: schema 1.1 takes shape_family from a closed list and accepts slice_reason", schema_fields)

    def report_family():
        record = sliced(family(DS1="skill", DS2="skill"), slice_reason="The user asked for the whole beside its slices")
        body, rows = table(rendered(record))
        assert rows.get("Shape family") == ["skill", "skill", "not declared"], rows.get("Shape family")
        assert "- Slice reason: The user asked for the whole beside its slices" in body, body
        return rows["Shape family"]
    test("slices report: the design comparison shows each shape family and any slice reason", report_family)

    def packet_question():
        out = root / "packet-sliced"
        code, data = cli("review-packet", save(sliced(family(DS1="skill")), "packet-sliced.json"), "--output", out)
        assert code == 0, data
        text = (out / "PACKET.md").read_text(encoding="utf-8")
        body = text.split("## Candidate designs", 1)[1].split("\n## ", 1)[0]
        need(flat(body), ["do at least two differ in mechanism, product shape or the owner of the main state or "
                          "authority", "or is one a slice of another"], "PACKET.md Candidate designs")
        assert re.search(r"^- DS1: .*; shape Parent skill with replay and totals subskills \(family skill\);", body,
                         re.M), body
        assert re.search(r"^- DS2: .*; shape Focused replay skill \(family not declared\);", body, re.M), body
        template = flat((out / "REVIEW-TEMPLATE.md").read_text(encoding="utf-8"))
        need(template, ["are the designs genuinely different?", "mechanism, product shape or the owner of the main "
                        "state or authority", "a slice of another", "the genuinely different design the author missed"],
             "REVIEW-TEMPLATE.md")
        legacy_out = root / "packet-legacy-033"
        code, _ = cli("review-packet", save(legacy_base, "packet-legacy-033.json"), "--output", legacy_out)
        assert code == 0 and "genuinely different" not in (legacy_out / "REVIEW-TEMPLATE.md").read_text(
            encoding="utf-8"), "a record without designs changed its review template"
        return "packet asks; template asks; a record without designs is unchanged"
    test("slices packet: the blind reviewer is asked whether the designs are genuinely different", packet_question)

    def text_slices():
        need(designs_text, ["at least two designs must differ in mechanism, product shape, or the owner of the main "
                            "state or authority", "differing only in scope is not enough",
                            "is a slice of that design, not an alternative", "narrow in its own right",
                            "existing tools orchestrated as-is", "palette-native", "capture-first recorder",
                            "`chosen_design.slice_reason`",
                            "hand it the brief and the evidence, not a design sketch"], "designs.md")
        contracts = flat((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"))
        need(contracts, ["`shape_family`", "`slice_reason`", "is a slice of it", "an undeclared family counts as "
                         "shared", "legacy digest"], "contracts.md")
        return "designs.md and contracts.md state the slice rule, its examples and the contractor warning"
    test("slices text: designs differ in kind, a same-family subset is a slice, and a contractor gets no sketch",
         text_slices)

    def release():
        assert re.search(r'^  version: "0\.3\.4"$', skill, re.M), "SKILL.md version"
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# Frankenmine 0.3.4\n"), readme[:40]
        changelog = (PACKAGE / "CHANGELOG.md").read_text(encoding="utf-8")
        assert re.findall(r"^## (\S+)", changelog, re.M)[0] == "0.3.4", "CHANGELOG top entry"
        package_py = (PACKAGE / "scripts/package.py").read_text(encoding="utf-8")
        assert '"tests/designs_tests.py"' in package_py and '"references/designs.md"' in package_py
        runner = (PACKAGE / "tests/run_tests.py").read_text(encoding="utf-8")
        assert 'PACKAGE/"tests/designs_tests.py"' in runner, "designs tests are not hashed by run_tests.py"
        assert "from designs_tests import run_tests" in runner and "designs_tests(test, scratch)" in runner, \
            "designs tests are not run by run_tests.py"
        archive_path = root / "frankenmine-0.3.4.skill"
        result = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/package.py"), "--output",
                                 str(archive_path)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("frankenmine/MANIFEST.json"))
        assert manifest["version"] == "0.3.4", manifest["version"]
        assert {"tests/designs_tests.py", "references/designs.md"} <= {row["path"] for row in manifest["files"]}
        return "0.3.4 in SKILL.md, README, CHANGELOG and the archive manifest; designs tests registered and hashed"
    test("release: version 0.3.0 and the designs tests are registered", release)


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
