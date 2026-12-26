"""Acceptance tests for tightened adopt-adapt validator, bound receipts, and Stop hook."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

from gate_fixtures import aa, discard, v2_fixture

_hook_spec = importlib.util.spec_from_file_location("aa_stop_hook", SCRIPTS / "aa_stop_hook.py")
stop_hook = importlib.util.module_from_spec(_hook_spec)
_hook_spec.loader.exec_module(stop_hook)


def _public_repo_fixture(root: Path):
    run, record, intake = v2_fixture(root)
    record["sources"][0].update(
        kind="repo",
        visibility="public",
        locator="https://github.com/example/donor-repo",
        resolved_locator="https://github.com/example/donor-repo",
    )
    inputs = aa.load(run / "inputs.json")
    inputs["sources"][0]["locator"] = "https://github.com/example/donor-repo"
    aa.save(run / "inputs.json", inputs)
    intake["inputs_sha256"] = aa.digest(aa.canonical(inputs))

    e_id = record["evidence"][0]["id"]
    record["items"][0]["ledger"]["map"]["provider"] = "self-synthesized"
    record["items"][0]["ledger"]["map"]["evidence"] = [e_id]
    cov = intake["artifacts"][0]["coverage"]
    cov.clear()
    for role in ("map", "entrypoint", "callers", "configuration", "tests"):
        cov[role] = {
            "state": "read",
            "surface": "selected-source",
            "evidence": [e_id],
            "note": f"Inspected {role} in pinned donor fixture.",
        }
    return run, record, intake, e_id


def _attach_wiki_read(run: Path, record: dict, intake: dict, provider: str):
    host = "deepwiki.com" if provider == "deepwiki" else "codewiki.google"
    f = run.parent / f"{provider}.txt"
    f.write_text(f"{provider} overview for example/donor-repo architecture and modules.\n", encoding="utf-8")
    ev = aa.capture(run, f, "s1", record["sources"][0]["revision"])
    ev["origin"] = f"https://{host}/example/donor-repo"
    ev["read_scope"] = f"Full {provider} overview page read"
    record["evidence"].append(ev)
    intake["artifacts"][0]["coverage"][provider] = {
        "state": "read",
        "surface": "full-text",
        "evidence": [ev["id"]],
        "note": f"Read {provider} overview and verified against source.",
    }
    return ev["id"]


def _attach_wiki_miss(run: Path, record: dict, intake: dict, provider: str):
    host = "deepwiki.com" if provider == "deepwiki" else "codewiki.google"
    f = run.parent / f"{provider}_miss.txt"
    f.write_text(f"404 Not Found on {host}/example/donor-repo\n", encoding="utf-8")
    ev = aa.capture(run, f, "s1", record["sources"][0]["revision"])
    ev["origin"] = f"https://{host}/example/donor-repo"
    ev["read_scope"] = f"Checked {provider} page; returned 404"
    record["evidence"].append(ev)
    intake["artifacts"][0]["attempts"].append({
        "method": provider,
        "url": f"https://{host}/example/donor-repo",
        "outcome": "not-found",
        "note": f"No existing {provider} page for example/donor-repo.",
        "evidence": [ev["id"]],
    })
    return ev["id"]


class PublicRepoWikiAndSalvageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_public_repo_requires_both_wikis_for_complete(self):
        run, record, intake, _ = _public_repo_fixture(self.root)
        _attach_wiki_read(run, record, intake, "deepwiki")
        _attach_wiki_read(run, record, intake, "codewiki")
        aa.save(run / "run.json", record)
        aa.save(run / "intake.json", intake)

        out = aa.finalize(run / "run.json", run / "report-both.md", complete=True)
        self.assertTrue(out["contract"]["complete"])
        self.assertTrue(out["receipt"]["complete"])
        self.assertEqual(out["receipt"]["mode"], "complete")

        # Disconnect deepwiki independently -> must fail complete
        intake_no_dw = copy.deepcopy(intake)
        del intake_no_dw["artifacts"][0]["coverage"]["deepwiki"]
        aa.save(run / "intake.json", intake_no_dw)
        with self.assertRaisesRegex(ValueError, "deepwiki check unresolved"):
            aa.finalize(run / "run.json", run / "report-no-dw.md", complete=True)

        # Disconnect codewiki independently -> must fail complete
        intake_no_cw = copy.deepcopy(intake)
        del intake_no_cw["artifacts"][0]["coverage"]["codewiki"]
        aa.save(run / "intake.json", intake_no_cw)
        with self.assertRaisesRegex(ValueError, "codewiki check unresolved"):
            aa.finalize(run / "run.json", run / "report-no-cw.md", complete=True)

    def test_public_repo_accepts_evidenced_wiki_miss(self):
        run, record, intake, _ = _public_repo_fixture(self.root)
        _attach_wiki_read(run, record, intake, "deepwiki")
        _attach_wiki_miss(run, record, intake, "codewiki")
        aa.save(run / "run.json", record)
        aa.save(run / "intake.json", intake)

        out = aa.finalize(run / "run.json", run / "report-miss.md", complete=True)
        self.assertTrue(out["contract"]["complete"])

    def test_public_host_repo_cannot_silently_relabel_private_or_unknown(self):
        run, record, intake, _ = _public_repo_fixture(self.root)
        # Relabeling to private without visibility_note fails immediately
        record["sources"][0]["visibility"] = "private"
        aa.save(run / "run.json", record)
        aa.save(run / "intake.json", intake)
        with self.assertRaisesRegex(ValueError, "visibility_note"):
            aa.finalize(run / "run.json", run / "report-priv-bad.md", complete=True)

        # Justified private repo passes without wiki checks
        record["sources"][0]["visibility_note"] = "Private organization repository; 404 unauthenticated."
        aa.save(run / "run.json", record)
        out = aa.finalize(run / "run.json", run / "report-priv-ok.md", complete=True)
        self.assertTrue(out["contract"]["complete"])

        # Unknown visibility on github.com URL fails complete
        record["sources"][0]["visibility"] = "unknown"
        record["sources"][0].pop("visibility_note", None)
        aa.save(run / "run.json", record)
        with self.assertRaisesRegex(ValueError, "visibility unresolved"):
            aa.finalize(run / "run.json", run / "report-unk.md", complete=True)

    def test_generic_salvage_notes_rejected_on_discard(self):
        run, record, intake, _ = _public_repo_fixture(self.root)
        _attach_wiki_read(run, record, intake, "deepwiki")
        _attach_wiki_read(run, record, intake, "codewiki")
        discard(record, reason="no-benefit")
        record["items"][0]["decision"]["basis"]["evidence"] = [record["evidence"][0]["id"], record["evidence"][1]["id"]]
        for bad_note in ("nothing", "x", "none", "N/A", "nothing found", "skip"):
            rec = copy.deepcopy(record)
            rec["items"][0]["ledger"]["salvage"]["algorithms"]["note"] = bad_note
            errors = aa.validate(rec, run)
            self.assertTrue(errors, f"expected generic salvage note {bad_note!r} to fail")
            self.assertIn("generic placeholder", " ".join(errors))


class StopHookEnforcementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state_dir = self.root / "hook-state"
        self.receipt_log = self.root / "receipts.jsonl"
        self._old_env = {
            "AA_HOOK_STATE_DIR": os.environ.get("AA_HOOK_STATE_DIR"),
            "AA_RECEIPT_LOG": os.environ.get("AA_RECEIPT_LOG"),
        }
        os.environ["AA_HOOK_STATE_DIR"] = str(self.state_dir)
        os.environ["AA_RECEIPT_LOG"] = str(self.receipt_log)

    def tearDown(self):
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.temp.cleanup()

    def test_blocks_on_all_three_hosts_until_valid_receipt_and_survives_injected_message(self):
        prompt = "Is there anything useful adopt-adapt wise in https://github.com/example/donor-repo ?"
        for host, expected_decision in (("claude", "block"), ("codex", "block"), ("gemini", "continue")):
            with self.subTest(host=host):
                sid = f"sess-{host}"
                p_payload = (
                    {"conversationId": sid, "lastUserInput": prompt, "invocationNum": 0}
                    if host == "gemini"
                    else {"session_id": sid, "prompt": prompt}
                )
                self.assertEqual(stop_hook.handle(host, "prompt", p_payload), {})

                # Intervening injected thread message must NOT disarm the turn
                inj_payload = (
                    {"conversationId": sid, "lastUserInput": "One bounded research question, no fanout. Reply once.", "invocationNum": 0}
                    if host == "gemini"
                    else {"session_id": sid, "prompt": "One bounded research question, no fanout. Reply once."}
                )
                self.assertEqual(stop_hook.handle(host, "prompt", inj_payload), {})

                # Stop with no receipt -> MUST block/continue
                s_payload = (
                    {"conversationId": sid, "terminationReason": "NO_TOOL_CALL"}
                    if host == "gemini"
                    else {"session_id": sid}
                )
                res = stop_hook.handle(host, "stop", s_payload)
                self.assertEqual(res.get("decision"), expected_decision)
                self.assertIn("adopt-adapt gate", res.get("reason", ""))

                # Now produce a real bound finalize receipt for this session
                sub = self.root / f"work-{host}"
                sub.mkdir()
                run, record, intake, _ = _public_repo_fixture(sub)
                _attach_wiki_read(run, record, intake, "deepwiki")
                _attach_wiki_read(run, record, intake, "codewiki")
                aa.save(run / "run.json", record)
                aa.save(run / "intake.json", intake)
                aa.finalize(
                    run / "run.json",
                    run / "report.md",
                    complete=True,
                    session_id=sid,
                    receipt_log=str(self.receipt_log),
                )

                # Stop now succeeds
                self.assertEqual(stop_hook.handle(host, "stop", s_payload), {})

    def test_rejects_underscoped_and_tampered_receipts_and_caps_retries(self):
        sid = "sess-underscope"
        prompt = (
            "Evaluate these with adopt-adapt: "
            "https://github.com/example/donor-repo and https://github.com/example/second-repo"
        )
        stop_hook.handle("claude", "prompt", {"session_id": sid, "prompt": prompt})

        # Receipt covers only first URL -> underscoped -> blocked
        sub = self.root / "work-under"
        sub.mkdir()
        run, record, intake, _ = _public_repo_fixture(sub)
        _attach_wiki_read(run, record, intake, "deepwiki")
        _attach_wiki_read(run, record, intake, "codewiki")
        aa.save(run / "run.json", record)
        aa.save(run / "intake.json", intake)
        aa.finalize(
            run / "run.json",
            run / "report.md",
            complete=True,
            session_id=sid,
            receipt_log=str(self.receipt_log),
        )

        r1 = stop_hook.handle("claude", "stop", {"session_id": sid})
        self.assertEqual(r1.get("decision"), "block")
        self.assertIn("underscoped", r1.get("reason", ""))

        # Retry 2 also blocks, retry 3 hits hard cap and releases
        r2 = stop_hook.handle("claude", "stop", {"session_id": sid})
        self.assertEqual(r2.get("decision"), "block")
        r3 = stop_hook.handle("claude", "stop", {"session_id": sid})
        self.assertEqual(r3, {})

    def test_handoff_wrapper_and_meta_questions_never_arm(self):
        handoff_prompt = (
            "Context handoff (full_thread_summary):\n"
            "[Historical user] Evaluate https://a.example https://b.example https://c.example with adopt-adapt\n"
            "User message:\n"
            "Audit that answer"
        )
        stop_hook.handle("claude", "prompt", {"session_id": "meta-1", "prompt": handoff_prompt})
        self.assertEqual(stop_hook.handle("claude", "stop", {"session_id": "meta-1"}), {})

        stop_hook.handle("claude", "prompt", {"session_id": "meta-2", "prompt": "How can we make sure adopt-adapt is actually followed in full every time?"})
        self.assertEqual(stop_hook.handle("claude", "stop", {"session_id": "meta-2"}), {})

    def test_gemini_cancellation_is_never_blocked(self):
        sid = "gemini-cancel"
        stop_hook.handle("gemini", "prompt", {
            "conversationId": sid,
            "lastUserInput": "Evaluate https://github.com/example/donor-repo with adopt-adapt",
            "invocationNum": 0,
        })
        self.assertEqual(
            stop_hook.handle("gemini", "stop", {"conversationId": sid, "terminationReason": "USER_CANCELED"}),
            {},
        )


if __name__ == "__main__":
    unittest.main()
