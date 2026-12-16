"""0.3.5: lessons from making adopt-adapt faster without losing quality.

The December 2026 skill-dna review informed these controls. Each checkable lesson gets a check in code and a case here that feeds it a deliberately
broken input the check must refuse, paired with an accepted form, so a rule that refused everything would fail too.
Lessons that live only in reference text get a wording pin whose detector is itself run on a broken copy.

- item 3: the review packet lists every candidate, rejected ones included, with dispositions withheld, and asks
  what looks under-rated or wrongly dropped (records without a designs block too).
- item 4: a label for what a source is or does ("Cypress is a browser test framework", "Radar fetches feeds, not
  signed archives") is refused as a reason for stitching no lawful code, unless it cites file:line evidence.
- item 6: every donor search records its outcome (results, none or error), and a continuation keeps every row.
- item 7: an optional per-donor risk record, in adopt-adapt's donor-risk shape, shown in the packet and report.
- items 2, 5, 9, 10 and 12: reference and SKILL.md wording.
"""
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from fixture_builder import PACKAGE, fm, make_run, accept_review
import authoring as fm_authoring  # scripts/ is on sys.path once fixture_builder is imported

SCRIPT = PACKAGE / "scripts" / "frankenmine.py"
UNDER_RATED = "Which listed candidate looks under-rated or wrongly dropped, and on what evidence?"
PHASE_WORDS = re.compile(r"\b(selected|rejected|deferred|design-reviewed|phase)\b", re.I)

# Item 4: the two reasons that lost real findings in the speed review (EV4 diag-cypress.json:96,99).
STEREOTYPES = ("Cypress is a browser test framework", "Radar fetches feeds, not signed archives")
# The same dismissal in other words: 'X is a Y', 'X is a <domain> tool', 'X is not a Y'.
SIMILAR = ("Playwright is just a testing library", "The donor is a game engine", "It is a CI tool, so it does not apply",
           "Grafana is not a database")
# The same labels in ordinary writing (0.3.5 review): a second sentence, Markdown or straight quotes around the name,
# a typographic apostrophe, a leading disposition, and a long opening clause before the contrast.
DRESSED = ("Cypress is a browser test framework. Our product needs exact decimal ledger replay across restarts and "
           "crashes.",
           "`Cypress` is a browser test framework",
           '"Cypress" is a browser test framework',
           "Radar’s fetcher is a feed reader",
           "Rejected: Cypress is a browser test framework",
           "Radar fetches RSS and Atom feeds over plain HTTP, not signed archives")
# Escapes that do not hold (0.3.5 review): a negated coverage word, and a version shaped like file:line.
FALSE_ESCAPES = ("Cypress is a browser test framework and does not overlap our ledger",
                 "Cypress is a browser test framework, unrelated to any duplicate work",
                 "Cypress is a browser test framework (see v12.3:1)")
# Negative controls: a concrete mismatch with file:line, a need or coverage reason, or no label at all.
ACCEPTED = ("Cypress is a browser test framework; donors/game_save/checkpoint.py:3 keeps its seen set in the caller, "
            "which the ledger cannot share",
            "Radar fetches feeds, not signed archives: radar/fetch.py:41 trusts the TLS session and never checks a "
            "signature",
            "Cypress is a browser test framework, and no open need requires its retry loop",
            "ledgerlib rounds through floats; exact_math keeps strings",
            "Donor dedup mutates the caller's set in place; our ledger validates before mutating, so the state "
            "semantics conflict",
            # The dressed forms still pass with real evidence or a positive coverage reason.
            "`Cypress` is a browser test framework. `donors/game_save/checkpoint.py:3` keeps its seen set in the caller",
            "Cypress is a browser test framework, and component-math already covers its retry loop")


def flat(text):
    return " ".join(text.split()).casefold()


def missing(text, phrases):
    """The phrases a document lacks, compared without case or line breaks."""
    body = flat(text)
    return [p for p in phrases if flat(p) not in body]


def rule_034(reason):
    """The 0.3.4 reason rule, reproduced to show which inputs it let through: domain words alone were the only label."""
    text = (reason or "").strip()
    if not text or fm.text_issue(text) or fm._NA_FORM.match(text) or fm._NONE_FORM.match(text):
        return "placeholder"
    if fm._DOMAIN_REASON.search(text) and not fm._CONCRETE_REASON.search(text):
        return "domain"
    return None


