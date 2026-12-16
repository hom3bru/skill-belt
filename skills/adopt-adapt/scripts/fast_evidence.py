"""Run-local immutable captures and deterministic planning. Never execute donor data."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(repo, sha):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or any(
            part in (".", "..") for part in repo.split("/")) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("expected OWNER/REPO and full commit SHA")
    return f"{repo}@{sha}"


def capture(folder, identity, read):
    """Publish only complete captures. Detect stale or corrupt bytes on every reuse."""
    if not folder:
        return read()
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    target = root / digest(identity.encode())
    if root.is_symlink() or (hasattr(root, "is_junction") and root.is_junction()):
        raise ValueError("linked cache directory")
    if not target.exists():
        data = read()
        header = json.dumps([identity, digest(data)]).encode()
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
            tmp.write(header + b"\n" + data)
        try:
            try:
                os.link(tmp.name, target)
            except FileExistsError:
                pass
        finally:
            Path(tmp.name).unlink()
    if target.is_symlink() or not target.is_file():
        raise ValueError("invalid cache entry")
    header, sep, data = target.read_bytes().partition(b"\n")
    if not sep or json.loads(header) != [identity, digest(data)]:
        raise ValueError("capture mismatch, use a fresh run directory")
    return data


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()))


# Expand mechanisms across language and domain boundaries. Terms rank reads, never verdicts.
FAMILIES = (
    "quota quotas budget budgets limit rate reservation reserve lock atomic transaction concurrency "
    "parallel semaphore queue batch scheduler worker pool lease claim",
    "persistence persist database store storage schema migration transaction checkpoint recovery",
    "retry backoff timeout deadline cancel circuit fallback failure resilience",
    "render colour color palette css theme parse display gamut style",
    "search retrieve retrieval embedding embeddings index ranking vector rerank",
    "evaluation evaluate metric metrics benchmark trace latency measure timing cost telemetry",
    "validate validation provenance evidence citation verify receipt audit manifest",
)


def select(paths, needs, limit, imports=()):
    """Rank the entire filtered inventory before display caps, reserving a diversity slot."""
    if limit < 1 or not needs.strip():
        raise ValueError("provide recipient needs and a positive selection limit")
    terms = tokens(needs) - set("a an the in of to is and or for with on its new this has no".split())
    related = set()
    for group in FAMILIES:
        words = set(group.split())
        if words & terms:
            related.update(words)
    indexed = set(imports)

    def score(path):
        p = PurePosixPath(path)
        stem = tokens(p.stem)
        parent = tokens(str(p.parent))
        # A production module named test_timeout is not itself a test. Directory
        # signals and explicit test suffixes are stronger than a single word.
        test_path = bool(parent & {"tests", "test", "fixtures", "snapshots", "e2e", "spec"})
        test_file = bool(stem & {"spec", "fixture", "mock", "e2e", "cy"}) or p.stem.endswith((".test", "_test"))
        return (12 * (path in indexed) + 6 * len(stem & terms)
                + 3 * len(stem & (related - terms)) + min(2, len(parent & terms))
                + int(p.suffix.lower() in {".py", ".js", ".ts", ".go", ".rs", ".java", ".rb", ".cs"})
                - 5 * test_path - 3 * test_file
                - 4 * bool(stem & {"config", "lockfile", "generated"}))
    ranked = sorted(set(paths), key=lambda p: (-score(p), p))
    if len(ranked) <= limit or limit == 1:
        return ranked[:limit]
    chosen = ranked[:limit-1]
    visited = {str(PurePosixPath(p).parent) for p in chosen}
    other = next((p for p in ranked[limit-1:] if str(PurePosixPath(p).parent) not in visited),
                 ranked[limit-1])
    return chosen + [other]


# Independent of the recipient vocabulary. Round-robin across operational concerns
# so a large family of similar files cannot consume the entire second pass.
SWEEPS = (
    "crash shutdown graceful signal cleanup lifecycle teardown",
    "retry retries backoff timeout actionability polling poller",
    "profile profiler memory process telemetry resource performance",
    "egress redirect outbound permission security auth policy",
    "agent platform environment detect detection runtime",
    "run runner workflow execution orchestrator scheduler",
    "plugin manifest marketplace validation verify audit",
    "quota budget pricing billing rate concurrency reservation",
    "parse parser color colour normalize convert format",
    "store schema migration recovery persist database",
)


def sweep(paths, selected, limit):
    """Return additional files only, keeping small inventories exhaustive when possible."""
    if limit < 1:
        raise ValueError("positive sweep limit required")
    remaining = sorted(set(paths) - set(selected))
    if len(remaining) <= limit:
        return remaining
    groups = [set(group.split()) for group in SWEEPS]
    queues = [[] for _ in groups]
    for name in remaining:
        path = PurePosixPath(name)
        stem = tokens(path.stem)
        parent = tokens(str(path.parent))
        test = bool((parent | stem) & {"spec", "tests", "fixtures", "test", "snapshots", "mock", "e2e"}) or "cy" in stem
        for queue, group in zip(queues, groups):
            direct = stem & group
            # A package's entry point and documentation often carry only its directory name.
            entry = path.stem.lower() in {"index", "readme", "main", "package"}
            if direct or (entry and parent & group):
                # Prefer exact module names to incidental words in long filenames.
                priority = 0 if len(direct) >= 2 else 1 if direct == stem else 2 if entry else 3
                queue.append((test, priority, len(stem), -len(parent & group), name))
    result = {}
    for q in queues:
        q.sort(reverse=True)
    while any(queues):
        for q in queues:
            while q:
                name = q.pop()[-1]
                if name not in result:
                    result[name] = None
                    if len(result) == limit:
                        return list(result)
                    break
    return list(result)


def dependencies(path, text, paths):
    """Only follow references that resolve to an already enumerated source file."""
    refs = re.findall(r"""(?:from\s+|(?:import|require)\s*\(?\s*)['"](\.[^'"\n]+)['"]""", text)
    candidates = set()
    for ref in refs:
        base = os.path.normpath(str(PurePosixPath(path).parent / ref)).replace("\\", "/")
        for ext in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", "/index.ts", "/index.js"):
            candidates.add(base + ext)
    return sorted(candidates.intersection(paths))


def line_ranges(numbers):
    spans = []
    for n in sorted(set(numbers)):
        if spans and n == spans[-1][1] + 1:
            spans[-1][1] = n
        else:
            spans.append([n, n])
    return spans


def disposition(hits, pairs):
    """A pair may consume only exact, grounded hits. A need ID is not a hit."""
    known = {}
    for hit in hits:
        if hit["level"] not in ("CLAIMED", "PRESENT", "WIRED"):
            raise ValueError("source-only evidence cannot demonstrate execution")
        if hit["level"] == "WIRED" and not hit.get("activation", "").strip():
            raise ValueError("missing activation")
        key = digest(json.dumps([hit[k] for k in ("source", "path", "sha256", "lines", "need", "mechanism")],
                                ensure_ascii=True).encode())
        if key in known:
            raise ValueError("duplicate hit")
        known[key] = hit
    used = {key for pair in pairs for key in pair.get("hit_ids", [])}
    if used - known.keys():
        raise ValueError("unknown hit")
    return {key: hit for key, hit in known.items() if key not in used}


def blob_id(data):
    """Git blob identity, including its length header."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def snapshot(files):
    """Fingerprint explicit, governed inputs, including dirty files and prompts."""
    if not files:
        raise ValueError("empty snapshot")
    result = {}
    for name in files:
        path = Path(name)
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            raise ValueError("snapshot requires existing absolute file paths")
        result[str(path)] = digest(path.read_bytes())
    return result

SOURCE_SUFFIXES = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".cs", ".rb", ".mjs",
    ".sql", ".md", ".cpp", ".swift", ".kt", ".sh", ".css", ".html", ".vue", ".svelte",
    ".php", ".scala", ".lua", ".c", ".h", ".ex", ".exs", ".dart", ".r", ".cjs", ".mdx", ".json", ".yaml", ".yml", ".toml",
}


def source_paths(tree):
    """Use the same candidates during discovery and retrieval."""
    paths = []
    for entry in tree["tree"]:
        path = PurePosixPath(entry["path"])
        if (entry["type"] == "blob" and path.suffix.lower() in SOURCE_SUFFIXES
                and not set(path.parts) & {"node_modules", "dist", "build", "vendor", ".git"}):
            paths.append(entry["path"])
    return paths
