"""Tests for list_donor_repos.py with a stand-in API. LIST_DONOR_REPOS names the script under test, so the same tests run on a broken copy."""
import importlib.util
import os
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = Path(os.environ.get("LIST_DONOR_REPOS", HERE.parent / "scripts" / "list_donor_repos.py"))
spec = importlib.util.spec_from_file_location("list_donor_repos_under_test", TARGET)
ldr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ldr)


def repo(name, pushed, **extra):
    return {"full_name": f"acme/{name}", "default_branch": "main", "pushed_at": pushed,
            "license": {"spdx_id": "MIT"}, "description": f"{name} tool", **extra}


def fake_api(repos, trees, org=True):
    """trees maps a repository name to its blob paths; a missing name makes that repository unreadable."""
    calls = []

    def get(path):
        calls.append(path)
        if path.startswith("orgs/"):
            if not org:
                raise RuntimeError("HTTP 404")
            return repos
        if path.startswith("users/"):
            return repos
        name = path.split("/")[2]
        if name not in trees:
            raise RuntimeError("HTTP 409 empty repository")
        if "/git/ref/heads/" in path:
            return {"object": {"sha": f"sha-{name}"}}
        blobs = [{"path": p, "type": "blob"} for p in trees[name]] + [{"path": "src", "type": "tree"}]
        return {"tree": blobs, "truncated": False}

    get.calls = calls
    return get


class ListDonorReposTests(unittest.TestCase):
    def test_every_repository_is_listed_with_pin_and_paths(self):
        get = fake_api([repo("main-app", "2026-12-01T00:00:00Z"), repo("benchmark", "2026-11-01T00:00:00Z")],
                       {"main-app": ["README.md"], "benchmark": ["src/lib/batch-store.ts", "LICENSE"]})
        text, failed = ldr.run("acme", 30, 120, get)
        self.assertEqual(failed, 0)
        self.assertIn("OWNER acme: 2 public repositories", text)
        self.assertIn("=== acme/benchmark@sha-benchmark", text)
        self.assertIn("      src/lib/: batch-store.ts", text)
        self.assertIn("      ./: LICENSE", text)
        self.assertIn("licence MIT", text)
        self.assertLess(text.index("acme/main-app"), text.index("acme/benchmark"))

    def test_forks_and_archived_go_last_and_are_flagged(self):
        get = fake_api([repo("a-fork", "2026-12-05T00:00:00Z", fork=True), repo("own", "2026-01-01T00:00:00Z"),
                        repo("old", "2026-12-06T00:00:00Z", archived=True)],
                       {"a-fork": ["x.py"], "own": ["y.py"], "old": ["z.py"]})
        text = ldr.run("acme", 30, 120, get)[0]
        self.assertLess(text.index("acme/own@"), text.index("acme/old@"))
        self.assertLess(text.index("acme/old@"), text.index("acme/a-fork@"))
        self.assertIn("acme/a-fork@sha-a-fork [fork]", text)
        self.assertIn("acme/old@sha-old [archived]", text)

    def test_user_account_falls_back_from_orgs(self):
        get = fake_api([repo("solo", "2026-12-01T00:00:00Z")], {"solo": ["a.py"]}, org=False)
        text, failed = ldr.run("acme", 30, 120, get)
        self.assertEqual(failed, 0)
        self.assertIn("=== acme/solo@sha-solo", text)
        self.assertTrue(any(c.startswith("users/acme/") for c in get.calls))

    def test_unreadable_repository_is_reported_and_others_kept(self):
        get = fake_api([repo("empty", "2026-12-02T00:00:00Z"), repo("ok", "2026-12-01T00:00:00Z")], {"ok": ["a.py"]})
        text, failed = ldr.run("acme", 30, 120, get)
        self.assertEqual(failed, 1)
        self.assertIn("REPO-FAIL acme/empty", text)
        self.assertIn("=== acme/ok@sha-ok", text)

    def test_caps_name_what_was_left_out(self):
        get = fake_api([repo(f"r{i}", f"2026-12-{9 - i:02d}T00:00:00Z") for i in range(3)],
                       {f"r{i}": [f"src/f{n}.ts" for n in range(5)] for i in range(3)})
        text = ldr.run("acme", 2, 3, get)[0]
        self.assertIn("NOT EXPANDED (1): acme/r2", text)
        self.assertIn("paths: 5 files, 3 shown", text)
        self.assertIn("      src/: f0.ts, f1.ts, f2.ts", text)
        self.assertNotIn("f3.ts", text)

    def test_noise_paths_are_dropped_and_private_repositories_skipped(self):
        get = fake_api([repo("app", "2026-12-01T00:00:00Z"), repo("secret", "2026-12-02T00:00:00Z", private=True)],
                       {"app": ["src/a.ts", "node_modules/x/index.js", "logo.png", "package-lock.json"], "secret": ["k.py"]})
        text = ldr.run("acme", 30, 120, get)[0]
        self.assertIn("OWNER acme: 1 public repositories", text)
        self.assertIn("paths: 1 files, 1 shown", text)
        self.assertNotIn("node_modules", text)
        self.assertNotIn("acme/secret", text)


if __name__ == "__main__":
    unittest.main()