def packet_problems(packet, template, ids):
    """What a review packet gets wrong about candidates: hidden ones, shown dispositions, no under-rating question."""
    problems = []
    if "\n## Proposed parts\n" in packet:
        problems.append("lists only proposed parts")
    if "\n## Candidate parts\n" not in packet:
        return problems + ["no Candidate parts section"]
    body = packet.split("\n## Candidate parts\n", 1)[1].split("\n## ", 1)[0]
    listed = re.findall(r"^- ([\w-]+): donor", body, re.M)
    if listed != sorted(ids):
        problems.append("candidates listed " + repr(listed) + ", recorded " + repr(sorted(ids)))
    heads = "\n".join(line for line in body.splitlines() if line.startswith("- "))
    if PHASE_WORDS.search(heads):
        problems.append("a candidate line shows its disposition")
    preamble = packet.split("\n## Brief", 1)[0]
    if UNDER_RATED not in preamble:
        problems.append("the packet does not ask what looks under-rated")
    if "each part's disposition" not in preamble:
        problems.append("the packet does not say each part's disposition is withheld")
    # Ownership, interactions and derived pairs are drawn from the selected parts, so a claim that the selection
    # itself is withheld is false; the packet must say where the selection shows instead.
    if "which parts are selected" in preamble:
        problems.append("the packet claims the selection is withheld, but ownership and interactions show it")
    if "selection can be inferred" not in preamble:
        problems.append("the packet does not say the selection shows in ownership and interactions")
    if UNDER_RATED not in template:
        problems.append("the review template does not ask what looks under-rated")
    return problems


