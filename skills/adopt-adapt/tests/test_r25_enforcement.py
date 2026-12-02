"""r25: rules the documents state must hold however a record spells or omits a field.

Each case below was accepted by the r24.4 checker (reproduced 2026-11-21) although records.md,
re-verification.md, hook-intake.md or gates.md says it is refused.
"""
import copy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_aa import aa, fixture
import gate_fixtures


def re_row(**provenance):
    prov = {"tool": "rea-agents decompile via Ghidra", "version": "6.10.1", "sha256": "a" * 64,
            "options": "decompile entry --provider ghidra", "label": "observed"}
    prov.update(provenance)
    return {"id": "re1", "claim": "entry calls the C runtime start routine", "method": "other",
            "method_reason": "Pseudocode reading of an owned fixture", "status": "unknown", "scope": "unit",
            "verified": False, "assertions": 0, "negative_controls": 0, "output": "Pseudocode",
            "baseline": "Owned source", "contribution": "Reading only", "distribution": "Owned synthetic code",
            "legal_posture": "GREEN owned fixture", "provenance": prov,
            "method_checks": {"scoped_acceptance": {"status": "unknown", "evidence": "none"}}}


def hook(**changes):
    row = {"id": "h1", "content_sha256": "b" * 64, "approved_sha256": "b" * 64, "approved_by": "user",
           "output_schema": "strict", "env": "allowlist", "approval_log": "visible-named", "on_error": "deny",
           "decision_log": "durable", "files": [{"path": "hooks/x.sh", "sha256": "c" * 64}],
           "approved_files": {"hooks/x.sh": "c" * 64}}
    row.update(changes)
    return row


class DecompilerDeclaration(unittest.TestCase):
    def check(self, row, **options):
        aa.check_re_claims({"re_claims": [row]}, **options)

    def test_omitted_flag_is_refused(self):
        with self.assertRaisesRegex(ValueError, "decompiler must be true or false"):
            self.check(re_row())

    def test_non_boolean_flag_is_refused(self):
        for value in ("true", "false", 1, 0, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "decompiler must be true or false"):
                self.check(re_row(decompiler=value))

    def test_declared_decompiler_output_must_be_inferred(self):
        with self.assertRaisesRegex(ValueError, "must be labelled inferred"):
            self.check(re_row(decompiler=True))
        self.check(re_row(decompiler=True, label="inferred"))

    def test_declared_non_decompiler_claim_keeps_its_label(self):
        self.check(re_row(decompiler=False))

    def test_earlier_schema_records_keep_their_contract(self):
        self.check(re_row(), explicit_decompiler=False)

    def test_validate_gives_an_earlier_schema_its_earlier_contract(self):
        seen = []
        with mock.patch.object(aa, "check_re_claims", side_effect=lambda ledger, executions=None, **options: seen.append(options)):
            with tempfile.TemporaryDirectory() as temp:
                run, record = fixture(Path(temp))
                aa.validate(record, run)
        self.assertEqual(seen, [{"explicit_decompiler": False}], "schema 1 fixture must be validated with the earlier contract")


class RecordCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.run, self.record = fixture(Path(self.temp.name))
        self.ledger = self.record["items"][0]["ledger"]

    def tearDown(self):
        self.temp.cleanup()

    def errors(self):
        return " ".join(aa.validate(self.record, self.run))


class SourceKindSpelling(RecordCase):
    def test_fixture_is_valid(self):
        self.assertEqual(self.errors(), "")

    def test_agent_surface_kinds_need_the_risk_audit_however_spelled(self):
        for kind in ("skill", "Skill", " skill ", "MCP", "claude-skill", "plugins", "mcp_server", "Agent Config", "hooks"):
            with self.subTest(kind=kind):
                self.record["sources"][0]["kind"] = kind
                self.assertIn("donor_risks audit", self.errors())

    def test_other_kinds_are_not_swept_in(self):
        for kind in ("docs", "paper", "product-page", "skillet-recipe", "hooke-law-notes"):
            with self.subTest(kind=kind):
                self.record["sources"][0]["kind"] = kind
                self.assertEqual(self.errors(), "")

    def test_repository_needs_a_map_however_spelled(self):
        for kind in ("repo", "Repo", "repository", "git-repo", "github-repo", "Git Repository"):
            with self.subTest(kind=kind):
                record = copy.deepcopy(self.record)
                record["sources"][0]["kind"] = kind
                self.assertEqual(record["items"][0]["ledger"]["map"]["provider"], "not-applicable")
                self.assertIn("architecture map", " ".join(aa.validate(record, self.run)))


class ScopeInflationSpelling(RecordCase):
    def test_campaign_wording_needs_campaign_scope(self):
        for label in ("campaign-pass", "Campaign-Pass", "campaign pass", "campaign_pass", " CAMPAIGN-PASS "):
            with self.subTest(label=label):
                row = re_row(decompiler=False)
                row.update(scope="bounded", reported_as=label)
                self.ledger["re_claims"] = [row]
                self.assertIn("campaign", self.errors())

    def test_reported_as_must_be_text(self):
        for label in ("", "   ", 3, ["campaign-pass"]):
            with self.subTest(label=label):
                row = re_row(decompiler=False)
                row["reported_as"] = label
                self.ledger["re_claims"] = [row]
                self.assertIn("reported_as", self.errors())

    def test_ordinary_label_still_passes(self):
        row = re_row(decompiler=False)
        row["reported_as"] = "unit result, unknown"
        self.ledger["re_claims"] = [row]
        self.assertEqual(self.errors(), "")


