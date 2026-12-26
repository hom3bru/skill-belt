"""Release controls for checked publication, independent evidence and actual hook output."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_enforcement_gate import (
    _attach_wiki_miss, _attach_wiki_read, _public_repo_fixture, aa, stop_hook as hook,
)

URL = "https://github.com/example/donor-repo"


class CompletionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.log = self.root / "log.jsonl"
        env = patch.dict(os.environ, AA_HOOK_STATE_DIR=str(self.root / "state"), AA_RECEIPT_LOG=str(self.log))
        env.start()
        self.addCleanup(env.stop)
        self.run, self.record, self.intake, self.eid = _public_repo_fixture(self.root)
        self.record.update(schema_version=3, report_format="decision-frontier-v1")
        inputs = aa.load(self.run / "inputs.json")
        inputs["schema_version"] = 3
        aa.save(self.run / "inputs.json", inputs)
        self.intake["inputs_sha256"] = aa.digest(aa.canonical(inputs))
        self.node = self.intake["artifacts"][0]
        self.cover = self.node["coverage"]
        self.report = self.run / "report.md"
        self.sid = "test-session"
        self.prompt = {"session_id": self.sid, "prompt": "Evaluate with adopt-adapt " + URL, "turn_id": "one"}
        hook.handle("codex", "prompt", self.prompt)

    def wikis(self):
        for provider in ("deepwiki", "codewiki"):
            _attach_wiki_read(self.run, self.record, self.intake, provider)

    def save(self):
        aa.save(self.run / "run.json", self.record)
        aa.save(self.run / "intake.json", self.intake)

    def finish(self, complete=True):
        self.save()
        return aa.finalize(self.run / "run.json", self.report, complete=complete,
                           session_id=self.sid, receipt_log=self.log)["receipt"]

    def stop(self):
        return hook.handle("codex", "stop", {"session_id": self.sid})

    def test_recipient_url_is_not_a_second_donor(self):
        prompt = f"Evaluate {URL} with adopt-adapt for https://github.com/example/recipient"
        hook.handle("codex", "prompt", dict(self.prompt, prompt=prompt, turn_id="two"))
        self.wikis()
        self.finish()
        self.assertEqual(self.stop(), {})
        self.assertEqual(hook._load_state(self.sid)["status"], "COMPLETE")

    def test_explicit_context_and_recipient_labels_preserve_all_donors(self):
        target = "https://github.com/example/recipient"
        second = "https://example.org/other"
        for prompt in (f"Recipient: {target}\nEvaluate {URL} and {second} with adopt-adapt",
                       f"Evaluate {URL} and look for {second} with adopt-adapt. Context: {target}",
                       f"Evaluate {URL} and {second} for {target}",
                       f"Use adopt-adapt for {URL} and {second}"):
            with self.subTest(prompt=prompt):
                self.assertEqual(hook.should_arm(prompt), (True, [URL, second]))

    def test_recipient_exemption_does_not_cover_an_omitted_donor(self):
        prompt = f"Evaluate {URL} and https://example.org/other for https://github.com/example/recipient"
        hook.handle("codex", "prompt", dict(self.prompt, prompt=prompt, turn_id="two"))
        self.wikis()
        self.finish()
        self.assertEqual(self.stop().get("decision"), "block")
        self.assertEqual(hook._load_state(self.sid)["required_urls"], [URL, "https://example.org/other"])

    def test_public_custom_host_accepts_only_repository_specific_wiki_evidence(self):
        slug = "git.example.org:8443/group/subgroup/donor-repo"
        locator = f"https://{slug}.git"
        self.record["sources"][0].update(locator=locator, resolved_locator=locator)
        inputs = aa.load(self.run / "inputs.json")
        inputs["sources"][0]["locator"] = locator
        aa.save(self.run / "inputs.json", inputs)
        self.intake["inputs_sha256"] = aa.digest(aa.canonical(inputs))
        _attach_wiki_read(self.run, self.record, self.intake, "deepwiki")
        read = self.record["evidence"][-1]
        page = self.root / "codewiki-miss.txt"
        page.write_text(f"404 Not Found on codewiki.google/{slug}", encoding="utf-8")
        miss = aa.capture(self.run, page, "s1", self.record["sources"][0]["revision"])
        miss.update(origin=f"https://codewiki.google/{slug}", read_scope="Checked the 404 response")
        self.record["evidence"].append(miss)
        self.node["attempts"].append(dict(method="codewiki", url=miss["origin"], outcome="not-found",
                                          note="No existing CodeWiki page", evidence=[miss["id"]]))
        for other in (slug.replace("git.", "other."), slug.replace(":8443", ""),
                      slug.replace("/subgroup", ""), slug + "/other"):
            read["origin"] = f"https://deepwiki.com/{other}"
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "deepwiki check unresolved"):
                self.finish()
        read["origin"] = f"https://deepwiki.com/{slug}"
        self.assertTrue(self.finish()["complete"])

    def test_source_cannot_substitute_for_two_provider_reads(self):
        for key in ("deepwiki", "codewiki"):
            self.cover[key] = copy.deepcopy(self.cover["entrypoint"])
        with self.assertRaisesRegex(ValueError, "deepwiki check unresolved.*codewiki check unresolved"):
            self.finish()

    def test_provider_read_must_match_the_repository(self):
        self.wikis()
        self.record["evidence"][-1]["origin"] = "https://codewiki.google/github.com/example/donor-repo-other"
        with self.assertRaisesRegex(ValueError, "codewiki check unresolved"):
            self.finish()

    def test_miss_cannot_cover_two_providers(self):
        _attach_wiki_miss(self.run, self.record, self.intake, "deepwiki")
        self.node["attempts"].append(dict(self.node["attempts"][-1], method="codewiki",
                                          url="https://codewiki.google/github.com/example/donor-repo"))
        with self.assertRaisesRegex(ValueError, "codewiki check unresolved"):
            self.finish()

    def test_provider_content_cannot_double_as_a_failed_fetch(self):
        self.wikis()
        read = self.cover.pop("deepwiki")
        self.node["attempts"].append(dict(method="deepwiki", url="https://deepwiki.com/example/donor-repo",
                                          note="Claimed a missing page", outcome="not-found", evidence=read["evidence"]))
        with self.assertRaisesRegex(ValueError, "deepwiki check unresolved"):
            self.finish()

    def test_salvage_needs_a_specific_location(self):
        self.wikis()
        self.record["evidence"][0]["read_scope"] = "read"
        with self.assertRaisesRegex(ValueError, "specific read_scope"):
            self.finish()

    def test_repository_cannot_become_a_web_page(self):
        self.record["sources"][0]["kind"] = "web"
        self.cover["body"] = self.cover["entrypoint"]
        with self.assertRaisesRegex(ValueError, "repository classification"):
            self.finish()

    def test_private_needs_more_than_placeholder(self):
        self.record["sources"][0].update(visibility="private", visibility_note="x")
        with self.assertRaisesRegex(ValueError, "visibility_note"):
            self.finish()

    def test_duplicate_observation_or_missing_reason_is_not_complete(self):
        self.wikis()
        rows = self.record["items"][0]["ledger"]["salvage"]
        rows["performance"]["note"] = rows["algorithms"]["note"]
        with self.assertRaisesRegex(ValueError, "repeated note"):
            self.finish()
        rows["performance"]["note"] = "検査した送信関数には再試行の仕組みがない"
        rows["performance"].pop("reason")
        with self.assertRaisesRegex(ValueError, "distinct reason"):
            self.finish()
        rows["performance"]["reason"] = "性能評価のための時刻情報が存在しない"
        self.assertTrue(self.finish()["complete"])

    def test_blocked_tool_keeps_salvage_open(self):
        self.wikis()
        item = self.record["items"][0]
        item.pop("ledger")
        item.pop("decision")
        item.update(state="BLOCKED", transitions=["QUEUED", "RESEARCHING", "BLOCKED"],
                    reason="Integration forbidden, source readable")
        self.assertIn("salvage unfinished", str(self.finish(False)["outstanding"]))
        self.assertEqual(self.stop().get("decision"), "block")

    def test_live_bytes_bound_after_publication(self):
        self.wikis()
        self.finish()
        for path in [self.run / name for name in ("inputs.json", "intake.json", "run.json",
                     "finalize-receipt.json", self.record["evidence"][0]["path"])] + [self.report]:
            with self.subTest(path=path.name):
                before = path.read_bytes()
                path.write_bytes(b"{}")
                self.assertFalse(hook._find_valid_receipt(hook._load_state(self.sid))[0])
                path.write_bytes(before)
        self.assertEqual(self.stop(), {})

    def test_log_cannot_upgrade_partial_review(self):
        rec = self.finish(False)
        rec.update(complete=True, mode="complete", complete_requested=True, outstanding=[])
        self.log.write_text(json.dumps(rec), encoding="utf-8")
        aa.save(self.run / "finalize-receipt.json", rec)
        self.assertEqual(self.stop().get("decision"), "block")

    def test_turn_session_and_challenge_are_mandatory(self):
        self.wikis()
        rec = self.finish()
        for name,value in (("turn_id", "earlier"), ("session_id", None), ("request_id", "prior"),
                           ("timestamp_utc", None), ("sources", [URL, URL + "/other"])):
            with self.subTest(field=name):
                altered = dict(rec, **{name: value})
                aa.save(self.run / "finalize-receipt.json", altered)
                ok, _ = hook._receipt_satisfies(altered, hook._load_state(self.sid))
                self.assertFalse(ok)
        aa.save(self.run / "finalize-receipt.json", rec)
        hook.handle("codex", "prompt", dict(self.prompt, turn_id="two"))
        self.assertEqual(self.stop().get("decision"), "block")

    def test_report_and_log_collisions_leave_all_bytes_alone(self):
        self.wikis()
        self.save()
        before = (self.run / "intake.json").read_bytes()
        for report, log in ((self.run / "finalize-receipt.json", self.log),
                            (self.report, self.report), (self.report, self.run / "run.json")):
            with self.assertRaisesRegex(ValueError, "conflicting"):
                aa.finalize(self.run / "run.json", report, True, receipt_log=log)
        self.assertEqual((self.run / "intake.json").read_bytes(), before)
        self.assertFalse(self.report.exists())

    def test_log_publication_error_restores_intake_and_receipt(self):
        self.wikis()
        self.finish()
        before = {p:p.read_bytes() for p in [self.run / "intake.json", self.run / "finalize-receipt.json"]}
        new_report = self.run / "second.md"
        real = Path.open
        def fail(path, *args, **kwargs):
            if path == self.log and args and args[0] == "a":
                raise OSError("log unavailable")
            return real(path, *args, **kwargs)
        with patch.object(Path, "open", fail), self.assertRaisesRegex(OSError, "log unavailable"):
            aa.finalize(self.run / "run.json", new_report, True, receipt_log=self.log)
        self.assertFalse(new_report.exists())
        self.assertEqual(before, {p:p.read_bytes() for p in before})

    def test_bare_batch_and_interleaved_updates(self):
        batch = "\n".join("https://x.com/example/status/" + str(i) for i in range(24))
        self.assertEqual(hook.should_arm(batch), (True, batch.splitlines()))
        self.assertTrue(hook.should_arm("Use adopt-adapt. Reply once. " + URL)[0])
        for text in ("Explain the adopt-adapt workflow.", "Review the adopt-adapt skill.", "Bounded single-pair adopt-adapt review. No writes. "+URL):
            self.assertFalse(hook.should_arm(text)[0])
        hook.handle("codex", "prompt", {"session_id":self.sid,"prompt":"[T3 Code: the agent in another thread sent this message] Progress?"})
        self.assertEqual(self.stop().get("decision"), "block")

    def test_delta_handoff_and_same_line_advisory(self):
        header = "Context handoff (delta_since_target_last_seen):\n[Historical user] Evaluate with adopt-adapt " + URL
        self.assertFalse(hook.should_arm(hook.extract_active_user_message(header))[0])
        text = "[Codex guard | sample] Respect safety stops. Evaluate with adopt-adapt " + URL
        self.assertTrue(hook.should_arm(hook.extract_active_user_message(text))[0])

    def test_gemini_plan_wrapper_preserves_batch_and_ignores_injected_requests(self):
        urls = ["https://example.invalid/donor-" + str(i) for i in range(24)]
        def prompt(sid, content):
            hook.handle("gemini", "prompt", {"conversationId": sid, "invocationNum": 0,
                                               "lastUserInput": "/plan " + content})
            return hook._load_state(sid)
        self.assertEqual(prompt("native-batch", "\n".join(urls)).get("required_urls"), urls)
        self.assertEqual(prompt("native-injected", "[T3 Code: the agent in another thread sent this message] "
                                "Evaluate with adopt-adapt " + URL), {})
        self.assertEqual(prompt("native-history", "Context handoff (delta_since_target_last_seen):\n"
                                "[Historical user] Evaluate with adopt-adapt " + URL), {})

    def test_delayed_stop_cannot_spend_a_retry(self):
        before = hook._load_state(self.sid)
        hook.handle("codex", "stop", {"session_id": self.sid, "turn_id": "prior"})
        self.assertEqual(hook._load_state(self.sid), before)
        self.assertEqual(self.stop().get("decision"), "block")

    def test_hook_error_is_visible_without_an_infinite_retry(self):
        result = subprocess.run([sys.executable, "-I", "-B", hook.__file__, "--host", "codex", "--event", "stop"],
                                input="{bad", text=True, capture_output=True, check=True)
        self.assertIn("PARTIAL", json.loads(result.stdout).get("systemMessage", ""))

    def test_cap_is_visible_on_wire_and_disk(self):
        for host in ("gemini","codex","claude"):
            sid = "cap-" + host
            hook.handle(host, "prompt", dict(self.prompt, session_id=sid))
            for _ in range(2):
                self.assertIn("PARTIAL", hook.handle(host, "stop", {"session_id":sid})["reason"])
            result = subprocess.run([sys.executable, "-I", "-B", hook.__file__, "--host", host, "--event", "stop"],
                                    input=json.dumps({"session_id":sid}),text=True,capture_output=True,check=True)
            self.assertIn("PARTIAL", result.stdout + result.stderr)
            self.assertEqual(hook._load_state(sid)["status"], "PARTIAL")
            self.assertTrue(hook._load_state(sid)["outstanding"])