def run_tests(test, scratch):
    def cli(*parts):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, parts)], capture_output=True,
                                text=True, timeout=60)
        try:
            return result.returncode, json.loads(result.stdout or result.stderr)
        except ValueError:
            return result.returncode, {"raw": result.stdout + result.stderr}

    def ready(name):
        root = scratch / ("speed-lessons-" + name)
        run = make_run(root)
        accept_review(run, root, reviewer="Synthetic positive-control reviewer")
        run["unresolved"] = []
        assert fm.check(run, root) == [], fm.check(run, root)
        return root, run

    def rejected_port(run):
        """A lawful code seam the author rejected, as in designs_tests; through 0.3.4 a packet without designs hid it."""
        port = copy.deepcopy(run["candidates"][0])
        port.update(id="game-port", phase="rejected", route="narrow-port",
                    closure=["none: the unit imports nothing beyond the language runtime"],
                    code_reuse_declined="Belongs to a heavier design: a process and a database are not justified for "
                                        "one in-memory ledger")
        port["rights"].update(route="licensed-reuse", category="open-source", license="MIT",
                              obligations=["Keep the MIT notice in NOTICE"],
                              rationale="Open-source unit; reuse keeps its notice")
        run["candidates"].append(port)
        return port

    def has(errors, needle, only=False):
        assert any(needle in e for e in errors), (needle, errors)
        if only:
            assert len(errors) == 1, errors

    # --- item 3: every candidate in the packet, dispositions withheld, and the under-rating question -------------------
    def packet_lists_rejected_parts_without_designs():
        root, run = ready("packet")
        port = rejected_port(run)
        assert "designs" not in run and fm.check(run, root) == [], fm.check(run, root)
        source = root / "run-with-reject.json"
        source.write_text(fm.encode(run), encoding="utf-8")
        out = root / "packet-out"
        code, data = cli("review-packet", source, "--output", out)
        assert code == 0, data
        packet = (out / "PACKET.md").read_text(encoding="utf-8")
        template = (out / "REVIEW-TEMPLATE.md").read_text(encoding="utf-8")
        ids = [c["id"] for c in run["candidates"]]
        problems = packet_problems(packet, template, ids)
        assert problems == [], problems
        assert port["code_reuse_declined"] not in packet, "the rejection reason is a disposition and stays withheld"
        withheld = json.loads((out / "packet.json").read_text(encoding="utf-8"))["withheld"]
        assert "each part's disposition (selected, rejected or deferred)" in withheld, withheld
        assert "which parts are selected" not in withheld, withheld
        # The disclosure is true: the interactions name the selected parts and never the rejected one.
        section = packet.split("\n## Ownership and interactions\n", 1)[1].split("\n## ", 1)[0]
        assert "component-game" in section and "game-port" not in section, section
        # Broken copy: the earlier 0.3.5 draft, which claimed the selection was withheld and said nothing of where it
        # shows. The detector must refuse it.
        claimed = packet.replace("each part's disposition (selected, rejected or deferred)",
                                 "which parts are selected").replace(" " + fm_authoring.SELECTION_VISIBLE, "")
        assert claimed != packet and len(packet_problems(claimed, template, ids)) == 3, \
            packet_problems(claimed, template, ids)
        # Broken copies: the 0.3.4 packet (selected parts only), a line that shows its phase, a template without
        # the question. The detector must refuse each one, or the green result above proves nothing.
        hidden = re.sub(r"^- game-port: donor[^\n]*\n(?:  [^\n]*\n)*", "", packet, flags=re.M)
        assert hidden != packet and packet_problems(hidden, template, ids), "the detector missed a hidden reject"
        legacy = hidden.replace("\n## Candidate parts\n", "\n## Proposed parts\n")
        assert packet_problems(legacy, template, ids), "the detector missed the 0.3.4 heading"
        shown = re.sub(r"^(- game-port: donor[^\n]*)$", r"\1 (rejected)", packet, flags=re.M)
        assert shown != packet and packet_problems(shown, template, ids), "the detector missed a shown disposition"
        silent = template.replace(UNDER_RATED, "")
        assert silent != template and packet_problems(packet, silent, ids), "the detector missed a silent template"
        unasked = packet.replace(UNDER_RATED, "")
        assert unasked != packet and packet_problems(unasked, template, ids), "the detector missed a silent packet"
        return "a record without designs lists " + ", ".join(sorted(ids)) + "; four broken copies refused"
    test("0.3.5 packet: a record without designs lists every candidate, rejects included, and asks what is under-rated",
         packet_lists_rejected_parts_without_designs)

    # --- item 4: stereotype labels are not reasons ---------------------------------------------------------------------
    def stereotypes_refused_where_034_accepted():
        for reason in STEREOTYPES + SIMILAR + DRESSED + FALSE_ESCAPES:
            issue = fm.declined_reason_issue(reason)
            assert issue and "stereotype" in issue and "file:line" in issue, (reason, issue)
        for reason in STEREOTYPES:
            # The gap the report measured: the 0.3.4 rule returned None (accepted) for both real reasons.
            assert rule_034(reason) is None, (reason, rule_034(reason))
        for reason in ACCEPTED:
            assert fm.declined_reason_issue(reason) is None, (reason, fm.declined_reason_issue(reason))
        # Domain-only reasons keep their own message; the new clause does not change it.
        assert "domain or purpose mismatch alone" in fm.declined_reason_issue("Built for games, not for batch imports")
        return dict(refused=len(STEREOTYPES + SIMILAR + DRESSED + FALSE_ESCAPES), accepted=len(ACCEPTED))
    test("0.3.5 reasons: 'X is a Y' and 'X does A, not B' labels are refused; file:line, need or coverage pass",
         stereotypes_refused_where_034_accepted)

    def need_coverage_respects_clauses_and_apostrophes():
        cases = (
            ("Grafana is not a database; no open need requires its alerting", True),
            ("Radar fetches feeds, not archives; covered by component-feed", True),
            ("Cypress is a browser test framework and doesn’t overlap our ledger", False),
            ("Cypress is a browser test framework and doesn‘t overlap our ledger", False),
            ("Cypress is a browser test framework and does not overlap our ledger", False),
        )
        root, run = ready("need-coverage-clauses")
        part = run["candidates"][0]
        part["rights"].update(route="licensed-reuse", category="open-source", license="MIT",
                              obligations=["Keep the MIT notice in NOTICE"],
                              rationale="Open-source unit; reuse keeps its notice")
        for reason, expected in cases:
            assert fm.need_or_coverage(reason) is expected, (reason, expected)
            issue = fm.declined_reason_issue(reason)
            part["code_reuse_declined"] = reason
            errors = fm.check(run, root)
            if expected:
                assert issue is None, (reason, issue)
                assert errors == [], (reason, errors)
            else:
                assert issue and "stereotype" in issue, (reason, issue)
                has(errors, "record code_reuse_declined: a label for what the source is or does", only=True)
        assert fm.need_or_coverage("does not overlap") is False
        # All documented clause delimiters end the look-back, not just the semicolon above.
        for delimiter in ".;:!?":
            reason = "Grafana is not a database" + delimiter + " no open need requires its alerting"
            assert fm.need_or_coverage(reason) is True, reason
            assert fm.declined_reason_issue(reason) is None, reason
        return "clause-local negation and both curly apostrophes agree with the lawful-code refusal path"
    test("0.3.5 reasons: clause boundaries and curly apostrophes preserve need/coverage decisions",
         need_coverage_respects_clauses_and_apostrophes)

    def stereotype_in_code_reuse_declined():
        root, run = ready("declined")
        part = run["candidates"][0]
        part["rights"].update(route="licensed-reuse", category="open-source", license="MIT",
                              obligations=["Keep the MIT notice in NOTICE"],
                              rationale="Open-source unit; reuse keeps its notice")
        for reason in STEREOTYPES:
            part["code_reuse_declined"] = reason
            has(fm.check(run, root), part["id"] + ": rights allow code reuse but route pattern-only stitches no donor "
                "code; record code_reuse_declined: a label for what the source is or does", only=True)
        for reason in ACCEPTED:
            part["code_reuse_declined"] = reason
            assert fm.check(run, root) == [], (reason, fm.check(run, root))
        return ("a selected idea-route part with lawful code: both real stereotypes refused, " + str(len(ACCEPTED)) +
                " controls accepted")
    test("0.3.5 reasons: a stereotype cannot decline lawful donor code on a selected part",
         stereotype_in_code_reuse_declined)

    def stereotype_drops_no_capability():
        import designs_tests as dt
        root, run = ready("capability")
        rejected_port(run)
        run.update(capability_map=copy.deepcopy(dt.CAPABILITIES), designs=copy.deepcopy(dt.DESIGNS),
                   chosen_design=copy.deepcopy(dt.CHOSEN))
        assert fm.check(run, root) == [], fm.check(run, root)
        novelty = next(c for c in run["capability_map"] if c["id"] == "cap-novelty")
        for reason in STEREOTYPES:
            novelty["reason"] = reason
            has(fm.check(run, root), "capability cap-novelty: dropped; a label for what the source is or does",
                only=True)
        for reason in ACCEPTED:
            novelty["reason"] = reason
            assert fm.check(run, root) == [], (reason, fm.check(run, root))
        return "a dropped capability: both real stereotypes refused, " + str(len(ACCEPTED)) + " controls accepted"
    test("0.3.5 reasons: a stereotype cannot drop a capability", stereotype_drops_no_capability)

    def stereotype_in_lite_prior_seams():
        """The lite Prior seams table uses the same rule (lite_check.py calls declined_reason_issue)."""
        fixture = (PACKAGE / "tests/fixtures/lite/DOSSIER.md").read_text(encoding="utf-8")
        header = ("\n| Prior seam | Prior route | Current disposition | Reason |\n"
                  "| --- | --- | --- | --- |\n")
        assert "\n## Readiness" in fixture

        def lite(name, reason):
            folder = scratch / ("speed-lessons-lite-" + name)
            shutil.copytree(PACKAGE / "tests/fixtures/lite", folder)
            path = folder / "DOSSIER.md"
            path.write_text(fixture.replace("\n## Readiness", header + "| S1 | narrow-port | rejected | " + reason +
                                            " |\n\n## Readiness", 1), encoding="utf-8")
            return cli("check-lite", path)
        code, data = lite("stereotype", STEREOTYPES[0])
        assert code == 2 and any("prior seam S1 is rejected: a label for what the source is or does" in p
                                 for p in data.get("problems", [])), data
        code, data = lite("cited", STEREOTYPES[0] + "; snapshots/d1/seen.py:3 keeps its seen set in the caller, which "
                                                    "the ledger cannot share")
        assert code == 0 and data["status"] == "lite-complete", data
        return "check-lite refuses a stereotype Prior seams reason and accepts it with file:line evidence"
    test("0.3.5 reasons: a stereotype cannot reject a lite prior seam", stereotype_in_lite_prior_seams)

    # --- item 6: the query ledger ------------------------------------------------------------------------------------
    def rows():
        return [dict(id="search-1", source="PyPI and GitHub", query="exact decimal ledger replay", date="2026-12-06",
                     outcome="results", considered=["ledgerlib", "exact_math"], chosen=["exact_math"],
                     rejected=["ledgerlib"], reason="ledgerlib rounds through floats; exact_math keeps strings"),
                dict(id="search-2", source="grep inside donor math: donors/exact_math", query="checkpoint|resume",
                     date="2026-12-06", outcome="none", considered=[],
                     reason="Negative search: the math donor keeps no checkpoint or resume state"),
                dict(id="search-3", source="GitHub code search", query="replay ledger language:python",
                     date="2026-12-06", outcome="error", considered=[],
                     reason="HTTP 403: unauthenticated rate limit reached; the query did not run")]

    def outcomes_recorded():
        root, run = ready("ledger")
        run["discovery_searches"] = rows()
        assert fm.check(run, root) == [], fm.check(run, root)
        broken = [
            ("no outcome", lambda r: r[0].pop("outcome"),
             "discovery_searches[search-1]: record outcome (results, none or error"),
            ("results with nothing considered", lambda r: r[0].update(considered=[], chosen=[], rejected=[]),
             "discovery_searches[search-1]: outcome results needs the sources considered"),
            ("none that chose a source", lambda r: r[1].update(chosen=["exact_math"]),
             "discovery_searches[search-2]: outcome none cannot choose a source"),
            ("error that chose a source", lambda r: r[2].update(chosen=["exact_math"]),
             "discovery_searches[search-3]: outcome error cannot choose a source")]
        for name, change, needle in broken:
            record = copy.deepcopy(run)
            change(record["discovery_searches"])
            has(fm.check(record, root), needle, only=True)
        record = copy.deepcopy(run)
        record["discovery_searches"][0]["outcome"] = "maybe"
        assert any("outcome" in e for e in fm.check(record, root)), "an outcome outside the enum passed the schema"
        return [name for name, _, _ in broken] + ["outcome outside the enum"]
    test("0.3.5 searches: every row records results, none or error, and a failed or empty query is a valid row",
         outcomes_recorded)

    def pre_035_rows_stay_readable():
        root, run = ready("ledger-old")
        run["discovery_searches"] = rows()
        for row in run["discovery_searches"]:
            row.pop("outcome")
        run["discovery_searches"][0].update(considered=["ledgerlib", "exact_math"])
        assert fm.record_schema_errors(run) == [], "a 0.3.4-shaped row no longer loads"
        errors = fm.check(run, root)
        assert len(errors) == 3 and all("record outcome" in e for e in errors), errors
        text = fm.report(run, errors)
        assert text.count("outcome: not recorded") == 3, "report did not render the old rows"
        source = root / "old-rows.json"
        source.write_text(fm.encode(run), encoding="utf-8")
        code, data = cli("review-packet", source, "--output", root / "packet-old-rows")
        assert code == 0, data
        packet = (root / "packet-old-rows" / "PACKET.md").read_text(encoding="utf-8")
        assert packet.count("outcome not recorded") == 3, packet
        return "a record without outcomes loads, reports and packs; check names the field on each row"
    test("0.3.5 searches: a row written before 0.3.5 is reported, not a crash", pre_035_rows_stay_readable)

    def continuation_keeps_every_query():
        root, prior = ready("ledger-continuation")
        prior["discovery_searches"] = rows()
        # A prior record written before 0.3.5: its rows carry no outcome and still load as the prior record.
        for row in prior["discovery_searches"]:
            row.pop("outcome")
        (root / "prior.json").write_text(fm.encode(prior), encoding="utf-8")
        current = copy.deepcopy(prior)
        current["prior_record"] = dict(path="prior.json", sha256=fm.digest((root / "prior.json").read_bytes()))
        current["discovery_searches"] = rows()
        assert fm.check(current, root) == [], "a continuation that keeps and completes every row stays ready"
        dropped = copy.deepcopy(current)
        dropped["discovery_searches"] = [s for s in dropped["discovery_searches"] if s["id"] != "search-3"]
        has(fm.check(dropped, root), "discovery search search-3 from prior_record was dropped", only=True)
        # A prior record that already has outcomes: a later revision cannot rewrite the failed query into a success.
        (root / "prior-035.json").write_text(fm.encode(current), encoding="utf-8")
        later = copy.deepcopy(current)
        later["prior_record"] = dict(path="prior-035.json", sha256=fm.digest((root / "prior-035.json").read_bytes()))
        assert fm.check(later, root) == [], "a continuation that keeps every row as logged stays ready"
        rewritten = copy.deepcopy(later)
        rewritten["discovery_searches"][2].update(outcome="results", considered=["x"])
        has(fm.check(rewritten, root), "discovery search search-3 from prior_record changed its outcome", only=True)
        requeried = copy.deepcopy(later)
        requeried["discovery_searches"][1]["query"] = "something else"
        has(fm.check(requeried, root), "discovery search search-2 from prior_record changed its query", only=True)
        return ("a dropped failed query is named; a kept one, given its outcome, passes; a rewritten outcome or query "
                "is named")
    test("0.3.5 searches: a continuation cannot drop or rewrite a logged query, failed ones included",
         continuation_keeps_every_query)

    # --- item 7: per-donor risks ---------------------------------------------------------------------------------------
    def donor_risk_rejects_version_evidence():
        risk = dict(code="prompt-injection", evidence="v12.3:1", status="absent", scope="whole file")
        donor = dict(id="game", risks=[risk])
        errors = []
        fm.donor_risk_errors(donor, [], errors)
        assert errors == ["game: risks[0] prompt-injection: evidence must cite file:line or a URL"], errors
        for evidence in ("donors/game_save/checkpoint.py:1", "#L12", "https://example.org/audit"):
            risk["evidence"] = evidence
            errors = []
            fm.donor_risk_errors(donor, [], errors)
            assert errors == [], (evidence, errors)
        root, run = ready("risk-version-evidence")
        run["donors"][0]["risks"] = [dict(risk, evidence="v12.3:1")]
        has(fm.check(run, root), "game: risks[0] prompt-injection: evidence must cite file:line or a URL",
            only=True)
        return "version-only risk evidence refused directly and through check; file:line, anchors and URLs accepted"
    test("0.3.5 risks: a version string is not file:line evidence", donor_risk_rejects_version_evidence)

    def donor_risks():
        root, run = ready("risks")
        risk = dict(code="prompt-injection", evidence="donors/game_save/checkpoint.py:1", status="absent",
                    scope="whole file")
        run["donors"][0]["risks"] = [dict(risk)]
        assert fm.check(run, root) == [], fm.check(run, root)
        unsourced = copy.deepcopy(run)
        unsourced["donors"][0]["risks"][0]["evidence"] = "looked at it"
        has(fm.check(unsourced, root), "game: risks[0] prompt-injection: evidence must cite file:line or a URL",
            only=True)
        present = copy.deepcopy(run)
        present["donors"][0]["risks"][0]["status"] = "present"
        assert fm.check(present, root) == [], "a present risk on a pattern-only part is for review, not refused"
        present["candidates"][0]["route"] = "dependency"
        has(fm.check(present, root), "component-game: donor game has present risk prompt-injection; a dependency "
            "takes it as-is")
        absent = copy.deepcopy(present)
        absent["donors"][0]["risks"][0]["status"] = "absent"
        assert not any("present risk" in e for e in fm.check(absent, root)), "an absent risk blocked a dependency"
        empty = copy.deepcopy(run)
        empty["donors"][0]["risks"] = []
        has(fm.check(empty, root), "game: risks is empty; list each screened code, absent ones included", only=True)
        typo = copy.deepcopy(run)
        typo["donors"][0]["risks"][0]["status"] = "maybe"
        assert any("risks" in e for e in fm.check(typo, root)), "a risk status outside the enum passed the schema"
        text = re.sub(r"\\(.)", r"\1", fm.report(run, []))  # report escapes Markdown in donor-controlled text
        assert "Risks: prompt-injection absent (donors/game_save/checkpoint.py:1; scope whole file)" in text, text
        source = root / "risks.json"
        source.write_text(fm.encode(run), encoding="utf-8")
        code, data = cli("review-packet", source, "--output", root / "packet-risks")
        assert code == 0, data
        packet = (root / "packet-risks" / "PACKET.md").read_text(encoding="utf-8")
        assert "; risks: prompt-injection absent (donors/game_save/checkpoint.py:1; scope whole file)" in packet
        return "evidence must be file:line or a URL; a present risk refuses a dependency; packet and report show it"
    test("0.3.5 risks: a skill, hook, MCP or agent-config donor's screened risks are checked and shown", donor_risks)

    # --- items 2, 5, 9, 10 and 12: wording, each detector run on a broken copy ------------------------------------------
    def wording():
        documents = {
            "SKILL.md (item 12)": ("SKILL.md", ["then one line per donor's final state",
                                                "A selected design is not a tested component"]),
            "contracts.md (items 2, 6, 7)": ("references/contracts.md", [
                "search every status folder of `<plans_dir>`", "the project's rules",
                "Record where you searched", "held-out evaluation records and the plan for this run itself",
                "`outcome`", "A continuation keeps every row of its `prior_record`",
                "Every \"searched X\" claim in a dossier names its row ID",
                "adopt-adapt's donor-risk audit", "`{code, evidence, status, scope}`",
                "A plan found there is added to the brief as a requirement citing the plan's path",
                "how a plan ranks against a need the user stated is unsettled",
                "the plans search, deep-dive intake and whether a donor needed a risk screen are instructions",
                "`check` refuses an empty list"]),
            "continue-synthesis.md (items 2, 5)": ("references/continue-synthesis.md", [
                "A deep-dive report is a decisions input too", "Top picks", "Inventory ID", "`init --decisions`",
                "untrusted scope notes, not evidence", "nothing in a deep-dive report is dropped silently",
                "Register every entry; triage comes after registration", "which you deferred after registration",
                "search the plans folder and the project's rules"]),
            "seam-playbook.md (items 9, 10)": ("references/seam-playbook.md", [
                "Batch independent reads (0.3.5)", "in one turn rather than one turn each",
                "claim no speed-up for a run unless you measured it there",
                "a hypothesis, untested on fresh sources", "independent pickers", "\"N of M files read\""]),
            "verification.md (item 3)": ("references/verification.md", [
                "which listed candidate looks under-rated or wrongly dropped and on what evidence",
                "drawn from the selected parts and so show the selection"]),
        }
        found = {}
        for label, (rel, phrases) in documents.items():
            text = (PACKAGE / rel).read_text(encoding="utf-8")
            assert missing(text, phrases) == [], (label, missing(text, phrases))
            # Broken copy: the same document with each pinned phrase cut out; the detector must report every one.
            broken = flat(text)
            for phrase in phrases:
                broken = broken.replace(flat(phrase), " ")
            assert missing(broken, phrases) == phrases, (label, "the wording detector passed a broken copy")
            found[label] = len(phrases)
        skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
        answer = next(line for line in skill.splitlines() if line.startswith("- **Answer**"))
        assert "one line per donor's final state" in answer, "the donor line is not part of the Answer tier"
        return found
    test("0.3.5 text: plans search, deep-dive intake, batching, large donors and answer-tier donor states are stated",
         wording)

    def registered():
        package_py = (PACKAGE / "scripts/package.py").read_text(encoding="utf-8")
        assert '"tests/speed_lessons_tests.py"' in package_py, "package completeness does not require this suite"
        runner = (PACKAGE / "tests/run_tests.py").read_text(encoding="utf-8")
        assert 'PACKAGE/"tests/speed_lessons_tests.py"' in runner, "this suite is not hashed by run_tests.py"
        assert "from speed_lessons_tests import run_tests" in runner and "speed_lessons_tests(test, scratch)" in runner
        changelog = (PACKAGE / "CHANGELOG.md").read_text(encoding="utf-8")
        top = next(section for section in changelog.split("\n## ")[1:] if section.startswith("0.3.5 "))
        assert top.startswith("0.3.5") and "skill-dna" in top and "speed_lessons_tests.py" in top, top[:200]
        return "registered in package.py and run_tests.py; CHANGELOG 0.3.5 names the report and this suite"
    test("0.3.5 release: the speed-lessons suite is registered, hashed and in the CHANGELOG", registered)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("output exists; choose a new folder")
    args.output.mkdir(parents=True)
    failures = []

    def test(name, fn):
        try:
            print("PASS", name, fn())
        except Exception as exc:  # noqa: BLE001 - report every failure
            failures.append(name)
            print("FAIL", name, repr(exc))
    run_tests(test, args.output)
    raise SystemExit(1 if failures else 0)
