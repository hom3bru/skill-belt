"""Offline acquisition, selection and evidence replay checks."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    import fast_evidence as ev
    import read_coverage as coverage
    import fetch_donor as fetch
    import list_donor_repos as inventory
    import check_evidence as audit
finally:
    sys.path.pop(0)


SHA = "a" * 40
SOURCE = "o/r@" + SHA


class InventoryTests(unittest.TestCase):
    def test_pagination_and_truncation_before_cap(self):
        def get(path):
            if "page=2" in path:
                return [{"full_name": "o/last", "pushed_at": "2026"}]
            if path.startswith("orgs/"):
                return [{"full_name": f"o/{i}"} for i in range(100)]
            if "/git/ref/" in path:
                return {"object": {"sha": SHA}}
            return {"truncated": True, "tree": [{"path": p, "type": "blob"}
                                                for p in ["a.py", "b.py", "z/queue.rs"]]}
        out, count = inventory.run("o", 1, 1, get, "quota", limit=1)
        self.assertIn("101 public repositories", out)
        self.assertIn("z/queue.rs", out)
        self.assertIn("PARTIAL", out)
        self.assertEqual(count, 101)

    def test_duplicate_page_and_non_404_do_not_masquerade_as_success(self):
        with self.assertRaises(ValueError):
            inventory.list_repos("o", lambda p: [{"full_name": f"o/{i}"} for i in range(100)])
        get = mock.Mock(side_effect=RuntimeError("rate limited"))
        with self.assertRaises(RuntimeError):
            inventory.list_repos("o", get)
        self.assertEqual(get.call_count, 1)

    def test_concurrent_expansion_keeps_order_and_reuses_only_pinned_trees(self):
        barrier = threading.Barrier(2, timeout=5)
        def get(path):
            if path.startswith("orgs/"):
                return [{"full_name": "o/b"}, {"full_name": "o/a"}]
            if "/git/ref/" in path:
                barrier.wait()
                return {"object": {"sha": SHA}}
            return {"tree": [], "sha": SHA}
        counted = mock.Mock(side_effect=get)
        with tempfile.TemporaryDirectory() as root:
            one = inventory.run("o", 2, 10, counted, cache=root, workers=2)
            two = inventory.run("o", 2, 10, counted, cache=root, workers=2)
        self.assertEqual(one, two)
        self.assertEqual(one[1], 0)
        self.assertLess(one[0].index("o/b@"), one[0].index("o/a@"))
        self.assertEqual(counted.call_count, 8)

    def test_cross_domain_and_unrelated_exploration(self):
        for need, target in [("quota", "src/lease.go"), ("color", "src/gamut.ts"),
                             ("latency", "src/timing.rb"), ("retrieval", "src/index.rs")]:
            paths = ["src/other.py", "src/unrelated.py", "novel/elsewhere.py", target]
            chosen = ev.select(paths, need, 2)
            self.assertEqual(chosen, [target, "novel/elsewhere.py"])
            self.assertEqual(chosen, ev.select(reversed(paths), need, 2))

    def test_production_code_precedes_similarly_named_test(self):
        paths = ["system-tests/test/test_timeout_spec.ts", "src/driver/test_timeout.ts",
                 "src/driver/test_timeout.test.ts", "test/unit/test_timeout.spec.ts"]
        self.assertEqual(ev.select(paths, "test timeout", 1), ["src/driver/test_timeout.ts"])

    def test_import_scope(self):
        text = 'import {a} from "./a"; require("../outside"); import "./missing"'
        self.assertEqual(ev.dependencies("lib/file.ts", text, ["lib/a.ts", "lib/b.ts"]), ["lib/a.ts"])


class CoverageTests(unittest.TestCase):
    def test_sweep_diversifies_and_does_not_repeat(self):
        paths = ["src/retry.ts", "lib/retry.ts", "src/cleanup.py", "policy.go", "main.js"]
        picks = ev.sweep(paths, ["src/retry.ts"], 2)
        self.assertEqual(picks, ["src/cleanup.py", "lib/retry.ts"])
        self.assertEqual(ev.sweep(reversed(paths), ["src/retry.ts"], 2), picks)
        self.assertEqual(set(ev.sweep(paths, picks, 4)), set(paths) - set(picks))

    def test_sweep_includes_configuration_and_entrypoints(self):
        names = ["agent/index.ts", ".ci/check.yml", "plugin.json", "vendor/plugin.json"]
        tree = {"tree": [{"path": name, "type": "blob"} for name in names]}
        self.assertEqual(ev.source_paths(tree), names[:3])
        self.assertIn("agent/index.ts", ev.sweep(names, [], 2))

    def test_recipient_quotes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rule.md"
            path.write_bytes(b"one\r\ntwo\r\nthree")
            inputs = ev.snapshot([path])
            row = dict(path=str(path), lines=[2, 3], quote="two\nthree", claim="rule")
            self.assertEqual(audit.check_quotes(inputs, [row]), 1)
            for change in [dict(path="unknown"), dict(lines=[True, 3]), dict(lines=[2, 4]),
                           dict(lines=[1, 2]), dict(quote="two"), dict(claim=" ")]:
                with self.assertRaises(ValueError):
                    audit.check_quotes(inputs, [dict(row, **change)])
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                audit.check_quotes(inputs, [row])


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.files = {"a.ts": b'import "./b";\nconst value = 1;\n', "b.ts": b"const value = 1;\n",
                      "large.ts": b"line\n" * 300}
        self.tree = {"sha": SHA, "tree": [{"path": path, "sha": ev.blob_id(data), "type": "blob"}
                                        for path, data in self.files.items()]}
        ev.capture(self.root, "tree:" + SOURCE, lambda: json.dumps(self.tree).encode())
        for p, data in self.files.items():
            ev.capture(self.root, f"blob:{SOURCE}:{p}", lambda: data)

    def run_fetch(self, *args, expected_code=0):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), mock.patch.object(fetch.urllib.request, "urlopen",
                                                                   side_effect=AssertionError("network")):
            rc = fetch.main(["--repo", "o/r", "--sha", SHA, "--cache", str(self.root), *args])
        self.assertEqual(rc, expected_code, stream.getvalue())
        return stream.getvalue()

    def check(self, output, expected, review=None):
        return audit.check(self.root, "o/r", SHA, output, expected, review)

    def test_read_receipts_bind_content_position_path_and_call(self):
        batches, gaps = coverage.packets(self.root, {SOURCE: ["a.ts"]})
        folder = self.root / "packets"
        coverage.publish(folder, batches)
        name = next(iter(batches))
        path = folder / name
        log = self.root / "events"
        rows = path.read_text(encoding="utf8").splitlines()
        def read(content, tool="Read", actual=path, call="one"):
            start = dict(type="tool_use", name=tool, id="one", input=dict(file_path=str(path)))
            end = dict(type="tool_result", tool_use_id=call, content=content)
            info = dict(type="text", file=dict(filePath=str(actual)))
            events = [dict(type="assistant", message=dict(content=[start])),
                      dict(type="user", message=dict(content=[end]), tool_use_result=info)]
            log.write_bytes("\n".join(map(json.dumps, events)).encode())
            seen = coverage.observed(folder, batches, [log])
            return coverage.reconcile(batches, gaps, seen)
        body = "2\t" + rows[1] + "\n3\t" + rows[2]
        self.assertTrue(read(body)["complete"])
        self.assertTrue(read(body.replace("\n", "\r\n").replace("\t", "→"),
                             actual=Path("packets")/".."/"packets"/name)["complete"])
        log.write_bytes(b'\n{"message":null}\nnull\n')
        self.assertEqual(coverage.observed(folder, batches, [log]), {})
        with self.assertRaises(ValueError):
            coverage.publish(folder, batches)
        self.assertEqual(read(body.replace("value", "other"))["pending"][name], [[3, 3]])
        for change in [dict(tool="Grep"), dict(actual=log), dict(call="fake")]:
            self.assertFalse(read(body, **change)["complete"])
        self.assertFalse(read(body.replace("2\t", "1\t"))["complete"])
        path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            read(body)

    def test_packet_splitting_and_unavailable_sources(self):
        batches, gaps = coverage.packets(self.root, {SOURCE: ["large.ts", "unknown"]}, line_limit=101)
        self.assertEqual(len(batches), 3)
        self.assertTrue(all(len(rows) == 101 for rows in batches.values()))
        self.assertEqual([n for rows in batches.values() for _, n, _ in rows if n], list(range(1, 301)))
        seen = {SOURCE + ":large.ts": set(range(1, 301))}
        self.assertFalse(coverage.reconcile(batches, gaps, seen)["complete"])
        self.assertTrue(coverage.reconcile(batches, {}, seen)["complete"])
        self.assertFalse(coverage.reconcile({}, {}, {})["complete"])
        with self.assertRaises(ValueError):
            coverage.packets(self.root, {})

    def test_exact_and_merged_ranges(self):
        out = self.run_fetch("large.ts:2-4", "large.ts:4-6")
        self.assertEqual(out.count("AA-EVIDENCE "), 1)
        self.assertEqual(self.check(out, {"large.ts": [[2, 6]]})["displayed"]["large.ts"]["lines"], [[2, 6]])
        with self.assertRaises(ValueError):
            self.check(out, {"large.ts": [[1, 6]]})

    def test_sweep_cli_reads_remaining_inventory(self):
        args = ("--needs", "b module", "--limit", "1", "--sweep", "3")
        self.assertIn("PARTIAL no lines selected", self.run_fetch(*args, expected_code=2))
        out = self.run_fetch(*args, "large.ts:1-3")
        self.assertEqual(out.count("AA-EVIDENCE "), 3)
        self.check(out, {"a.ts": [[1, 2]], "b.ts": [[1, 1]], "large.ts": [[1, 3]]})

    def test_automatic_read_includes_import_once(self):
        out = self.run_fetch("--needs", "a module", "--limit", "1", "a.ts")
        self.assertEqual(out.count("AA-EVIDENCE "), 2)
        self.check(out, {"a.ts": [[1, 2]], "b.ts": [[1, 1]]})

    def test_wrong_file_pin_truncation_and_incomplete_stage(self):
        out = self.run_fetch("a.ts")
        with self.assertRaises(ValueError):
            self.check(out, {"b.ts": []})
        for broken in (out.replace(SHA, "b"*40), out[10:], out.replace("value", "other"),
                       out.split("AA-EVIDENCE")[0], "FETCH-FAIL b.ts\n" + out):
            with self.assertRaises(ValueError):
                self.check(broken, {"a.ts": []})

    def test_cache_corruption_and_wrong_blob(self):
        out = self.run_fetch("b.ts")
        key = "blob:" + SOURCE + ":b.ts"
        path = self.root / ev.digest(key.encode())
        path.write_bytes(path.read_bytes() + b"x")
        with self.assertRaises(ValueError):
            self.check(out, {"b.ts": []})
        path.unlink()
        ev.capture(self.root, key, lambda: b"wrong")
        with self.assertRaises(ValueError):
            self.check(out, {"b.ts": []})

    def test_source_only_and_exact_hit_disposition(self):
        out = self.run_fetch("a.ts")
        hit = dict(source=SOURCE, path="a.ts", sha256=ev.digest(self.files["a.ts"]), lines=[1, 1],
                   need="N", mechanism="M", level="PRESENT")
        review = {"hits": [hit, dict(hit, mechanism="second")], "pairs": []}
        def remaining():
            return self.check(out, {"a.ts": []}, review)["unpaired"]
        keys = list(remaining())
        review["pairs"] = [{"hit_ids": [keys[0]]}]
        self.assertEqual(list(remaining()), keys[1:])
        for fields in (dict(level="TESTED"), dict(level="OBSERVED"), dict(level="WIRED"),
                       dict(lines=[0, 1]), dict(sha256="stale")):
            review["hits"][0] = dict(hit, **fields)
            with self.assertRaises(ValueError):
                remaining()
        review["hits"][0] = hit
        review["pairs"] = [{"hit_ids": ["unknown"]}]
        with self.assertRaises(ValueError):
            remaining()

    def test_snapshot_detects_dirty_content_and_missing_files(self):
        f = self.root / "rules"
        f.write_bytes(b"original")
        baseline = ev.snapshot([f])
        f.write_bytes(b"modified")
        self.assertNotEqual(ev.snapshot(baseline), baseline)
        f.unlink()
        with self.assertRaises(ValueError):
            ev.snapshot(baseline)

    def test_local_root_boundary(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            fetch.load({"root": self.root}, "../outside.ts")
        with self.assertRaises(ValueError):
            ev.pinned("o/r", "main")