class HookRules(RecordCase):
    def bad(self, expected, **changes):
        self.ledger["hooks"] = [hook(**changes)]
        self.assertIn(expected, self.errors())

    def test_plain_hook_is_valid(self):
        self.ledger["hooks"] = [hook()]
        self.assertEqual(self.errors(), "")

    def test_any_stop_event_needs_a_cap(self):
        for event in ("Stop", "stop", "SubagentStop", "subagent_stop", " STOP "):
            with self.subTest(event=event):
                self.bad("iteration cap", event=event)
        self.ledger["hooks"] = [hook(event="SubagentStop", max_iterations=3)]
        self.assertEqual(self.errors(), "")
        self.ledger["hooks"] = [hook(event="PreToolUse")]
        self.assertEqual(self.errors(), "")

    def test_event_must_be_text(self):
        self.bad("hook event", event=7)

    def test_auto_answer_must_be_false_when_present(self):
        for value in (True, 1, "true", "yes", "false", 0):
            with self.subTest(value=value):
                self.bad("auto-answer", auto_answer=value)
        self.ledger["hooks"] = [hook(auto_answer=False)]
        self.assertEqual(self.errors(), "")

    def test_matcher_must_be_a_non_empty_pattern(self):
        self.bad("matcher", matcher="")
        self.bad("matcher", matcher=123)
        self.bad("matcher", matcher="(")
        self.ledger["hooks"] = [hook(matcher="^Bash$")]
        self.assertEqual(self.errors(), "")

    def test_duplicate_hook_ids_are_refused(self):
        self.ledger["hooks"] = [hook(), hook(on_error="ask")]
        self.assertIn("duplicate hook id", self.errors())


class RiskEvidenceCitation(RecordCase):
    def risk(self, evidence):
        self.record["sources"][0]["kind"] = "skill"
        self.ledger["donor_risks"] = [{"code": "AUTO-EXEC", "evidence": evidence, "status": "absent", "scope": "whole"}]
        return self.errors()

    def test_placeholders_are_not_citations(self):
        for evidence in ("n/a:0", "none:1", "see notes: 3 places", "file:0", "x:", "ftp://", "http://"):
            with self.subTest(evidence=evidence):
                self.assertIn("must cite file:line", self.risk(evidence))

    def test_real_citations_pass(self):
        for evidence in ("oracles.mjs:233", "scripts/install.sh:12-40", "SKILL.md:7 runs a setup script",
                         r"hooks\pre.ps1:3", "https://example.test/repo/blob/abc/README.md#L10", "Makefile:4"):
            with self.subTest(evidence=evidence):
                self.assertEqual(self.risk(evidence), "")


class MalformedShapes(unittest.TestCase):
    def test_list_ledger_on_an_unfinished_item_is_a_message_not_a_crash(self):
        with tempfile.TemporaryDirectory() as temp:
            run, record, _ = gate_fixtures.v2_fixture(Path(temp))
            self.assertEqual(aa.validate(record, run), [])
            item = record["items"][0]
            item.update(state="RESEARCHING", transitions=["QUEUED", "RESEARCHING", "READY", "RESEARCHING"],
                        reason="reopened", ledger=[])
            item.pop("decision")
            errors = aa.validate(record, run)
        self.assertTrue(errors and "ledger" in errors[0], errors)


class QuantityWording(unittest.TestCase):
    def setUp(self):
        self.gates = aa.gates_module()

    def test_multipliers_and_size_units_need_a_measurement(self):
        for text in ("Cuts latency 10x and saves 2 GB of memory.", "Three times cheaper than the baseline.",
                     "500 MB less memory.", "1.5 s faster per request.", "Twice the throughput.",
                     "Latency improves 4-fold.", "Saves 40% tokens."):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "needs a measurement"):
                self.gates._quantities(text, [])

    def test_plain_statements_are_left_alone(self):
        for text in ("Reads 3 files and 2 hooks.", "The retry uses a stable request ID.",
                     "Version 10x of the tool was inspected.", "Cheaper to maintain; no figure claimed."):
            with self.subTest(text=text):
                self.assertIsNone(self.gates._quantities(text, []))


class GitHeadTimeout(unittest.TestCase):
    def test_one_slow_answer_is_retried(self):
        answers = [subprocess.TimeoutExpired(["git"], 10), subprocess.CompletedProcess(["git"], 0, stdout="abc123\n", stderr="")]
        def run(*args, **kwargs):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        with mock.patch.object(aa.subprocess, "run", side_effect=run):
            self.assertEqual(aa.git_head("."), "abc123")
        self.assertEqual(answers, [])

    def test_repeated_timeout_is_named_as_an_environment_failure(self):
        with mock.patch.object(aa.subprocess, "run", side_effect=subprocess.TimeoutExpired(["git"], 10)):
            with self.assertRaisesRegex(aa.Invalid, "environment, not a record finding.*git did not answer"):
                aa.git_head(".")

    def test_timeout_is_not_reported_as_a_stale_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            run, record = fixture(Path(temp))
            with mock.patch.object(aa.subprocess, "run", side_effect=subprocess.TimeoutExpired(["git"], 10)):
                errors = " ".join(aa.validate(record, run))
        self.assertIn("environment, not a record finding", errors)
        self.assertNotIn("stale or changed", errors)


if __name__ == "__main__":
    unittest.main()
