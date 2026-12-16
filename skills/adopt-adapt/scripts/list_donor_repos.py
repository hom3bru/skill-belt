"""List an owner's public repositories with a pin and a path list each, so a review starts from every associated artifact.

usage: python -B list_donor_repos.py OWNER [--max-repos 30] [--max-paths 160]

Pin and rank before display caps. Exit 2 on incomplete inventory or errors.
Optional --cache is a trusted, run-specific directory for immutable trees.
It uses the authenticated `gh api` client when present, else an anonymous request (60 an hour).
Read-only GET calls; no credential output.
"""
import argparse, json, re, subprocess, sys, urllib.parse, urllib.request

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import importlib.util

_spec = importlib.util.spec_from_file_location("fast_evidence", Path(__file__).with_name("fast_evidence.py"))
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

NOISE = re.compile(
    r"(^|/)(node_modules|dist|build|vendor|__pycache__|\.git)/"
    r"|\.(png|jpe?g|gif|svg|ico|webp|mp4|woff2?|ttf|lock|map)$"
    r"|(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock)$",
    re.I,
)


def api(path):
    """GET a GitHub API path and return the parsed JSON."""
    try:
        done = subprocess.run(["gh", "api", path], capture_output=True, timeout=60)
        if done.returncode == 0:
            return json.loads(done.stdout.decode("utf-8"))
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    request = urllib.request.Request(
        "https://api.github.com/" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "list-donor-repos"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def list_repos(owner, get):
    """Public repositories of an organisation or a user: originals first, then most recently pushed first."""
    owner = urllib.parse.quote(owner, safe="")
    endpoint = f"orgs/{owner}/repos?per_page=100&sort=pushed&type=public"
    try:
        page = get(endpoint)
    except Exception as error:
        if getattr(error, "code", None) != 404 and "404" not in str(error):
            raise
        endpoint = f"users/{owner}/repos?per_page=100&sort=pushed"
        page = get(endpoint)
    repos, seen, number = [], set(), 1
    while True:
        if not isinstance(page, list):
            raise ValueError("invalid repository page")
        for repo in page:
            if repo["full_name"] in seen:
                raise ValueError("duplicate repository across pages, retry inventory")
            seen.add(repo["full_name"])
            repos.append(repo)
        if len(page) < 100:
            break
        number += 1
        page = get(f"{endpoint}&page={number}")
    repos = [r for r in repos if not r.get("private")]
    repos.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    repos.sort(key=lambda r: bool(r.get("fork") or r.get("archived")))
    return repos


def describe(repo, get, max_paths, needs=None, cache=None, limit=8):
    """Return the text block for one repository; raises when its pin or tree cannot be read."""
    full, branch = repo["full_name"], repo.get("default_branch") or "main"
    sha = get(f"repos/{full}/git/ref/heads/{urllib.parse.quote(branch, safe='/')}")["object"]["sha"]
    def read_tree():
        return json.dumps(get(f"repos/{full}/git/trees/{sha}?recursive=1")).encode()
    if cache:
        ev.pinned(full, sha)
    tree = json.loads(ev.capture(cache, f"tree:{full}@{sha}", read_tree))
    if cache and tree.get("sha") != sha:
        raise ValueError("tree does not match requested pin")
    if not isinstance(tree.get("tree"), list):
        raise ValueError("missing tree")

    paths = [t["path"] for t in tree.get("tree", []) if t.get("type") == "blob" and not NOISE.search(t["path"])]
    flags = "".join(f" [{name}]" for name in ("fork", "archived") if repo.get(name))
    licence = (repo.get("license") or {}).get("spdx_id") or "none stated"
    out = [
        f"=== {full}@{sha}{flags}",
        f"    branch {branch} | pushed {(repo.get('pushed_at') or '?')[:10]} | licence {licence}",
        f"    {(repo.get('description') or 'no description').strip()}",
        f"    paths: {len(paths)} files, {min(len(paths), max_paths)} shown"
        + (" (GitHub truncated this tree)" if tree.get("truncated") else ""),
    ]
    if needs:
        chosen = ev.select(ev.source_paths(tree), needs, limit)
        out.append("    FIRST READS " + json.dumps(chosen))
        paths = chosen + [p for p in paths if p not in chosen]
    folders = {}  # one line per folder keeps a long tree short enough to read whole
    for path in paths[:max_paths]:
        folder, _, name = path.rpartition("/")
        folders.setdefault(folder or ".", []).append(name)
    out += [f"      {folder}/: {', '.join(names)}" for folder, names in folders.items()]
    partial = bool(tree.get("truncated") or len(paths) > max_paths)
    if partial:
        out.append("    PARTIAL inventory: expand before claiming completeness")
    return "\n".join(out), partial


def run(owner, max_repos, max_paths, get=api, needs=None, cache=None, limit=8, workers=4):
    if min(max_paths, max_repos, limit, workers) < 1 or workers > 4:
        raise ValueError("positive limits and 1-4 workers required")
    repos = list_repos(owner, get)
    out, failed = [f"OWNER {owner}: {len(repos)} public repositories"], 0

    def describe_one(repo):
        try:
            return describe(repo, get, max_paths, needs, cache, limit)
        except Exception as error:
            return f"=== {repo.get('full_name')}\nREPO-FAIL {repo.get('full_name')}: {error}", True

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for block, incomplete in pool.map(describe_one, repos[:max_repos]):
            out.append(block)
            failed += int(incomplete)
    rest = [r["full_name"] for r in repos[max_repos:]]
    if rest:
        failed += len(rest)
        out.append(f"NOT EXPANDED ({len(rest)}): " + ", ".join(rest))
    return "\n".join(out), failed


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner")
    parser.add_argument("--max-repos", type=int, default=30)
    parser.add_argument("--max-paths", type=int, default=160)
    parser.add_argument("--needs", help="recipient needs, never prior verdicts")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--cache")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    try:
        text, failed = run(args.owner, args.max_repos, args.max_paths, needs=args.needs,
                           cache=args.cache, limit=args.limit, workers=args.workers)
    except Exception as error:
        print(f"OWNER-FAIL {args.owner}: {error}")
        return 2
    print(text)
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
