"""Local evidence/record tools. No network, dependency installation or donor execution.

Checks identity and process structure, NOT semantic truth or host output interception.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone

AXES = ("algorithms", "error_handling", "data_structures", "security_compliance", "performance")
RESULTS = {"ADOPT", "ADAPT", "ADAPT-with-prerequisite", "DISCARD", "ALREADY-COVERED", "OPPORTUNITY", "INCONCLUSIVE"}
LIVE_RESULTS = {"ADOPT", "ADAPT", "ADAPT-with-prerequisite"}
CONFIDENCE_LEVELS = {"low", "medium", "high"}  # anchors: SKILL.md §4
ADAPT_MIN_VALUE = 2  # SKILL.md §8 decision tree
ADOPT_MIN_FIT = 8
STATES = {
    "QUEUED": {"RESEARCHING", "UNPROCESSED", "CANCELLED"},
    "RESEARCHING": {"READY", "BLOCKED", "CANCELLED", "UNPROCESSED"},
    "BLOCKED": {"RESEARCHING", "CANCELLED", "UNPROCESSED"},
    "UNPROCESSED": {"RESEARCHING", "CANCELLED"},
    "CANCELLED": {"RESEARCHING"},
    "READY": {"RESEARCHING"},
}
TRANSFER_KEYS = ("behavior", "donor_closure", "recipient_seam", "semantics", "alternatives", "effects_retry", "composition", "rollback", "authorization")
CONFIDENCE_LABELS = {"stated", "documented", "observed", "inferred", "speculated"}
LEGAL_FLAGS = {"GREEN", "YELLOW", "RED", "UNKNOWN"}
LEGAL_ROUTES = {"permissive-alternative", "idea-only", "license-subset", "public-api", "author-license", "clean-room", "discard", "n/a-open-permissive", "statutory-interop"}
FLAG_CODES = {"LEGAL-RED", "LEGAL-UNKNOWN", "LEGAL-YELLOW", "PAID-ELEMENT", "HARD-BLOCK", "PERIMETER-LOCKED", "PROHIBITED-BEHAVIOR", "ANTI-DETECT", "WRAP-REQUIRED", "PII-GATE", "DB-BYPASS", "NEW-PII-STORE", "PLATFORM-BLOCK", "SURFACE-MISMATCH", "PROFILE-CAPTURE", "HOOK-CONFLICT", "INJECTION-RISK", "SUPPLY-CHAIN-RISK", "OPAQUE-CODE", "TOS-CONFLICT", "DATA-BROKER-RISK", "NEW-DEP", "FOOTPRINT"}
# R5: donor-risk classes (references/due-diligence.md), RE ladder (references/re-verification.md), hook intake (references/hook-intake.md).
RISK_CODES = {"FAIL-OPEN-GUARD", "RUNNER-MISCOUNT", "NO-ASSERT-VERIFIED", "SILENT-SKIP-PASS", "HARDCODED-CLAIM", "HOOK-AUTO-ANSWER", "HOOK-APPROVAL-UNLOGGED", "ENV-LEAK", "UNPINNED-SESSION-INSTALL", "INSTRUCTION-TRUNCATION", "OVERRIDE-FILE", "COMMENT-SUPPRESSION", "CLIENT-CONFIG-WRITE", "UNBOUNDED-STOP-HOOK", "TAG-PINNED-ACTIONS", "HAND-PATH-FILTERS", "PUBLISH-NO-HASH", "NO-TEST-TIMEOUT", "WARN-ONLY-LINT", "MISSING-HOOK-PASSES", "PERMISSIVE-DEFAULT",
              # R5.1: checker-honesty.md
              "AUTO-EXEC", "INSTRUCTION-TAMPER", "AGENT-ADDRESSED-TEXT", "DONOR-STEERED-MAP", "ERROR-BODY-SUCCESS", "SELF-ATTESTED-EVIDENCE", "CONTINUE-ON-ERROR", "UNRUN-SUITE", "ABSENT-METRIC-PASS", "RATCHET-LOWERED",
              # R5.2: group3 P7.3-P7.4
              "REVIEW-MARKED-ON-FAILURE", "DROPPED-FILES-MARKED", "LAST-COMMIT-ONLY", "BASE-URL-EXFIL", "MATCHER-MATCH-ALL", "UNQUOTED-PATH-SUBST", "FORCED-MANAGED-HOOK", "HOOK-CONFIG-WARN-ONLY", "HOOK-RUN-UNRECORDED", "CONFIG-HASH-ONLY-TRUST"}
ORACLE_KINDS = {"exact", "behavioral", "differential", "hardware", "independent-decode", "tolerance", "statistical", "fallback", "self-roundtrip", "recompile-only", "cross-impl"}
WEAK_ORACLES = {"self-roundtrip", "recompile-only", "fallback"}
AGENT_SOURCE_KINDS = {"skill", "hook", "mcp", "agent-config", "plugin"}
RE_STATUSES = {"pass", "fail", "mismatch", "unknown", "unsupported", "not-run"}
RE_SCOPES = {"unit", "bounded", "campaign"}
RE_LABELS = {"observed", "derived", "inferred"}
RE_METHOD_CHECKS = {
    "matching-decompilation": {"target_toolchain", "original_bytes", "link_targets"},
    "functional-reconstruction": {"reference_behavior", "differential_cases", "edge_cases"},
    "static-recompilation": {"instruction_semantics", "runtime_dependencies", "platform_behavior"},
    "engine-reimplementation": {"content_compatibility", "runtime_behavior", "save_script_compatibility"},
    "recovered-source-port": {"recovered_baseline", "platform_semantics", "end_to_end_regression"},
    "other": {"scoped_acceptance"},
}
RE_BEHAVIOR_ORACLES = {"exact", "behavioral", "differential", "hardware", "tolerance", "statistical", "cross-impl"}
HOOK_APPROVERS = {"user", "session-flag"}
FLAG_CODES |= RISK_CODES
SHA256 = re.compile(r"[0-9a-f]{64}")
# Fourth pass. Ladder levels and reviewer levels are the shared vocabulary's (references/evidence-vocabulary.md).
LADDER = ("claimed", "present", "wired", "tested", "observed")
RUN_LEVELS = {"tested", "observed"}
REVIEW_LEVELS = ("self", "fresh-context-same-model", "different-model", "human")
TRANSFER_RELATIONS = {"new", "replaces", "augments", "makes-usable"}  # references/transfer.md §4
SEAM_STATUSES = {"governed", "frozen", "perimeter", "ungoverned"}
REVIEWED_SEAMS = {"governed", "frozen", "perimeter"}
REFUTATION_OUTCOMES = {"confirmed", "refuted", "unknown"}
REUSE_ROUTES = LEGAL_ROUTES - {"discard"}
WAIVER_KEYS = ("by", "covers", "text", "date")
OUTCOME_RESULTS = ("passed", "failed", "skipped", "blocked", "not-run")  # evidence-vocabulary.md results
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
HTTP_URL = re.compile(r"https?://[^\s/]+\S*")


EXTENSIONLESS_FILES = "Makefile|Dockerfile|LICENSE|README|NOTICE|CODEOWNERS|Gemfile|Procfile|Rakefile|Justfile"
# A citation names a file (with an extension, or a well-known extensionless name) and a line from 1 up.
FILE_LINE = re.compile(r"(?:^|[\s(\[`'\"])(?:[A-Za-z]:)?[\\/]?(?:[\w.\-]+[\\/])*(?:[\w\-]+(?:\.[\w\-]+)+|" + EXTENSIONLESS_FILES + r"):[1-9]\d*")
CITED_URL = re.compile(r"https?://[^\s/]+\.[^\s/]+\S*")


def agent_surface_kind(kind):
    """True for a skill, hook, MCP server, plugin or agent config however the kind is written."""
    words = {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.split(r"[^a-z0-9]+", kind.lower()) if w}
    return bool(words & (AGENT_SOURCE_KINDS - {"agent-config"})) or {"agent", "config"} <= words


def check_donor_risks(ledger, source):
    risks = ledger.get("donor_risks")
    if risks is None:
        require(not agent_surface_kind(source["kind"]), "agent-surface donor requires ledger.donor_risks audit")
        return []
    require(isinstance(risks, list), "donor_risks must be a list")
    seen = set()
    for r in risks:
        strings(r, ("code", "evidence", "status", "scope"), "donor_risk")
        require(r["code"] in RISK_CODES, f"unknown donor risk code: {r['code']}")
        require(r["code"] not in seen, "duplicate donor risk code")
        seen.add(r["code"])
        require(r["status"] in {"present", "absent", "unknown"}, "donor_risk status must be present/absent/unknown")
        require(r["scope"] in {"whole", "mechanism", "both"}, "donor_risk scope invalid")
        require(FILE_LINE.search(r["evidence"]) or CITED_URL.search(r["evidence"]), "donor_risk evidence must cite file:line or a fetched URL")
    return [r for r in risks if r["status"] == "present"]


def check_re_claims(ledger, executions=None, explicit_decompiler=True):
    """`explicit_decompiler` is the schema-3 rule: every claim says whether it rests on decompiler output.
    Earlier schemas keep their contract, where only a volunteered `decompiler: true` is checked."""
    claims = ledger.get("re_claims", [])
    require(isinstance(claims, list), "re_claims must be a list")
    seen = set()
    for c in claims:
        strings(c, ("id", "claim", "status", "scope", "legal_posture"), "re_claim")
        require(c["id"] not in seen, "duplicate RE claim id")
        seen.add(c["id"])
        require(c["status"] in RE_STATUSES, "re_claim status must come from the RE ladder")
        require(c["scope"] in RE_SCOPES, "re_claim scope must be unit/bounded/campaign")
        if "reported_as" in c:
            require(nonempty(c["reported_as"]), "re_claim.reported_as must be nonempty text when present")
            if "campaign" in c["reported_as"].lower():
                require(c["scope"] == "campaign" and c["status"] == "pass", "bounded run cannot be reported as a campaign pass")
        prov = c.get("provenance")
        strings(prov, ("tool", "version", "sha256", "options", "label"), "re_claim.provenance")
        require(SHA256.fullmatch(prov["sha256"]), "re_claim provenance sha256 must be 64 lowercase hex")
        require(prov["label"] in RE_LABELS, "re_claim provenance label must be observed/derived/inferred")
        if explicit_decompiler:
            require(type(prov.get("decompiler")) is bool, "re_claim.provenance.decompiler must be true or false: say whether the claim rests on decompiler output (true requires label inferred; a tool's own confidence word is not this label)")
        if prov.get("decompiler") is True:
            require(prov["label"] == "inferred", "decompiler output must be labelled inferred")
        a, n = c.get("assertions"), c.get("negative_controls")
        require(type(a) is int and type(n) is int and a >= 0 and n >= 0, "re_claim needs integer assertions and negative_controls")
        require(type(c.get("verified")) is bool, "re_claim.verified must be boolean")
        if c["verified"]:
            require(a >= 1 and n >= 1, "verified requires at least one assertion and one negative control")
            require(c["status"] == "pass", "verified requires status pass")
        if c["status"] == "pass":
            require(a >= 1, "pass requires at least one assertion")
        # R5.1: oracle kind (photocraft corpus.rs:24-31; Decompile-Diverge 2609.05370) and run counts (ghidra-mcp tests.yml:129-171)
        kind = c.get("oracle_kind")
        if kind is not None or c["verified"]:
            require(kind in ORACLE_KINDS, "re_claim.oracle_kind required for verified claims and must be a known kind")
            if c["verified"]:
                require(kind not in WEAK_ORACLES, "recompile-only/self-roundtrip/fallback oracle cannot make a claim verified")
        counts = c.get("run_counts")
        if counts is not None:
            require(isinstance(counts, dict) and all(type(counts.get(k)) is int and counts[k] >= 0 for k in ("total", "skipped", "failed")), "run_counts needs integer total/skipped/failed")
            require(counts["skipped"] + counts["failed"] <= counts["total"], "run_counts inconsistent")
            if c["status"] == "pass":
                require(counts["total"] > 0, "zero tests run cannot be a pass")
                require(counts["failed"] == 0, "failed tests cannot be a pass")
                if counts["skipped"]:
                    require(isinstance(c.get("skip_allowlist"), list) and len(c["skip_allowlist"]) == counts["skipped"] and all(nonempty(x) for x in c["skip_allowlist"]), "skipped tests in a pass need one allow-listed reason each")
        check_re_method(c)
        if executions is not None and (c["status"] == "pass" or c["verified"]):
            receipt = bound_execution(c, executions, "passing RE claim")
            require(receipt["run_counts"] == c["run_counts"] and receipt["assertions"] == a and receipt["negative_controls"] == n, "RE counts differ from captured execution checks")
            require(receipt["tool"]["sha256"] == prov["sha256"], "RE tool hash differs from captured execution tool")


def execution_verifier():
    spec = importlib.util.spec_from_file_location("aa_execution", Path(__file__).with_name("execution.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify_evidence


def bound_execution(claim, executions, label):
    ident = claim.get("execution")
    require(isinstance(ident, str) and ident in executions, f"{label} requires captured execution evidence; keep unexecuted work unvalidated/not-run")
    receipt = executions[ident]
    require(receipt.get("_read_scope") != "unread", f"{label} cites unread execution evidence")
    require(receipt["eligible"] is True, f"{label} execution is not eligible: {receipt['reason']}")
    return receipt


def check_subsystems(coverage, evidence, executions, source):
    rows = coverage.get("subsystems")
    if rows is None:
        return
    subsystems = identifiers(rows, "coverage.subsystems")
    require(subsystems, "subsystem coverage cannot be empty; omit it for legacy selected-file records")
    for row in subsystems.values():
        strings(row, ("scope", "mapped", "inspected", "exercised", "limitations"), "subsystem")
        for key in ("mapped", "inspected", "exercised"):
            require(row[key] in {"complete", "partial", "unknown", "not-run", "not-applicable"}, f"subsystem.{key} has unknown state")
        support = refs(row.get("evidence"), evidence, "subsystem.evidence", row["inspected"] in {"complete", "partial"})
        require(all(e["subject"] == source["id"] and e["read_scope"] != "unread" for e in support), "subsystem evidence wrong source or unread")
        runs = refs(row.get("execution", []), executions, "subsystem execution evidence", row["exercised"] in {"complete", "partial"})
        require(all(r["subject"] == source["id"] for r in runs), "subsystem execution evidence belongs to another source")
        require(all(r.get("_read_scope") != "unread" for r in runs), "subsystem cites unread execution evidence")
        if row["exercised"] == "complete":
            require(any(r["run_counts"]["total"] > r["run_counts"]["skipped"] for r in runs), "complete exercised coverage needs executed positive checks")


def check_re_method(claim):
    """Check declared method and evidence shape, never certify their semantic truth."""
    method = claim.get("method")
    require(isinstance(method, str) and method in RE_METHOD_CHECKS, "RE claim requires a recognised method; split hybrid work into separate claims")
    strings(claim, ("output", "baseline", "contribution", "distribution"), "re_claim method contract")
    if method == "other":
        strings(claim, ("method_reason",), "re_claim other method")
    if "skip_allowlist" in claim:
        require(isinstance(claim["skip_allowlist"], list) and all(nonempty(x) for x in claim["skip_allowlist"]), "skip_allowlist must be a list of nonempty reasons")
    checks = claim.get("method_checks")
    require(isinstance(checks, dict) and set(checks) == RE_METHOD_CHECKS[method], f"{method} needs method_checks: {', '.join(sorted(RE_METHOD_CHECKS[method]))}")
    for name, check in checks.items():
        strings(check, ("status", "evidence"), f"method_checks.{name}")
        require(check["status"] in RE_STATUSES, "method check status must come from the RE ladder")
        if claim["status"] == "pass" or claim["verified"]:
            require(check["status"] == "pass", "passing RE claim requires every method check to pass; keep incomplete work unknown/mismatch/not-run")
    if claim["status"] == "pass":
        require(claim["negative_controls"] >= 1, "pass requires a negative control")
        require(claim.get("oracle_kind") in ORACLE_KINDS - WEAK_ORACLES, "pass requires a discriminating oracle_kind")
        require(isinstance(claim.get("run_counts"), dict), "passing RE claim requires run_counts")
        counts = claim["run_counts"]
        require(counts["total"] > counts["skipped"], "all-skipped RE run cannot pass")
        if method == "matching-decompilation":
            require(claim["oracle_kind"] == "exact", "matching decompilation requires an exact original-byte oracle")
        elif method != "other":
            require(claim["oracle_kind"] in RE_BEHAVIOR_ORACLES, "this reconstruction method requires a behavioral oracle; independent byte decoding alone is insufficient")
    progress = claim.get("progress")
    if progress is not None:
        strings(progress, ("unit", "basis"), "re_claim.progress")
        n, d = progress.get("numerator"), progress.get("denominator")
        require(type(n) is int and type(d) is int and 0 <= n <= d and d > 0, "progress needs integer 0 <= numerator <= denominator and denominator > 0")
        require(isinstance(progress.get("exclusions"), list) and all(nonempty(x) for x in progress["exclusions"]), "progress needs an explicit exclusions list")


def check_hooks(ledger):
    hooks = ledger.get("hooks", [])
    require(isinstance(hooks, list), "hooks must be a list")
    seen = set()
    for h in hooks:
        strings(h, ("id", "content_sha256", "approved_sha256", "approved_by", "output_schema", "env", "approval_log", "on_error"), "hook")
        require(h["id"] not in seen, f"duplicate hook id: {h['id']}")
        seen.add(h["id"])
        require(SHA256.fullmatch(h["content_sha256"]) and SHA256.fullmatch(h["approved_sha256"]), "hook hashes must be 64 lowercase hex")
        require(h["content_sha256"] == h["approved_sha256"], f"hook {h['id']} edited: approval revoked")
        # R5.2: Codex hashes config only (discovery.rs:768-794); adopt-adapt also hashes the script and every file it loads.
        files, approved = h.get("files"), h.get("approved_files")
        require(isinstance(files, list) and files, "hook must hash its script and every file it loads (config-only hash is not enough)")
        require(isinstance(approved, dict), "hook needs approved_files {path: sha256}")
        for f in files:
            strings(f, ("path", "sha256"), "hook file")
            require(SHA256.fullmatch(f["sha256"]), "hook file sha256 must be 64 lowercase hex")
            require(approved.get(f["path"]) == f["sha256"], f"hook file {f['path']} changed or unapproved: approval revoked")
        require(set(approved) == {f["path"] for f in files}, "approved hook files differ from hashed files")
        if "matcher" in h:
            require(nonempty(h["matcher"]), "hook matcher must be a nonempty pattern; an empty matcher matches everything")
            try:
                re.compile(h["matcher"])
            except re.error:
                raise Invalid("invalid hook matcher must be an error, never match-all")
        require(h.get("decision_log") == "durable", "hook runs and decisions need a durable per-session record")
        require(h["approved_by"] in HOOK_APPROVERS, "hook approval must come from user or session flag, never project config")
        require(h["output_schema"] == "strict", "hook output schema must be strict (reject unknown fields, block needs reason)")
        require(h["env"] == "allowlist", "hook env must be an allowlist")
        require(h["approval_log"] == "visible-named", "hook approvals must be logged visibly naming the hook")
        require(h["on_error"] in {"ask", "deny"}, "hook must not fail open")
        require("auto_answer" not in h or h["auto_answer"] is False, "hook may not auto-answer user questions (auto_answer must be false or absent)")
        if "event" in h:
            require(nonempty(h["event"]), "hook event must be nonempty text when present")
        if "stop" in h.get("event", "").lower():
            require(type(h.get("max_iterations")) is int and h["max_iterations"] > 0, "stop hook needs a positive iteration cap")


class Invalid(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Invalid(message)


GENERIC_SALVAGE_NOTES = {
    "", "x", "none", "nothing", "n a", "na", "nil", "no", "nope", "empty",
    "same", "tbd", "todo", "skip", "skipped", "pass", "ok", "null",
    "none found", "nothing found", "not applicable", "no salvage",
    "nothing to see here", "no findings", "none observed", "nothing useful", "no value",
}


def _check_salvage_note(axis, note):
    norm = re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", note).casefold()).strip()
    require(norm not in GENERIC_SALVAGE_NOTES and len(norm) >= 8,
            f"salvage.{axis}.note must be specific and evidenced, not a generic placeholder")
    return norm


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def now():
    return datetime.now(timezone.utc).isoformat()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    """Atomic local write; never follow an existing output symlink."""
    _save_bytes(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def _save_bytes(path, data):
    """Owned atomic replacement, also used to restore exact prior receipt bytes."""
    path = Path(path)
    require(not path.is_symlink(), f"output is a symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".aa-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def contained(root, relative):
    require(nonempty(relative), "missing relative artifact path")
    rel = Path(relative)
    require(not rel.is_absolute() and ".." not in rel.parts and ":" not in relative, "artifact path must stay inside its root")
    root = Path(root).resolve()
    current = root
    for part in rel.parts:
        current = current / part
        require(not current.is_symlink() and not (hasattr(current, "is_junction") and current.is_junction()), "linked artifact paths are not allowed")
    require(current.resolve().is_relative_to(root), "artifact escapes root")
    return current


class _ReadSet:
    """One operation's byte-checked reads; never survives a public operation.

    A bounded byte cache avoids rereading captures for each claim/link. Overflow
    falls back to rereading and checking the original hash, not rejecting input.
    """
    CACHE_BYTES = 64 * 1024 * 1024

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.hashes = {}
        self.cache = {}
        self.cached_bytes = 0

    def read(self, relative):
        path = contained(self.root, relative)
        key = path.relative_to(self.root).as_posix()
        if key in self.cache:
            return self.cache[key]
        data = path.read_bytes()
        identity = (len(data), digest(data))
        require(key not in self.hashes or self.hashes[key] == identity,
                f"checked file changed during operation: {key}")
        self.hashes[key] = identity
        if self.cached_bytes + len(data) <= self.CACHE_BYTES:
            self.cache[key] = data
            self.cached_bytes += len(data)
        return data

    def unchanged(self, overrides=None):
        overrides = overrides or {}
        for name, expected in self.hashes.items():
            if name in overrides:
                expected = (len(overrides[name]), digest(overrides[name]))
            data = contained(self.root, name).read_bytes()
            require((len(data), digest(data)) == expected,
                    f"checked file changed during operation: {name}")


def identifiers(items, label):
    require(isinstance(items, list), f"{label} must be a list")
    result = {}
    for item in items:
        require(isinstance(item, dict), f"{label} entry must be an object")
        ident = item.get("id")
        require(isinstance(ident, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", ident), f"invalid {label} id")
        require(ident not in result, f"duplicate {label} id: {ident}")
        result[ident] = item
    return result


def strings(obj, keys, label):
    require(isinstance(obj, dict), f"{label} must be an object")
    for key in keys:
        require(nonempty(obj.get(key)), f"{label}.{key} needs nonempty text")


def refs(value, pool, label, required=True):
    require(isinstance(value, list) and (bool(value) or not required), f"{label} needs {'nonempty ' if required else ''}references")
    require(all(isinstance(x, str) and x in pool for x in value), f"{label} contains unknown references")
    require(len(value) == len(set(value)), f"{label} repeats references")
    return [pool[x] for x in value]


def score(rubric, components, penalty):
    require(rubric in known_rubrics(), "unknown rubric")
    limits = [3, 2, 3, 2] if rubric in {"tooling", "coding-workflow"} else [3, 3, 2, 2]
    require(isinstance(components, list) and len(components) == 4, "score needs four components")
    require(all(type(v) is int and 0 <= v <= cap for v, cap in zip(components, limits)), "score component outside rubric")
    require(type(penalty) is int and penalty in {-2, -1, 0}, "penalty must be -2, -1 or 0")
    return sum(components) + penalty


# Profile names are the installed files in references/profiles/ plus the aliases those profiles declare,
# so an edition that omits a recipient's profile also omits its name. No recipient is named in code.
PROFILE_DIR = Path(__file__).resolve().parents[1] / "references" / "profiles"


GENERIC_ALIASES = {"tooling": "coding-workflow"}  # legacy v2 name


def profile_aliases():
    aliases_file = PROFILE_DIR / "aliases.json"  # profile-owned legacy names, shipped with those profiles
    # Profile metadata, not a record: read directly so building the CLI parser never loads a record.
    declared = json.loads(aliases_file.read_text(encoding="utf-8-sig")) if aliases_file.is_file() else {}
    require(isinstance(declared, dict), "profile aliases must be a JSON object")
    aliases = {**GENERIC_ALIASES, **declared}
    require(all(isinstance(k, str) and isinstance(v, str) for k, v in aliases.items()), "profile aliases must map names to profile names")
    return aliases


def known_profiles():
    stems = {p.stem for p in PROFILE_DIR.glob("*.md")}
    return stems | {alias for alias, target in profile_aliases().items() if target in stems} | {"unspecified"}


def known_rubrics():
    return (known_profiles() - {"unspecified"}) | {"generic"}


def resolve_profile(name):
    return profile_aliases().get(name, name) if isinstance(name, str) else name


def rubric_for(profile):
    """The rubric a recipient is scored on: its own profile's when that profile has a '## … Rubric' section,
    otherwise the generic rubric (SKILL.md §4). An unspecified recipient has none."""
    name = resolve_profile(profile)
    if name == "unspecified":
        return None
    path = PROFILE_DIR / f"{name}.md"
    if name == "generic" or not path.is_file():
        return "generic"
    return name if re.search(r"^## .*\bRubric\b", path.read_text(encoding="utf-8"), re.M) else "generic"


ROUTING_SECTION = re.compile(r"^## Routing signals[^\n]*\n(.*?)(?=^## |\Z)", re.M | re.S)


def routing_index():
    """Every installed profile's '## Routing signals' section, generated so it cannot drift from the profiles.
    A run reads this instead of every profile, then loads only the profiles it selects (references/routing.md)."""
    lines = ["# Routing index", "",
             "Generated by `aa.py routing-index` from the `## Routing signals` section of each installed profile. "
             "Choose recipients here, then read only the chosen profiles in full."]
    for path in sorted(PROFILE_DIR.glob("*.md")):
        match = ROUTING_SECTION.search(path.read_text(encoding="utf-8"))
        require(match is not None, f"profile {path.stem} has no '## Routing signals' section")
        lines.extend(["", f"## {path.stem} (references/profiles/{path.name})", "", match.group(1).strip()])
    return "\n".join(lines) + "\n"


def profile_path_rules_file(name):
    require(isinstance(name, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name) is not None, "profile name must be a lowercase profile id")
    path = PROFILE_DIR / f"{name}-path-rules.json"
    require(path.is_file(), f"profile {name} ships no path-rules file")
    return path
CONFIDENCE = {"high", "medium", "low"}


def check_routing(record):
    """Validate recorded routing, not host activation or automatic path detection.

    Every recipient with a verdict (a READY pair) needs a routing row for its profile, `unspecified` included,
    so a profile cannot be inherited silently from `init`. Input-only and incomplete pairs stay recoverable."""
    recipients = record["recipients"]
    routing = record.get("routing")
    seen = {}
    if routing is not None:
        require(isinstance(routing, list) and routing, "routing must be a nonempty list")
        for row in routing:
            require(isinstance(row, dict) and set(row) == {"profile", "confidence", "evidence", "explicit"}, "routing row needs profile/confidence/evidence/explicit")
            require(row["profile"] in known_profiles(), "unknown routing profile")
            require(resolve_profile(row["profile"]) not in seen, "duplicate routing profile")
            require(row["confidence"] in CONFIDENCE, "routing confidence must be high/medium/low")
            require(isinstance(row["evidence"], list) and row["evidence"] and all(isinstance(x, str) and x.strip() for x in row["evidence"]), "routing row needs evidence strings")
            require(type(row["explicit"]) is bool, "routing explicit must be boolean")
            if row["profile"] == "self":
                require(row["explicit"] is True, "never route to self without explicit user intent")
            seen[resolve_profile(row["profile"])] = row
    with_verdict = {x.get("recipient") for x in record["items"] if isinstance(x, dict) and x.get("state") == "READY"}
    for r in recipients:
        if r.get("profile") == "self":
            require(routing is not None, "self profile requires a routing entry with explicit intent")
        if r.get("id") in with_verdict or r.get("profile") == "self":
            require(resolve_profile(r.get("profile")) in seen,
                    f"recipient {r.get('id')} profile {r.get('profile')} not justified in routing: every recipient with a verdict requires a routing entry for its profile (`unspecified` included)")


def check_multi_recipient(record):
    """R3: one shared donor ledger per source; no recipient-claim bleed."""
    by_source = {}
    for item in record["items"]:
        if item.get("state") != "READY":
            continue
        by_source.setdefault(item["source"], []).append(item)
        for cid in item["decision"].get("recipient_claims", []):
            claim = next((c for c in record["claims"] if c["id"] == cid), None)
            require(claim is not None and claim["subject"] == item["recipient"], f"{item['id']}: recipient claim {cid} belongs to another recipient (profile bleed)")
    for source, items in by_source.items():
        primaries = {tuple(sorted(x["ledger"]["primary"])) for x in items}
        require(len(primaries) == 1, f"source {source}: recipients must share one donor evidence ledger (primary receipts differ)")


def doubt_depth(verdict, value=None, live=False, consequential=False, uncertain=False, salvage_found=False):
    """The single doubt rule of SKILL.md §7, shared by the CLI and the validator."""
    full = verdict in LIVE_RESULTS or live or salvage_found or consequential or uncertain or (value is not None and 5 <= value <= 7)
    return "full" if full else "light"


def check_mechanism_value(decision):
    value = decision.get("mechanism_value")
    if isinstance(value, str):
        raise Invalid(f"decision.mechanism_value must be an integer 0-3 (SKILL.md §4 anchors); legacy text {value!r} needs re-assessment, not conversion")
    require(type(value) is int and 0 <= value <= 3, "decision.mechanism_value must be an integer 0-3 (SKILL.md §4 anchors)")
    require(decision.get("confidence_level") in CONFIDENCE_LEVELS, "decision.confidence_level must be low, medium or high (SKILL.md §4 anchors)")
    return value


def check_inventory_ladder(inventory, executions, recipient_id):
    """SKILL.md §0.7 / evidence-vocabulary.md: TESTED and OBSERVED need a receipt from a run in this work."""
    implemented = inventory["implemented"]["state"] == "present"
    for key in ("wired", "tested", "observed"):
        if inventory[key]["state"] == "present":
            require(implemented, f"inventory.{key} present requires inventory.implemented present")
    for key, label in (("tested", "TESTED"), ("observed", "OBSERVED")):
        if inventory[key]["state"] == "present":
            receipt = executions.get(inventory[key].get("run")) if isinstance(inventory[key].get("run"), str) else None
            require(receipt is not None and receipt["subject"] == recipient_id and receipt.get("_read_scope") != "unread" and receipt["eligible"] is True,
                    f"inventory.{key} present needs `run` = the ID of this recipient's eligible execution evidence: {label} means it ran in this work with a passing receipt; author-tested results rank no higher than WIRED (keep the state unknown and say so in scope)")


IDEA_CHECKS = {"patent_signal": {"none", "hit", "unknown"}, "terms_restriction": {"none", "present", "unknown"}}


def check_legal_row(row, label, legal):
    """references/legal.md: the patent-signal check runs on every reuse route; GREEN needs no patent signal, and
    GREEN(idea-only) also needs no terms restriction. A hit is YELLOW plus counsel."""
    reuse = row.get("route") in REUSE_ROUTES
    if reuse:
        require(row.get("patent_signal") in IDEA_CHECKS["patent_signal"], f"{label}: every reuse route needs patent_signal (hit/none/unknown)")
    if row.get("route") == "idea-only":
        allowed = IDEA_CHECKS["terms_restriction"]
        require(row.get("terms_restriction") in allowed, f"{label}: idea-only route needs terms_restriction ({'/'.join(sorted(allowed))})")
        if row["flag"] == "GREEN":
            require(row["patent_signal"] == "none" and row["terms_restriction"] == "none", f"{label}: GREEN(idea-only) needs patent_signal none and terms_restriction none; otherwise the flag is YELLOW or worse")
    elif reuse and row["flag"] == "GREEN":
        require(row["patent_signal"] == "none", f"{label}: GREEN needs patent_signal none on every reuse route (MIT and BSD carry no patent grant); a hit or an open patent question is YELLOW or worse")
    if reuse and row["patent_signal"] == "hit":
        require(legal.get("escalate_to_lawyer") is True, f"{label}: a patent-signal hit is YELLOW plus counsel; set escalate_to_lawyer true")


def effective_flag(row, legal, label):
    """An UNKNOWN licence becomes YELLOW only with the owner's recorded waiver; nothing else can be waived."""
    waiver = row.get("waiver")
    if waiver is None:
        return row["flag"]
    strings(waiver, WAIVER_KEYS, f"{label}.waiver")
    require(row["flag"] == "UNKNOWN", f"{label}: an owner waiver applies only to an UNKNOWN flag")
    require(waiver["covers"] == "licence", f"{label}: an owner waiver covers an unknown licence only; unknown terms, TPM status or hard-line facts cannot be waived")
    require(ISO_DATE.fullmatch(waiver["date"]) is not None, f"{label}: waiver date must be YYYY-MM-DD")
    require(legal.get("hard_line_hit") is False, f"{label}: no waiver applies past a hard line")
    return "YELLOW"


def check_build_own(legal, decision):
    """Blocked reuse never silently ends salvage, including legacy unclassified rows."""
    parts = {p['id']: p for p in legal.get('parts', [])}
    for row in (legal, *parts.values()):
        if row['flag'] not in {'RED', 'UNKNOWN'}:
            continue
        label = 'legal ' + row.get('id', 'whole tool')
        build = row.get('build_own')
        blocker = row.get('build_own_blocker')
        require(('build_own' in row) != ('build_own_blocker' in row),
                f'{label}: requires build_own companion or build_own_blocker, exclusively')
        if 'build_own_blocker' in row:
            require(isinstance(blocker, dict), f'{label}: build_own_blocker must be an object')
            strings(blocker, ('kind', 'basis'), label + ' blocker')
            require(blocker['kind'] in {'patent', 'terms', 'trademark', 'hard-line'}, f'{label}: invalid blocker kind')
            if legal['hard_line_hit']:
                require(blocker['kind'] == 'hard-line', f'{label}: hard line must be named')
            continue
        require(not legal['hard_line_hit'], f'{label}: hard line forbids build_own')
        require(isinstance(build, dict), f'{label}: build_own must be an object')
        strings(build, ('legal_part', 'behavior', 'own_tests'), label + ' build_own')
        require(build.get('no_copy') is True, f'{label}: build_own requires no_copy true (code/text/weights/assets)')
        part = parts.get(build['legal_part'])
        require(part is not None and part is not row, f'{label}: build_own must name a separate legal_part')
        require(part['route'] in {'idea-only', 'clean-room'} and part['flag'] in {'GREEN', 'YELLOW'},
                f'{label}: build_own requires a GREEN/YELLOW idea-only or clean-room part')
        # A clean-room label does not clear assent or patent uncertainty either.
        require(part.get('terms_restriction') in {'none', 'present', 'unknown'}, f'{label}: build_own needs terms_restriction')
        if part['route'] == 'clean-room':
            firewall = build.get('firewall')
            strings(firewall, ('separation_evidence',), label + ' clean-room firewall')
            require(firewall.get('implementer_unexposed') is True,
                    f'{label}: clean-room firewall requires an implementer unexposed to source/tests')
        if part.get('patent_signal') != 'none' or part['terms_restriction'] != 'none':
            require(part['flag'] == 'YELLOW', f'{label}: build_own open patent/terms requires YELLOW')
        if part['flag'] == 'YELLOW':
            strings(build, ('prerequisite',), label + ' build_own')
    if legal['flag'] in {'RED', 'UNKNOWN'}:
        require(decision['whole_tool'] == 'DISCARD', 'whole-tool DISCARD required; tool only, not original build')


def legal_basis(legal, decision):
    """Return (effective flag, part or None, route) governing a transfer: a named clean part, or the whole tool."""
    ident = decision.get("legal_part")
    parts = legal.get("parts")
    check_legal_row(legal, "ledger.legal", legal)
    whole = effective_flag(legal, legal, "ledger.legal")
    rows = {}
    if parts is not None:
        rows = identifiers(parts, "legal.parts")
        for row in rows.values():
            strings(row, ("part", "flag", "route", "basis"), "legal part")
            require(row["flag"] in LEGAL_FLAGS and row["route"] in LEGAL_ROUTES, "legal part needs a known flag and route")
            check_legal_row(row, f"legal part {row['id']}", legal)
            effective_flag(row, legal, f"legal part {row['id']}")
            if legal["hard_line_hit"]:
                require(row["flag"] == "RED", f"hard line: legal part {row['id']} comes from a donor past a hard line and must be RED")
    if ident is None:
        return whole, None, legal["route"]
    require(parts is not None and ident in rows, "decision.legal_part must name an entry in ledger.legal.parts")
    require(not legal["hard_line_hit"], "hard line: no part of a donor past a hard line may transfer")
    part = rows[ident]
    if whole in {"RED", "UNKNOWN"}:
        require(decision["whole_tool"] == "DISCARD", "whole-tool legal RED/UNKNOWN requires whole-tool DISCARD; only the named clean part may transfer")
    require(part["route"] != "discard", "a discarded legal part cannot carry a transfer")
    return effective_flag(part, legal, f"legal part {part['id']}"), part, part["route"]


def check_caps(decision, decisive, mechanism_value, source_id):
    """SKILL.md §4: confidence and mechanism value are capped by the ladder levels of the claims they rest on."""
    level = {c["id"]: LADDER.index(c["level"]) for c in decisive}
    confidence = decision["confidence_level"]
    if decision["result"] == "INCONCLUSIVE":
        require(confidence == "low", "INCONCLUSIVE means a decisive unknown is open: confidence_level must be low")
    weak = [c["id"] for c in decisive if c["status"] == "inferred" or c["level"] == "claimed"]
    if weak:
        require(confidence == "low", f"confidence_level must be low: decisive claim(s) {', '.join(weak)} rest on CLAIMED or inferred evidence (SKILL.md §4)")
    if confidence == "high":
        require(all(level[c["id"]] >= LADDER.index("wired") for c in decisive) and any(c["level"] in RUN_LEVELS for c in decisive),
                "confidence_level high needs every decisive claim at WIRED or above and at least one TESTED or OBSERVED claim with its run")
    if mechanism_value >= 2:
        require(any(c["subject"] == source_id and c["status"] == "supported" and level[c["id"]] >= LADDER.index("present") for c in decisive),
                "mechanism_value >= 2 needs the donor mechanism inspected at PRESENT or above (a supported source claim at level present or higher)")
    if mechanism_value == 3:
        require(any(c["level"] in RUN_LEVELS for c in decisive), "mechanism_value 3 needs a decisive claim at TESTED or OBSERVED, with its run recorded in this work")


def check_review(review, root, required, reason, read_bytes=None):
    """SKILL.md §7: an independent review is required only for ADOPT, governed/frozen/perimeter seams, consequential
    decisions or high confidence; its level comes from the shared vocabulary and self never satisfies it."""
    if review is None:
        require(not required, f"independent review required ({reason}): record ledger.review with a level above self and the packet or report hash")
        return
    strings(review, ("level", "artifact", "sha256", "disconfirming"), "review")
    require(review["level"] in REVIEW_LEVELS, "review level must be self, fresh-context-same-model, different-model or human")
    require(type(review.get("checked")) is bool, "review.checked must be boolean (was the strongest disconfirming observation checked?)")
    require(SHA256.fullmatch(review["sha256"]) is not None
            and digest(read_bytes(review["artifact"]) if read_bytes else contained(root, review["artifact"]).read_bytes()) == review["sha256"],
            "review artifact bytes do not match review.sha256")
    if required:
        require(review["level"] != "self", f"independent review required ({reason}): level self cannot satisfy it")


def check_refutation_targets(targets):
    require(isinstance(targets, list) and targets, "coverage.refutation_targets missing")
    for row in targets:
        target = row.get("target") if isinstance(row, dict) else row
        if isinstance(row, dict):
            require(set(row) <= {"target", "outcome"} and row.get("outcome") in REFUTATION_OUTCOMES, "refutation target outcome must be confirmed, refuted or unknown")
        require(isinstance(target, str) and len(re.findall(r"[^\W\d_]{2,}", target)) >= 2,
                "refutation target must state the observation that would refute the claim, not a placeholder")


def refutation_text(row):
    return f"{row['target']} ({row['outcome']})" if isinstance(row, dict) else row


GIT_HEAD_TIMEOUTS = (10, 30)  # seconds; a busy machine gets one longer second attempt


def git_head(root):
    for seconds in GIT_HEAD_TIMEOUTS:
        try:
            result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=seconds, check=False)
        except subprocess.TimeoutExpired:
            continue
        return result.stdout.strip() if result.returncode == 0 else None
    # A missing HEAD must not be guessed: it would report a changed recipient where only the machine was slow.
    raise Invalid(f"environment, not a record finding: git did not answer rev-parse HEAD for {root} within {sum(GIT_HEAD_TIMEOUTS)} seconds over {len(GIT_HEAD_TIMEOUTS)} attempts; rerun when the machine is less busy")


def snapshot(root, paths):
    root = Path(root).resolve()
    require(root.is_dir(), "recipient root missing")
    require(paths and len(paths) == len(set(paths)), "snapshot requires unique explicit paths")
    files = {}
    for name in sorted(paths):
        p = contained(root, name)
        require(not p.exists() or p.is_file(), f"snapshot path is not a file: {name}")
        files[name] = digest(p.read_bytes()) if p.exists() else None
    try:
        head = git_head(root)
    except FileNotFoundError:
        head = None
    identity = {"root": str(root), "head": head, "files": files}
    return {**identity, "id": digest(canonical(identity)), "captured_at": now(), "scope": "Explicit listed files only; undiscovered configuration is not covered."}


def check_snapshot(value, live=True):
    strings(value, ("root", "id", "captured_at", "scope"), "snapshot")
    require(isinstance(value.get("files"), dict) and value["files"], "snapshot needs selected files")
    identity = {k: value[k] for k in ("root", "head", "files")}
    require(value["id"] == digest(canonical(identity)), "snapshot identity mismatch")
    if live:
        require(snapshot(value["root"], list(value["files"]))["id"] == value["id"], "recipient snapshot is stale or changed worktree/configuration")


def capture(run_dir, path, subject, revision):
    require(nonempty(subject) and nonempty(revision), "capture requires subject and revision")
    root = Path(run_dir).resolve()
    require(not Path(path).is_symlink(), "capture source must not be a symlink")
    data = Path(path).read_bytes()
    sha = digest(data)
    relative = f"artifacts/{sha}.bin"
    target = contained(root, relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        require(target.read_bytes() == data, "existing capture content conflict")
    else:
        target.write_bytes(data)
    # This is a local byte receipt, not authentication of remote acquisition or semantic truth.
    return {"id": "e" + digest(canonical([subject, revision, sha]))[:20], "subject": subject, "revision": revision, "path": relative, "sha256": sha, "bytes": len(data), "origin": str(Path(path).resolve()), "captured_at": now(), "read_scope": "unread", "limitations": "Local bytes captured; remote provenance and claim entailment require review."}


def parse_recipient(spec):
    """`id=profile`, or a bare `id` that defaults to `unspecified` (no fit, no ADAPT, and no verdict until a
    routing row records the chosen profile)."""
    require(isinstance(spec, str), "recipient must be text: id or id=profile")
    ident, separator, profile = spec.partition("=")
    profile = profile if separator else "unspecified"
    require(profile in known_profiles(), f"recipient {ident}: unknown profile {profile!r}; installed: {', '.join(sorted(known_profiles()))}")
    return ident, profile


def init_run(root, sources, recipients, *, schema_version=3):
    root = Path(root)
    require(type(schema_version) is int and schema_version in {2, 3}, "unsupported new record schema")
    require(not any((root / name).exists() for name in ("run.json", "inputs.json", "intake.json")), "run already exists")
    source_rows = [{"id": f"s{i+1}", "locator": url, "revision": "unresolved", "kind": "unresolved"} for i, url in enumerate(sources)]
    recipient_rows = [{"id": rid, "profile": profile, "revision": "unresolved", "snapshot": None} for rid, profile in map(parse_recipient, recipients)]
    identifiers(recipient_rows, "recipients")
    require(not ({s["id"] for s in source_rows} & {r["id"] for r in recipient_rows}), "need distinct source and recipient IDs (source IDs are s1, s2, ...)")
    pairs = [{"id": f"q{i+1}", "source": s["id"], "recipient": r["id"], "state": "QUEUED", "transitions": ["QUEUED"], "reason": "Not yet researched"} for i, (s, r) in enumerate((s, r) for s in source_rows for r in recipient_rows)]
    record = {
        "schema_version": schema_version, "report_format": "decision-frontier-v1",
        "request": "Record the user's requested outcome",
        "host": {"name": "unknown", "renderer_rejects_incomplete_record": True,
                 "host_prevents_freeform_final": "unavailable", "host_detects_violation": "exported-report-only"},
        "sources": source_rows, "recipients": recipient_rows, "evidence": [], "claims": [], "items": pairs,
    }
    inputs = {"sources": source_rows, "pairs": [{k: x[k] for k in ("id", "source", "recipient")} for x in pairs]}
    if schema_version == 3:
        inputs["schema_version"] = 3
    save(root / "run.json", record)
    save(root / "inputs.json", inputs)
    save(root / "intake.json", gates_module().seed(inputs, digest, canonical))
    return record


_GATES = None


def gates_module():
    global _GATES
    if _GATES is None:
        spec = importlib.util.spec_from_file_location("adopt_adapt_gates", Path(__file__).with_name("gates.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _GATES = module
    return _GATES


def contract_status(record, root, live=True, complete=False):
    """Read-only checked contract status; incomplete research is valid, never silently rejected."""
    return _checked_contract(record, root, live, complete)[0]


def _checked_contract(record, root, live=True, complete=False):
    """Internal result and its operation-local read set, never a public bypass token."""
    try:
        context = _validate(record, Path(root), live)
        check_multi_recipient(record)
        contract = gates_module().check(record, Path(root), context, contained, complete=complete)
        return contract, context
    except (Invalid, KeyError, TypeError, ValueError, AttributeError, IndexError, OSError, subprocess.SubprocessError) as error:
        raise Invalid(str(error) or type(error).__name__) from error


def measurement_statement(row):
    return gates_module().measurement_statement(row)


def validate(record, root, live=True, complete=False):
    """Fail with actionable error, including on malformed producer input."""
    try:
        contract_status(record, root, live, complete)
        return []
    except (Invalid, KeyError, TypeError, ValueError, AttributeError, IndexError, OSError, subprocess.SubprocessError) as error:
        return [str(error) or type(error).__name__]


def _validate(record, root, live):
    reads = _ReadSet(root)
    require(isinstance(record, dict), "record must be an object")
    require(set(record) - {"routing", "report_format"} == {"schema_version", "request", "host", "sources", "recipients", "evidence", "claims", "items"}, "unexpected or missing record fields")
    require(type(record["schema_version"]) is int and record["schema_version"] in {1, 2, 3}, "unsupported schema_version")
    if "report_format" in record or record["schema_version"] == 3:
        require(record["schema_version"] >= 2 and record.get("report_format") == "decision-frontier-v1",
                "unsupported report format")
    strings(record, ("request",), "record")
    host = record["host"]
    strings(host, ("name", "host_prevents_freeform_final", "host_detects_violation"), "host")
    require(host.get("renderer_rejects_incomplete_record") is True, "renderer contract must be explicit")
    require(host["host_prevents_freeform_final"] == "unavailable", "this bundle does not implement host interception")
    require(host["host_detects_violation"] == "exported-report-only", "this bundle checks exported reports only")
    sources = identifiers(record["sources"], "sources")
    recipients = identifiers(record["recipients"], "recipients")
    require(sources and recipients and not (sources.keys() & recipients.keys()), "need distinct source and recipient IDs")
    subjects = {**sources, **recipients}
    for s in sources.values():
        strings(s, ("locator", "revision", "kind"), "source")
    for r in recipients.values():
        strings(r, ("profile", "revision"), "recipient")
        require(r["profile"] in known_profiles(), "unknown recipient profile")
        if r.get("snapshot") is not None:
            check_snapshot(r["snapshot"], live)
            require(r["revision"] == r["snapshot"]["id"], "recipient revision must equal snapshot identity")
    check_routing(record)
    ev = identifiers(record["evidence"], "evidence")
    executions = {}
    for e in ev.values():
        strings(e, ("subject", "revision", "path", "sha256", "origin", "captured_at", "read_scope", "limitations"), "evidence")
        require(e["subject"] in subjects and e["revision"] == subjects[e["subject"]]["revision"], "evidence subject/revision mismatch")
        data = reads.read(e["path"])
        require(type(e.get("bytes")) is int and e["bytes"] == len(data) and e["sha256"] == digest(data), "evidence byte/hash mismatch")
        require(e.get("artifact_kind", "source") in {"source", "execution"}, "unknown evidence artifact_kind")
        if e.get("artifact_kind") == "execution":
            executions[e["id"]] = {**execution_verifier()(e, root, live=live), "_read_scope": e["read_scope"]}
    claims = identifiers(record["claims"], "claims")
    for c in claims.values():
        strings(c, ("subject", "text", "kind", "status", "scope", "limitations"), "claim")
        require(c["subject"] in subjects, "claim subject missing")
        require(c["kind"] in {"source_observation", "mechanism", "recipient_opportunity", "experiment", "verified_outcome"}, "invalid claim kind")
        require(c["status"] in {"supported", "inferred", "unvalidated", "refuted", "stale"}, "invalid claim status")
        if c["status"] == "inferred":
            require(c.get("confidence") in CONFIDENCE_LABELS, "inferred claim needs confidence label")
        evidence = refs(c.get("evidence"), ev, "claim.evidence", c["status"] == "supported")
        require(all(e["subject"] == c["subject"] for e in evidence), "claim cites another subject's evidence")
        # SKILL.md §0.7 and references/evidence-vocabulary.md: the highest level actually shown for this claim.
        level = c.get("level")
        require(level in LADDER, f"claim {c['id']} needs a ladder level (claimed/present/wired/tested/observed; references/evidence-vocabulary.md); legacy claims need re-assessment, not conversion")
        if c["status"] in {"stale", "unvalidated"}:
            require(level == "claimed", f"claim {c['id']}: a {c['status']} claim stays at level claimed until it is re-checked")
        if level != "claimed":
            require(evidence and all(e["read_scope"] != "unread" for e in evidence), f"claim {c['id']}: level {level} needs read evidence of its subject at this revision; it cites none, or only unread evidence")
        if level in RUN_LEVELS:
            run = bound_execution(c, executions, f"claim {c['id']} at level {level}")
            require(run["subject"] == c["subject"], f"claim {c['id']}: its run belongs to another subject")
        if c["status"] == "supported":
            strings(c, ("review",), "supported claim")
            require(all(e["read_scope"] != "unread" for e in evidence), "supported claim cites unread evidence")
            if c["kind"] == "verified_outcome":
                receipt = bound_execution(c, executions, "supported verified_outcome")
                require(receipt["subject"] == c["subject"], "outcome execution evidence belongs to another subject")
                require(c["execution"] in c["evidence"], "verified_outcome must cite its execution evidence in claim.evidence")
                require(level in RUN_LEVELS, f"claim {c['id']}: a supported verified_outcome is TESTED or OBSERVED")
        # Opposing observations may remain; a final decision must explain their resolution.
        refs(c.get("contradictions", []), claims, "claim.contradictions", False)
    items = identifiers(record["items"], "items")
    expected = {(s, r) for s in sources for r in recipients}
    pairs = [(x.get("source"), x.get("recipient")) for x in items.values()]
    require(len(pairs) == len(set(pairs)) and set(pairs) == expected, "queue lost/duplicated a source-recipient pair")
    manifest = json.loads(reads.read("inputs.json").decode("utf-8-sig"))
    expected_schema = {"schema_version": 3} if record["schema_version"] == 3 else {}
    require({key: value for key, value in manifest.items() if key not in {"sources", "pairs"}} == expected_schema,
            "input manifest schema does not match the record")
    require([(x["id"], x["locator"]) for x in manifest["sources"]] == [(x["id"], x["locator"]) for x in sources.values()], "source manifest changed")
    require(manifest["pairs"] == [{k: x[k] for k in ("id", "source", "recipient")} for x in items.values()], "queue manifest changed")
    for item in items.values():
        state = item.get("state")
        require(state in STATES, "invalid queue state")
        transitions = item.get("transitions")
        require(isinstance(transitions, list) and transitions and transitions[0] == "QUEUED" and transitions[-1] == state, "invalid state history")
        require(all(a in STATES and isinstance(b, str) and b in STATES[a] for a, b in zip(transitions, transitions[1:])), "invalid state transition")
        if state != "READY":
            strings(item, ("reason",), "incomplete item")
            require("decision" not in item, "incomplete item cannot carry a verdict")
            require("ledger" not in item or isinstance(item["ledger"], dict), f"item {item['id']}: ledger must be an object when present")
            continue
        source = sources[item["source"]]
        recipient = recipients[item["recipient"]]
        require(source["revision"] != "unresolved" and source["kind"] != "unresolved", "READY source is unresolved")
        ledger = item.get("ledger")
        require(isinstance(ledger, dict), "READY requires a process ledger")
        primary = refs(ledger.get("primary"), ev, "ledger.primary")
        require(all(e["subject"] == source["id"] and e["read_scope"] != "unread" for e in primary), "primary evidence wrong source or unread")
        mapping = ledger.get("map")
        strings(mapping, ("provider", "content", "limitations"), "map")
        require(mapping["provider"] in {"codewiki", "deepwiki", "self-synthesized", "not-applicable"}, "map missing or incomplete; source must stay BLOCKED")
        require(gates_module().canonical_kind(source["kind"]) != "repo" or mapping["provider"] != "not-applicable", "repo requires an architecture map")
        refs(mapping.get("evidence"), ev, "map.evidence", mapping["provider"] != "not-applicable")
        cov = ledger.get("coverage")
        require(isinstance(cov, dict) and cov.get("adequate") is True, "coverage is incomplete")
        for key in ("examined", "blind_spots"):
            require(isinstance(cov.get(key), list) and (cov[key] or key == "blind_spots") and all(nonempty(x) for x in cov[key]), f"coverage.{key} missing")
        check_refutation_targets(cov.get("refutation_targets"))
        require(cov.get("total") is None or (type(cov["total"]) is int and cov["total"] >= len(cov["examined"])), "invalid coverage total")
        overlaps = refs(cov.get("overlap_claims", []), claims, "coverage.overlap_claims", False)
        require(all(c["subject"] == recipient["id"] for c in overlaps), "overlap claim belongs to another recipient or donor")
        check_subsystems(cov, ev, executions, source)
        hunt = ledger.get("salvage")
        require(isinstance(hunt, dict) and set(AXES) <= set(hunt), "all five salvage axes required")
        observations = set()
        for axis, row in hunt.items():
            require(nonempty(axis), "salvage area name must be nonempty text")
            strings(row, ("result", "note"), axis)
            observation = _check_salvage_note(axis, row["note"])
            require(observation not in observations, f"salvage.{axis}: repeated note, give an independent observation and rationale")
            observations.add(observation)
            require(row["result"] in {"found", "none", "not-applicable"}, "unknown salvage requires incomplete state")
            es = refs(row.get("evidence"), ev, axis)
            require(all(e["subject"] == source["id"] and e["read_scope"] != "unread" for e in es), "salvage evidence wrong source or unread")
        gates = ledger.get("gates")
        strings(gates, ("integrity", "policy", "paid_policy"), "gates")
        require(gates["paid_policy"] in {"preserved", "user-replaced"}, "paid policy missing")
        if gates["paid_policy"] == "user-replaced":
            strings(gates, ("authorization",), "paid policy replacement")
        require(isinstance(gates.get("flags"), list), "gate flags must be a list")
        for flag in gates["flags"]:
            strings(flag, ("code", "scope", "status", "resolution"), "flag")
            require(flag["code"] in FLAG_CODES and flag["scope"] in {"whole", "mechanism", "both"} and flag["status"] in {"unresolved", "resolved", "blocked"}, "invalid gate flag")
        legal = ledger.get("legal")
        require(isinstance(legal, dict), "READY requires ledger.legal")
        strings(legal, ("flag", "route", "advice_notice"), "legal")
        require(legal["flag"] in LEGAL_FLAGS, "invalid legal flag")
        require(legal["route"] in LEGAL_ROUTES, "invalid legal route")
        require(isinstance(legal.get("ladder_steps_tried"), list) and all(nonempty(x) for x in legal["ladder_steps_tried"]), "legal.ladder_steps_tried required")
        require(isinstance(legal.get("escalate_to_lawyer"), bool), "legal.escalate_to_lawyer must be bool")
        require(isinstance(legal.get("hard_line_hit"), bool), "legal.hard_line_hit must be bool (references/legal.md hard lines)")
        if legal["hard_line_hit"]:
            require(legal["flag"] == "RED", "hard line: a donor past a hard line is RED as a whole")
        require(isinstance(legal.get("sources"), list) and legal["sources"], "legal.sources required")
        for src in legal["sources"]:
            strings(src, ("title", "accessed"), "legal source")
            require("url" in src or "evidence" in src, "legal source needs url or captured evidence")
            if "url" in src:
                strings(src, ("url",), "legal source")
                require(HTTP_URL.fullmatch(src["url"]) is not None, "legal source url must be an http(s) URL")
            if "evidence" in src:
                cited = refs(src["evidence"], ev, "legal source.evidence")
                require(all(e["subject"] in {source["id"], recipient["id"]}
                            and e["read_scope"] != "unread"
                            and e.get("artifact_kind", "source") == "source" for e in cited),
                        "legal source evidence must be read source material for this donor/recipient pair")
            require(ISO_DATE.match(src["accessed"]) is not None, "legal source accessed must start with an ISO date (YYYY-MM-DD)")
        present_risks = check_donor_risks(ledger, source)
        source_executions = {k: v for k, v in executions.items() if v["subject"] == source["id"]}
        check_re_claims(ledger, source_executions, explicit_decompiler=record["schema_version"] == 3)
        check_hooks(ledger)
        decision = item.get("decision")
        strings(decision, ("whole_tool", "result", "summary", "confidence", "next_step"), "decision")
        require(decision["result"] in RESULTS and decision["whole_tool"] in RESULTS, "unknown disposition")
        mechanism_value = check_mechanism_value(decision)
        if decision.get("promising_check") is not None:
            require(nonempty(decision["promising_check"]) and decision["result"] == "DISCARD" and mechanism_value == 1,
                    "promising_check labels a DISCARD at mechanism value 1 only: DISCARD (promising: <check to run>)")
        support = refs(decision.get("claims"), claims, "decision.claims")
        require(all(c["status"] in {"supported", "inferred"} and c["subject"] in {source["id"], recipient["id"]} for c in support), "decision rests on unsupported/stale/wrong-scope claim")
        require(any(c["subject"] == source["id"] and c["status"] == "supported" for c in support), "decision needs supported source facts")
        if any(c.get("contradictions") for c in support):
            strings(decision, ("contradiction_resolution",), "decision")
        target_claims = refs(decision.get("recipient_claims", []), claims, "decision.recipient_claims", False)
        require(all(c["subject"] == recipient["id"] and c["status"] == "supported" for c in target_claims), "recipient decision needs supported recipient facts")
        if "OPPORTUNITY" in {decision["result"], decision["whole_tool"]}:
            require(recipient["profile"] == "unspecified", "OPPORTUNITY means no recipient; a named recipient gets ADOPT, ADAPT, ALREADY-COVERED, DISCARD or INCONCLUSIVE")
        if recipient["profile"] == "unspecified":
            require(decision["result"] in {"OPPORTUNITY", "INCONCLUSIVE", "DISCARD"} and decision.get("score") is None,
                    "unspecified recipient cannot have a target-specific result or fit; choose its profile (`init --recipient id=profile`) and record its routing row")
        live_transfer = decision["result"] in LIVE_RESULTS
        transfer_flag, _, governing_route = legal_basis(legal, decision)
        if live_transfer and transfer_flag in {"RED", "UNKNOWN"}:
            raise Invalid("legal RED/UNKNOWN blocks transfer plan")
        if live_transfer and transfer_flag == "YELLOW":
            require(decision["result"] == "ADAPT-with-prerequisite", "YELLOW legal flag requires ADAPT-with-prerequisite")
        check_build_own(legal, decision)
        if live_transfer:
            require(governing_route != "discard", "a legal route of discard cannot carry a transfer; name a clean part with its own lawful route")
            require(mechanism_value >= ADAPT_MIN_VALUE, "a transfer result needs mechanism_value >= 2; keep a lower-value clue as a promising lesson or DISCARD")
        if live_transfer or decision["result"] == "ALREADY-COVERED":
            require(target_claims and recipient.get("snapshot") is not None, "target-specific result needs live snapshot and recipient support")
            inventory = decision.get("inventory")
            require(isinstance(inventory, dict) and set(inventory) == {"implemented", "wired", "tested", "observed"}, "inventory needs four separate dimensions")
            for dimension in inventory.values():
                strings(dimension, ("state", "scope"), "inventory dimension")
                require(dimension["state"] in {"present", "absent", "unknown"}, "invalid inventory state")
            check_inventory_ladder(inventory, executions, recipient["id"])
            covered = inventory["implemented"]["state"] == "present" and inventory["wired"]["state"] == "present"
            if decision["result"] == "ALREADY-COVERED":
                require(covered, "unwired helper does not close capability gap")
                require(mechanism_value == 0, "ALREADY-COVERED means the recipient already has it WIRED: mechanism_value 0 (SKILL.md §4)")
            elif covered:
                relation = decision.get("transfer", {}).get("relation") if isinstance(decision.get("transfer"), dict) else None
                require(relation in {"replaces", "augments"}, "the recipient already has this implemented and wired: that is ALREADY-COVERED unless transfer.relation says the mechanism replaces or augments it")
        total = None
        if decision.get("score") is not None:
            s = decision["score"]
            require(isinstance(s, dict), "score must be an object or null")
            total = score(s.get("rubric"), s.get("components"), s.get("penalty"))
            require(type(s.get("total")) is int and s["total"] == total, "score total mismatch")
            strings(s, ("rationale",), "score")
            expected = rubric_for(recipient["profile"])
            require(resolve_profile(s["rubric"]) == expected,
                    f"score rubric {s['rubric']} does not match recipient {recipient['id']}: profile {recipient['profile']} scores on the {expected} rubric")
        else:
            strings(decision, ("score_reason",), "unscored decision")
        if "ADOPT" in {decision["result"], decision["whole_tool"]}:
            require(total is not None and total >= ADOPT_MIN_FIT, "whole-tool ADOPT needs a scored whole-tool fit >= 8")
            require(mechanism_value >= ADAPT_MIN_VALUE, "whole-tool ADOPT needs mechanism_value >= 2")
        decisive = list({c["id"]: c for c in [*support, *target_claims]}.values())
        check_caps(decision, decisive, mechanism_value, source["id"])
        for flag in gates["flags"]:
            if flag["code"] == "PAID-ELEMENT" and gates["paid_policy"] == "preserved":
                if flag["scope"] in {"whole", "both"}:
                    require(decision["whole_tool"] == "DISCARD", "paid whole integration must be discarded")
                if flag["scope"] in {"mechanism", "both"}:
                    require(not live_transfer, "paid mechanism cannot have a transfer plan")
            if flag["scope"] in {"whole", "both"} and flag["status"] != "resolved":
                require(decision["whole_tool"] != "ADOPT", "unresolved whole-tool gate forbids ADOPT")
            if flag["scope"] in {"mechanism", "both"} and flag["status"] != "resolved" and live_transfer:
                require(flag["code"] in {"PLATFORM-BLOCK", "SURFACE-MISMATCH", "SUPPLY-CHAIN-RISK", "NEW-DEP", "FOOTPRINT", "TOS-CONFLICT"} and decision["result"] == "ADAPT-with-prerequisite", "unresolved mechanism gate blocks transfer")
        if present_risks and live_transfer:
            require(decision["result"] == "ADAPT-with-prerequisite", "present donor risk requires ADAPT-with-prerequisite naming the fix")
        if any(r["scope"] in {"whole", "both"} for r in present_risks):
            require(decision["whole_tool"] != "ADOPT", "present donor risk forbids whole-tool ADOPT")
        if decision["result"] == "ADOPT":
            require(decision["whole_tool"] == "ADOPT", "ADOPT result must describe whole adoption")
        transfer = decision.get("transfer") if live_transfer else None
        if live_transfer:
            strings(transfer, TRANSFER_KEYS, "transfer")
            require(transfer.get("relation") in TRANSFER_RELATIONS, "transfer.relation must be new, replaces, augments or makes-usable (references/transfer.md §4)")
            require(transfer.get("seam_status") in SEAM_STATUSES, "transfer.seam_status must be governed, frozen, perimeter or ungoverned (the recipient's rules for the receiving seam)")
            verification = transfer.get("verification")
            strings(verification, ("donor_parity", "domain_correctness", "recipient_regression", "entry_integration"), "transfer.verification")
            if decision["result"] == "ADAPT-with-prerequisite":
                strings(transfer, ("prerequisite",), "transfer")
        doubt = ledger.get("doubt")
        strings(doubt, ("depth", "against", "for", "environment", "resolution"), "doubt")
        require(type(doubt.get("consequential")) is bool and type(doubt.get("decision_uncertainty")) is bool, "doubt routing inputs must be booleans")
        depth = doubt_depth(decision["result"], total, live_transfer, doubt["consequential"], doubt["decision_uncertainty"],
                            salvage_found=any(x["result"] == "found" for x in hunt.values()))
        require(doubt["depth"] == depth, f"doubt route must be {depth}")
        doubt_evidence = refs(doubt.get("evidence"), ev, "doubt.evidence")
        # Other queued donors may support a comparison; recipient facts stay local.
        require(all(e["subject"] in sources or e["subject"] == recipient["id"] for e in doubt_evidence), "doubt evidence belongs to another recipient")
        require(isinstance(doubt.get("unknowns"), list) and all(nonempty(x) for x in doubt["unknowns"]), "doubt.unknowns must be text list")
        if decision["result"] == "INCONCLUSIVE":
            require(doubt["unknowns"], "INCONCLUSIVE must name what is missing in doubt.unknowns")
        triggers = [name for name, hit in (("ADOPT", "ADOPT" in {decision["result"], decision["whole_tool"]}),
                                           ("consequential decision", doubt["consequential"]),
                                           ("high confidence", decision["confidence_level"] == "high"),
                                           ("governed, frozen or perimeter seam", bool(transfer) and transfer.get("seam_status") in REVIEWED_SEAMS)) if hit]
        check_review(ledger.get("review"), root, bool(triggers), ", ".join(triggers), reads.read)
    return {"sources": sources, "recipients": recipients, "evidence": ev, "executions": executions,
            "claims": claims, "items": items, "digest": digest, "canonical": canonical,
            "read_bytes": reads.read, "_reads": reads}


def text(value):
    # Source-controlled text cannot inject report markers/HTML/table rows.
    return html.escape(str(value)).replace("\r", " ").replace("\n", " ").replace("|", "&#124;")


def record_status(record, root, live=True):
    contract = contract_status(record, root, live)
    return _record_status(record, contract)


def _record_status(record, contract):
    ready = sum(item["state"] == "READY" for item in record["items"])
    if ready == len(record["items"]):
        scope = "ready-records"
    elif ready:
        scope = "mixed-records"
    else:
        scope = "inputs-only" if all(item["state"] == "QUEUED" for item in record["items"]) else "incomplete-records"
    return {"scope": scope, "ready_pairs": ready, "total_pairs": len(record["items"]), "pairs": [{k: item[k] for k in ("id", "source", "recipient", "state")} for item in record["items"]], "semantic_truth_certified": False, "narrative_outside_record_checked": False, "contract": contract}


def handoff(record, root, live=True, record_name="run.json"):
    """Read-only recovery projection, using the record's existing authority/IDs.

    Reject invalid evidence and mappings rather than publishing a partially checked
    success. JSON pointers identify the original fields; local paths are data, never
    fetched, executed, or turned into source-controlled Markdown links.
    """
    status = record_status(record, root, live)
    require(nonempty(record_name) and Path(record_name).name == record_name,
            "handoff record reference must be a local filename")
    contained(root, record_name)

    def reference(pointer):
        return {"path": record_name, "pointer": pointer}

    sources = {s["id"]: (i, s) for i, s in enumerate(record["sources"])}
    recipients = {r["id"]: (i, r) for i, r in enumerate(record["recipients"])}
    pairs = []
    for i, item in enumerate(record["items"]):
        si, source = sources[item["source"]]
        ri, recipient = recipients[item["recipient"]]
        pointer = f"/items/{i}"
        ready = item["state"] == "READY"
        unresolved = []
        if ready:
            ledger, decision = item["ledger"], item["decision"]
            transfer = decision.get("transfer")
            prerequisite = transfer.get("prerequisite") if isinstance(transfer, dict) else None
            if nonempty(prerequisite):
                unresolved.append({"kind": "prerequisite", "text": prerequisite,
                                   "reference": reference(pointer + "/decision/transfer/prerequisite")})
            for j, unknown in enumerate(ledger["doubt"]["unknowns"]):
                unresolved.append({"kind": "unknown", "text": unknown,
                                   "reference": reference(pointer + f"/ledger/doubt/unknowns/{j}")})
            for j, flag in enumerate(ledger["gates"]["flags"]):
                if flag["status"] != "resolved":
                    unresolved.append({"kind": "gate", "code": flag["code"], "scope": flag["scope"],
                                       "status": flag["status"], "text": flag["resolution"],
                                       "reference": reference(pointer + f"/ledger/gates/flags/{j}")})
            next_step = {"text": decision["next_step"], "basis": reference(pointer + "/decision/next_step"),
                         "authorization": "not-assessed"}
        else:
            unresolved.append({"kind": "reason", "text": item["reason"],
                               "reference": reference(pointer + "/reason")})
            next_step = {"text": "Consult the recorded reason and request scope before continuing this pair.",
                         "basis": reference(pointer + "/reason"), "authorization": "not-assessed"}
        subjects = {source["id"], recipient["id"]}
        pairs.append({
            "id": item["id"], "state": item["state"], "reference": reference(pointer),
            "source": {"id": source["id"], "locator": source["locator"], "revision": source["revision"],
                       "reference": reference(f"/sources/{si}")},
            "recipient": {"id": recipient["id"], "profile": recipient["profile"], "revision": recipient["revision"],
                          "reference": reference(f"/recipients/{ri}"),
                          "snapshot_reference": reference(f"/recipients/{ri}/snapshot") if recipient.get("snapshot") else None,
                          "snapshot_scope": recipient["snapshot"]["scope"] if recipient.get("snapshot") else "unavailable",
                          "live_checked": live and recipient.get("snapshot") is not None},
            "ledger_reference": reference(pointer + "/ledger") if isinstance(item.get("ledger"), dict) else None,
            "unresolved": unresolved, "next_step": next_step,
            "evidence": [{**{k: e[k] for k in ("id", "subject", "revision", "path", "read_scope", "limitations")},
                          "artifact_kind": e.get("artifact_kind", "source"), "reference": reference(f"/evidence/{j}")}
                         for j, e in enumerate(record["evidence"]) if e["subject"] in subjects],
            "claims": [{**{k: c[k] for k in ("id", "subject", "status", "level", "limitations")},
                        "reference": reference(f"/claims/{j}")}
                       for j, c in enumerate(record["claims"]) if c["subject"] in subjects],
        })
    return {"record": record_name, "record_sha256": digest(canonical(record)), "scope": status["scope"],
            "freshness": "live checks limited to recorded recipient snapshots; remote origins not refreshed" if live else "historical replay; present applicability not checked",
            "structure_and_bytes_checked": True, "semantic_truth_certified": False, "implementation_verified": False,
            "limitations": "READY means assessment ready to render; transfer remains a proposal. This index establishes no implementation, acceptance or permission. Claims retain recorded status, not independent semantic verification. Consult the original ledger and request scope; an empty unresolved list is not approval.",
            "resources": "unavailable; not recorded by this schema", "pairs": pairs}


def render_re_claim(claim):
    lines = [f"- RE {text(claim['id'])}: {text(claim['status'])} / {text(claim['scope'])} | method {text(claim['method'])} | {text(claim['provenance']['tool'])} {text(claim['provenance']['version'])} {text(claim['provenance']['label'])} | assertions {claim['assertions']}, negative controls {claim['negative_controls']} | {text(claim['claim'])}"]
    lines.append(f"  - Oracle: {text(claim.get('oracle_kind', 'not-run'))}; verified: {claim['verified']}; tool/artifact SHA-256: {text(claim['provenance']['sha256'])}; options: {text(claim['provenance']['options'])}")
    if claim.get("run_counts") is not None:
        counts = claim["run_counts"]
        lines.append(f"  - Runs: total {counts['total']}, skipped {counts['skipped']}, failed {counts['failed']}; skip reasons: {text('; '.join(claim.get('skip_allowlist', [])) or 'none declared')}")
    else:
        lines.append("  - Runs: not supplied; no executed pass established")
    for key in ("method_reason", "output", "baseline", "contribution", "distribution"):
        if key in claim:
            lines.append(f"  - {key}: {text(claim[key])}")
    for name, check in claim["method_checks"].items():
        lines.append(f"  - {text(name)}: {text(check['status'])} — {text(check['evidence'])}")
    if claim.get("progress") is not None:
        p = claim["progress"]
        lines.append(f"  - Progress: {p['numerator']}/{p['denominator']} {text(p['unit'])}; basis: {text(p['basis'])}; exclusions: {text('; '.join(p['exclusions']) or 'none declared')}")
    lines.append(f"  - Execution receipt: {text(claim.get('execution', 'not supplied; declared evidence only'))}")
    return "\n".join(lines)


def render_subsystems(coverage):
    if "subsystems" not in coverage:
        return ["- Subsystem coverage: not recorded; selected-file coverage only."]
    return [f"- Subsystem {text(r['id'])}: {text(r['scope'])}; mapped={text(r['mapped'])}, inspected={text(r['inspected'])}, exercised={text(r['exercised'])}; evidence: {text(', '.join(r['evidence']) or 'none')}; execution: {text(', '.join(r.get('execution', [])) or 'not supplied')}; limits: {text(r['limitations'])}" for r in coverage["subsystems"]]


REVIEW_FIELDS = ("gates", "legal", "donor_risks", "re_claims", "hooks", "doubt", "review")


def render_review_fields(ledger, fields):
    lines = []
    if "gates" in fields:
        gates = ledger["gates"]
        lines.extend([f"- Integrity: {text(gates['integrity'])}; policy: {text(gates['policy'])}", f"- Paid policy: {text(gates['paid_policy'])}; authorization: {text(gates.get('authorization', 'no replacement'))}"])
        for flag in gates["flags"]:
            lines.append(f"- GATE {text(flag['code'])}: {text(flag['status'])} ({text(flag['scope'])}) — {text(flag['resolution'])}")
    if "legal" in fields:
        legal = ledger["legal"]
        lines.extend([f"- LEGAL: {text(legal['flag'])} | route {text(legal['route'])} | escalate={legal['escalate_to_lawyer']} | ladder: {text(', '.join(legal['ladder_steps_tried']))}", f"- LEGAL notice: {text(legal['advice_notice'])}"])
        for source in legal["sources"]:
            provenance = [source["url"]] if "url" in source else []
            if "evidence" in source:
                provenance.append("captured evidence " + ", ".join(source["evidence"]))
            lines.append(f"- LEGAL source: {text(source['title'])}; {text('; '.join(provenance))}; accessed {text(source['accessed'])}")
        for key in sorted(set(legal) - {"flag", "route", "escalate_to_lawyer", "ladder_steps_tried", "advice_notice", "sources"}):
            lines.append(f"- LEGAL {text(key)}: {text(json.dumps(legal[key], ensure_ascii=False))}")
    if "donor_risks" in fields:
        lines.extend(f"- DONOR RISK {text(r['code'])}: {text(r['status'])} ({text(r['scope'])}) — {text(r['evidence'])}" for r in ledger.get("donor_risks", []))
    if "re_claims" in fields:
        lines.extend(render_re_claim(c) for c in ledger.get("re_claims", []))
    if "hooks" in fields:
        lines.extend(f"- HOOK {text(h['id'])}: sha256 {text(h['content_sha256'])} approved by {text(h['approved_by'])}" for h in ledger.get("hooks", []))
    if "doubt" in fields:
        doubt = ledger["doubt"]
        lines.extend([f"- Doubt environment: {text(doubt['environment'])}; evidence: {text(', '.join(doubt['evidence']))}", f"- Doubt ({text(doubt['depth'])}): against — {text(doubt['against'])}; upgrade — {text(doubt['for'])}; resolution — {text(doubt['resolution'])}", f"- Unknowns: {text('; '.join(doubt['unknowns']) or 'none declared')}"])
    if "review" in fields and ledger.get("review") is not None:
        review = ledger["review"]
        lines.append(f"- REVIEW: {text(review['level'])}; artifact {text(review['artifact'])} sha256 {text(review['sha256'])}; strongest disconfirming: {text(review['disconfirming'])}; checked: {'yes' if review['checked'] else 'no'}")
    return lines


def render_ladder(record, decision):
    """The evidence-ladder table of the claims a verdict rests on (references/output-template.md)."""
    rows = {c["id"]: c for c in record["claims"]}
    lines = ["", "Evidence ladder (claims this verdict rests on):", "", "| Claim | Subject | Level | Status | Evidence | Run | Claim text |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for ident in dict.fromkeys([*decision["claims"], *decision.get("recipient_claims", [])]):
        c = rows[ident]
        lines.append(f"| {text(ident)} | {text(c['subject'])} | {text(c['level'].upper())} | {text(c['status'])} | {text(', '.join(c['evidence']) or 'none')} | {text(c.get('execution', '—'))} | {text(c['text'])} |")
    return lines + [""]


def render_shared_donor(source, items, identity, common):
    """Deduplicate exact donor facts; preserve distinct per-pair coverage variants."""
    lines = ["", f"<!-- aa:donor:{source} -->", f"## Shared donor evidence — {source}", ""]
    lines.append(f"- Source: {text(identity.get('resolved_locator', identity['locator']))}@{text(identity['revision'])}")
    fields = ("primary", "map", "coverage", "salvage")
    for field in fields:
        variants = {}
        for item in items:
            value = item["ledger"][field]
            if field == "coverage":
                value = {k: v for k, v in value.items() if k != "overlap_claims"}
            key = canonical(value)
            variants.setdefault(key, {"value": value, "items": []})["items"].append(item["id"])
        for variant in variants.values():
            value = variant["value"]
            if len(variants) > 1:
                lines.append(f"- {field} scope: {', '.join(variant['items'])}")
            if field == "primary":
                lines.append(f"- Primary receipts: {text(', '.join(value))}")
            elif field == "map":
                lines.append(f"- Forest: {text(value['provider'])} — {text(value['content'])}")
                lines.append(f"- Map receipts: {text(', '.join(value['evidence']) or 'not applicable')}; limits: {text(value['limitations'])}")
            elif field == "coverage":
                lines.append(f"- Coverage: {text('; '.join(value['examined']))}; refutation targets: {text('; '.join(refutation_text(x) for x in value['refutation_targets']))}")
                lines.append(f"- Blind spots: {text('; '.join(value['blind_spots']) or 'none declared')}")
                lines.extend(render_subsystems(value))
            else:
                for axis, row in value.items():
                    lines.append(f"- {text(axis)}: {text(row['result'])} — {text(row['note'])} [{text(', '.join(row['evidence']))}] {text(row.get('reason') or '')}")
    if common:
        lines.append(f"- Exact common review for pairs {', '.join(x['id'] for x in items)}: {', '.join(common)}. Each pair below explicitly references this basis.")
        lines.extend(render_review_fields(items[0]["ledger"], common))
    return lines


def render(record, root, live=True, complete=False):
    contract = contract_status(record, root, live, complete)
    return _render_checked(record, contract)


def _frontier_lines(record):
    """Project the next pending checks from validated decisions."""
    groups = {}
    for item in record["items"]:
        if item["state"] != "READY" or not gates_module().retained_lead(item["decision"]):
            continue
        experiment = item["decision"]["experiment"]
        shared = experiment.get("shared_prerequisite")
        check = shared if shared is not None else experiment
        condition = check.get("condition") if shared is not None or experiment["state"] == "blocked" else None
        if shared is not None:
            key = (item["recipient"], "shared", shared["id"])
        else:
            # Preserve case and interior whitespace, which can change a command or fixture.
            key = (item["recipient"], "experiment", condition,
                   *(experiment[field].strip() for field in ("baseline", "test", "criterion", "reopen")))
        if record["schema_version"] == 3 and shared is None:
            key += (experiment["cluster"], experiment["flips_to"])
        if key not in groups:
            groups[key] = {"recipient": item["recipient"], "check": check, "condition": condition,
                           "shared": shared is not None, "pairs": [], "source_ids": [], "seam_evidence": set()}
        row = groups[key]
        row["pairs"].append(item["id"])
        row["source_ids"].append(item["source"])
        if record["schema_version"] == 3 and shared is None:
            row["seam_evidence"].update(experiment["seam_evidence"])

    lines = ["## Decision frontier", "",
             "Proposed checks that could change a retained lead. Each pair's full evidence and experiment follow.", ""]
    if not groups:
        return lines + ["No retained lead checks.", ""]
    # Stable ties follow the input queue. Runnable shared prerequisites precede downstream checks.
    ranked = sorted(groups.values(), key=lambda row: (row["condition"] is not None, not row["shared"], -len(row["pairs"])))
    for row in ranked:
        check = row["check"]
        label = "Shared prerequisite" if row["shared"] else "Proposed experiment"
        lines.append(f"- **{label}** for {text(row['recipient'])} ({text(', '.join(row['pairs']))})")
        if row["condition"] is not None:
            lines.append(f"  - Blocked until {text(row['condition'])}")
        if not row["shared"]:
            lines.append(f"  - Baseline: {text(check['baseline'])}")
        lines.extend([f"  - {text(check['test'])}", f"  - Success condition: {text(check['criterion'])}",
                      f"  - Reopen when: {text(check['reopen'])}"])
        if row["shared"]:
            lines.append(f"  - Recipient evidence: {text(', '.join(check['evidence']))}")
        if record["schema_version"] == 3:
            lines.append(f"  - Sources: {text(', '.join(row['source_ids']))}")
            if row["shared"]:
                lines.append("  - Passing this prerequisite opens the pair-specific experiments below.")
            else:
                lines.append(f"  - Recipient seam evidence: {text(', '.join(sorted(row['seam_evidence'])))}")
                lines.append(f"  - Possible result after review: {text(check['flips_to'])}")
    return lines + [""]


def _result_label(decision, frontier):
    if frontier and gates_module().retained_lead(decision):
        return "Retained research lead"
    return decision["result"]


def _render_checked(record, contract):
    """Internal projection; every public entry point obtains its own checked status."""
    lines = ["# Adopt / adapt", "", f"Request: {text(record['request'])}", "", "Record checks establish bytes and structure; semantic review remains necessary.", "Host free-form output prevention: unavailable.", ""]
    lines.extend([f"Coverage contract: {contract['contract']}; complete: {str(contract['complete']).lower()}; recording: {contract['recording']}.",
                  f"Retained research leads: {contract['retained_leads']} (not counted as demonstrated rejection).", ""])
    frontier = record.get("report_format") == "decision-frontier-v1"
    if frontier:
        lines.extend(_frontier_lines(record))
    if contract["outstanding"]:
        lines.extend(["**PARTIAL — coverage incomplete.**", "", "## Outstanding coverage", "", *[f"- {text(value)}" for value in contract["outstanding"]], ""])
    if contract["coverage"]:
        lines.extend(["## Source / recipient coverage", "", "| Source | Recipient | State | Unresolved coverage |", "| --- | --- | --- | --- |"])
        lines.extend(f"| {text(row['source'])} | {text(row['recipient'])} | {text(row['state'])} | {text(', '.join(row['unresolved_roles']) or 'none')} |" for row in contract["coverage"])
        lines.extend(["", "Associated artifacts:"])
        lines.extend(f"- {text(row['parent'])} → {text(row['source'] or 'not queued')}: {text(row['url'])} ({text(row['classification'])})" for row in contract["links"])
        lines.append("")
    if record.get("routing"):
        lines.extend(["## Routing", ""])
        for row in record["routing"]:
            lines.append(f"- {text(row['profile'])} ({text(row['confidence'])}{', explicit' if row['explicit'] else ''}): {text('; '.join(row['evidence']))}")
        lines.append("")
    lines.extend(["## Queue", ""])
    for item in record["items"]:
        lines.append(f"- {item['id']}: {item['source']} → {item['recipient']} — {item['state']}")
    groups = {}
    for item in record["items"]:
        if item["state"] == "READY":
            groups.setdefault(item["source"], []).append(item)
    emitted_sources = set()
    source_rows = {s["id"]: s for s in record["sources"]}
    recipient_rows = {r["id"]: r for r in record["recipients"]}
    lines.extend(["", "## Recipient snapshots", ""])
    for recipient in record["recipients"]:
        lines.append(f"- {recipient['id']}: {text(recipient['profile'])}@{text(recipient['revision'])}")
        if recipient.get("snapshot"):
            snap = recipient["snapshot"]
            lines.append(f"  - {text(snap['root'])}; HEAD {text(snap.get('head') or 'unavailable')}; selected files: {text(', '.join(snap['files']))}; limits: {text(snap['scope'])}")
    common_reviews = {source: [field for field in REVIEW_FIELDS if len(items) > 1 and all(x["ledger"].get(field) == items[0]["ledger"].get(field) for x in items)] for source, items in groups.items()}
    for item in record["items"]:
        ident = item["id"]
        if item["state"] != "READY":
            lines.extend(["", f"## {ident}: {item['state']} — no verdict", "", text(item["reason"])])
            for measurement in contract["measurements"].get(ident, []):
                lines.append(f"- Measurement ({text(measurement['status'])}): {text(json.dumps(measurement, ensure_ascii=False))}")
            continue
        ledger, decision = item["ledger"], item["decision"]
        if item["source"] not in emitted_sources:
            lines.extend(render_shared_donor(item["source"], groups[item["source"]], source_rows[item["source"]], common_reviews[item["source"]]))
            emitted_sources.add(item["source"])
        lines.extend(["", f"<!-- aa:ledger:{ident} -->", f"## PROCESS LEDGER — {ident}", "", f"Source / recipient: {item['source']} / {item['recipient']}", f"- Donor basis: shared donor evidence {item['source']} above; distinct coverage variants name their pairs.", f"- Recipient overlap claims: {text(', '.join(ledger['coverage'].get('overlap_claims', [])) or 'none')}"])
        recipient = recipient_rows[item["recipient"]]
        lines.append(f"- Recipient identity: {text(recipient['profile'])}@{text(recipient['revision'])}")
        lines.append(f"- Recipient snapshot basis: {item['recipient']} in Recipient snapshots above.")
        for key, dimension in decision.get("inventory", {}).items():
            lines.append(f"- Recipient {text(key)}: {text(dimension['state'])}; scope: {text(dimension['scope'])}")
        lines.append(f"- Recipient claims: {text(', '.join(decision.get('recipient_claims', [])) or 'none')}")
        lines.extend(render_ladder(record, decision))
        common = common_reviews[item["source"]]
        if common:
            lines.append(f"- Common review basis: {', '.join(common)} in shared donor evidence {item['source']} above applies to this pair.")
        lines.extend(render_review_fields(ledger, [field for field in REVIEW_FIELDS if field not in common]))
        heading = _result_label(decision, frontier)
        if not frontier and decision.get("promising_check"):
            heading += f" (promising: {decision['promising_check']})"
        for row in (ledger['legal'], *ledger['legal'].get('parts', [])):
            if row.get('build_own'):
                lines.append(f"Build our own: {text(row.get('id', 'whole tool'))}: {text(json.dumps(row['build_own'], ensure_ascii=False))}")
            elif row.get('build_own_blocker'):
                blocker = row['build_own_blocker']
                lines.append(f"Build our own blocked — {text(blocker['kind'])}: {text(blocker['basis'])} ({text(row.get('id', 'whole tool'))})")
        tool_label = 'DISCARD (tool only)' if decision['whole_tool'] == 'DISCARD' else decision['whole_tool']
        lines.extend(["", f"<!-- aa:verdict:{ident} -->", f"### {text(heading)}", "", text(decision["summary"]), "", f"Whole tool: {text(tool_label)}. Mechanism value: {text(decision['mechanism_value'])}/3.", f"Evidence confidence: {text(decision['confidence_level'])} — {text(decision['confidence'])}."])
        flag, part, _ = legal_basis(ledger["legal"], decision)
        if part is not None:
            lines.append(f"Legal basis for transfer: part {text(part['id'])} ({text(flag)}, {text(part['route'])}) — {text(part['part'])}; {text(part['basis'])}. Whole-tool legal flag: {text(ledger['legal']['flag'])}.")
        waived = [row for row in (ledger["legal"], *ledger["legal"].get("parts", [])) if row.get("waiver")]
        for row in waived:
            lines.append(f"Licence waiver: {text(row.get('id', 'whole tool'))} UNKNOWN licence treated as YELLOW by {text(row['waiver']['by'])} on {text(row['waiver']['date'])}: {text(row['waiver']['text'])}")
        if decision.get("score"):
            lines.append(f"Whole-tool fit: {decision['score']['total']} (range −2 to 10). {text(decision['score']['rationale'])}")
        else:
            lines.append(f"Whole-tool fit unscored: {text(decision['score_reason'])}")
        lines.append(f"Next step: {text(decision['next_step'])}")
        if decision.get("transfer"):
            lines.extend(["", "Transfer contract:"])
            for key, value in decision["transfer"].items():
                lines.append(f"- {text(key)}: {text(json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value)}")
        if record["schema_version"] >= 2:
            lines.extend(["", "Decision and experiment basis:", f"- Basis: {text(json.dumps(decision['basis'], ensure_ascii=False))}",
                          f"- Experiment (not executed): {text(json.dumps(decision['experiment'], ensure_ascii=False))}"])
            for measurement in contract["measurements"].get(ident, []):
                lines.append(f"- Measurement ({text(measurement['status'])}): {text(json.dumps(measurement, ensure_ascii=False))}")
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    if multi:
        lines.extend(["", "## Cross-recipient summary", ""])
        for source, items in multi.items():
            results = [(x["recipient"], _result_label(x["decision"], frontier)) for x in items]
            tag = "CONFLICT" if len({result for _, result in results}) > 1 else "agree"
            lines.append(f"- {source} ({tag}): " + "; ".join(f"{recipient} → {text(result)}" for recipient, result in results))
    lines.extend(["", "## Evidence index", ""])
    for e in record["evidence"]:
        lines.append(f"- {e['id']}: {text(e['subject'])}@{text(e['revision'])}; {e['bytes']} bytes; SHA-256 {e['sha256']}; `{text(e['path'])}`; read: {text(e['read_scope'])}; limits: {text(e['limitations'])}")
    lines.extend(["", "## Claim review", ""])
    for c in record["claims"]:
        lines.append(f"- {c['id']} ({c['status']}): {text(c['text'])}; support: {text(', '.join(c['evidence']))}; review: {text(c.get('review', 'not reviewed'))}; limits: {text(c['limitations'])}")
    return "\n".join(lines) + "\n"


def check_output(record, root, output, live=True, complete=False):
    expected = render(record, root, live, complete)
    return _check_rendering(output, expected)


def _check_rendering(output, expected):
    require(output.replace("\r\n", "\n") == expected, "output differs from checked rendering (order, content or completeness)")
    return True


def record_readback(record_path, index=None):
    """Explicitly attest actual saved bytes. Validation itself remains read-only."""
    record, context, intake, contract, before, target = _prepare_recording(record_path, index)
    root = target.parent
    expected = (json.dumps(intake, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _guard_checked(record, root, context)
    try:
        save(contained(root, "intake.json"), intake)
        require(contained(root, "intake.json").read_bytes() == expected, "recording readback write differs")
        _guard_checked(record, root, context, {"intake.json": expected})
    except Exception:
        _restore_owned_receipt(root, expected, before)
        raise
    return intake["recording"]


def _prepare_recording(record_path, index=None, complete=False):
    """Validate once against saved bytes, preparing but never writing a receipt."""
    record_path = Path(record_path).absolute()
    root = record_path.parent
    raw = contained(root, record_path.name).read_bytes()
    record = json.loads(raw.decode("utf-8-sig"))
    require(record.get("schema_version") in {2, 3}, "legacy records need reassessment before recording certification")
    context = _validate(record, root, True)
    check_multi_recipient(record)
    require(context["read_bytes"](record_path.name) == raw, "record changed during readback; preserving concurrent work")
    before = context["read_bytes"]("intake.json")
    intake = json.loads(before.decode("utf-8-sig"))
    receipt = {"state": "recorded", "path": record_path.name, "sha256": digest(raw), "index": None}
    if index is not None:
        path = Path(index)
        if path.is_absolute():
            require(path.resolve().is_relative_to(root.resolve()), "index receipt must stay inside the run")
            path = path.resolve().relative_to(root.resolve())
        data = context["read_bytes"](path.as_posix())
        receipt.update(state="indexed", index={"path": path.as_posix(), "sha256": digest(data)})
    intake["recording"] = receipt
    contract = gates_module().check(record, root, context, contained, intake=intake, complete=complete)
    return record, context, intake, contract, before, record_path


def _guard_checked(record, root, context, overrides=None, live=True):
    """Recheck bytes and live dependencies at publication, without reparsing ledgers."""
    context["_reads"].unchanged(overrides)
    for recipient in record["recipients"]:
        if live and recipient.get("snapshot") is not None:
            check_snapshot(recipient["snapshot"], True)
    # Receipt/log, executable, harness and input identities are all live guards.
    # This is verification only; the execution verifier never reruns a command.
    for evidence in context["evidence"].values():
        if evidence.get("artifact_kind") == "execution":
            execution_verifier()(evidence, root, live=live)


def _restore_owned_receipt(root, expected, before):
    path = contained(root, "intake.json")
    if path.is_file() and path.read_bytes() == expected:
        _save_bytes(path, before)


def _unlinked_output(path):
    path = Path(path).absolute()
    for component in (path, *path.parents):
        require(not component.is_symlink() and not (hasattr(component, "is_junction") and component.is_junction()),
                "linked report output paths are not allowed")
    return path


def _write_checked_report(record, root, context, report, output, live=True):
    """Publish only an unchanged checked snapshot, without repeating ledger parsing."""
    output = _unlinked_output(output)
    require(not output.exists(), "report output exists; use a new filename")
    data = report.encode("utf-8")
    _guard_checked(record, root, context, live=live)
    created = False
    try:
        with output.open("xb") as stream:
            created = True
            stream.write(data)
        require(_unlinked_output(output).read_bytes() == data, "report bytes changed during rendering")
        _guard_checked(record, root, context, live=live)
    except Exception:
        if created and _unlinked_output(output).is_file() and output.read_bytes() == data:
            output.unlink()
        raise
    return output


def _request_binding(session_id):
    if not session_id:
        return None, None
    spec = importlib.util.spec_from_file_location("aa_stop_hook", Path(__file__).with_name("aa_stop_hook.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    state = hook._load_state(session_id)
    if state.get("armed") and state.get("session_id") == session_id:
        return state["request_id"], state["turn_id"]
    return None, None


def verify_finalization(receipt):
    """Re-derive the status and exact report from the live run, never from log assertions."""
    root = _unlinked_output(receipt["run_dir"])
    sidecar = contained(root, "finalize-receipt.json")
    require(receipt["schema_version"] == 2 and load(sidecar) == receipt, "finalization sidecar differs")
    record_path = contained(root, receipt["record_path"])
    raw = record_path.read_bytes()
    require(digest(raw) == receipt["record_sha256"], "record changed")
    record = json.loads(raw.decode("utf-8-sig"))
    status, context = _checked_contract(record, root)
    require(status["recording"] in {"recorded", "indexed"}, "recording missing")
    intake = context["read_bytes"]("intake.json")
    require(digest(intake) == receipt["intake_sha256"] and
            json.loads(intake)["inputs_sha256"] == receipt["inputs_sha256"], "intake or inputs changed")
    require(receipt["sources"] == [s["locator"] for s in record["sources"]] and
            receipt["resolved_sources"] == [s.get("resolved_locator") or s["locator"] for s in record["sources"]],
            "receipt source list changed")
    require(receipt["complete"] is status["complete"] and
            receipt["mode"] == ("complete" if status["complete"] else "partial") and
            receipt["outstanding"] == status["outstanding"], "coverage differs")
    report = _unlinked_output(receipt["report_path"]).read_bytes()
    require(digest(report) == receipt["report_sha256"] and
            report == _render_checked(record, status).encode("utf-8"), "report changed")
    _guard_checked(record, root, context)
    require(load(sidecar) == receipt, "finalization changed during verification")
    return status


def _receipt_destinations(root, output, receipt_log, context):
    sidecar = contained(root, "finalize-receipt.json")
    log = _unlinked_output(receipt_log) if receipt_log else None
    paths = [output, sidecar] + ([log] if log else [])
    used = {(root / rel).resolve() for rel in context["_reads"].hashes}
    for path in paths:
        key = path.resolve()
        require(key not in used and not any(key in other.resolve().parents for other in paths),
                "conflicting report, receipt, log or input paths")
        require(not path.exists() or (path.is_file() and path.stat().st_nlink == 1),
                "receipt destination must be a regular, unshared file")
        used.add(key)
    previous = sidecar.read_bytes() if sidecar.exists() else None
    if previous is not None:
        prior = json.loads(previous)
        require(isinstance(prior, dict) and prior.get("run_dir") == str(root.resolve()) and
                prior.get("schema_version") in {1, 2} and prior.get("report_sha256"),
                "unrecognized existing finalize receipt")
    return sidecar, log, previous


def finalize(record_path, output, complete=False, index=None, session_id=None, turn_id=None, receipt_log=None):
    """Read back, render and check one saved snapshot; never publish externally.

    Caches stay inside this operation. Live byte guards bracket the writes, so
    cached parsing cannot certify changed inputs, captures or recipient state.
    """
    output = _unlinked_output(output)
    require(not output.exists(), "report output exists; use a new filename")
    record, context, intake, contract, before, target = _prepare_recording(record_path, index, complete)
    root = target.parent
    report = _render_checked(record, contract)
    report_bytes = report.encode("utf-8")
    receipt_bytes = (json.dumps(intake, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _guard_checked(record, root, context)
    sidecar, log_path, previous = _receipt_destinations(root, output, receipt_log, context)
    request_id, expected_turn = _request_binding(session_id)
    require(not expected_turn or not turn_id or expected_turn == turn_id, "turn ID does not match armed request")
    report_sha = digest(report_bytes)
    bound_receipt = {
        "schema_version": 2,
        "request_id": request_id,
        "intake_sha256": digest(receipt_bytes),
        "timestamp_utc": now(),
        "mode": "complete" if contract["complete"] else "partial",
        "complete": bool(contract["complete"]),
        "complete_requested": bool(complete),
        "outstanding": list(contract["outstanding"]),
        "run_dir": str(root.resolve()),
        "record_path": target.name,
        "record_sha256": intake["recording"]["sha256"],
        "inputs_sha256": intake["inputs_sha256"],
        "sources": [s["locator"] for s in record["sources"]],
        "resolved_sources": [s.get("resolved_locator") or s["locator"] for s in record["sources"]],
        "report_path": str(output),
        "report_sha256": report_sha,
        "session_id": session_id or None,
        "turn_id": turn_id or expected_turn,
    }
    bound_bytes = (json.dumps(bound_receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    created = False
    published = False
    receipt_written = False
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        _unlinked_output(output)
        # Exclusive creation also refuses a destination appearing after preparation.
        with output.open("xb") as stream:
            created = True
            stream.write(report_bytes)
        _check_rendering(output.read_text(encoding="utf-8"), report)
        _guard_checked(record, root, context)
        receipt_written = True
        save(contained(root, "intake.json"), intake)
        require(contained(root, "intake.json").read_bytes() == receipt_bytes, "recording readback write differs")
        _guard_checked(record, root, context, {"intake.json": receipt_bytes})
        require(_unlinked_output(output).read_bytes() == report_bytes, "report bytes changed during finalization")
        # The log entry is the last publish step. An orphan entry cannot pass without the exact sidecar.
        if previous is None:
            with sidecar.open("xb") as stream:
                published = True
                stream.write(bound_bytes)
        else:
            require(sidecar.read_bytes() == previous, "concurrent finalization")
            published = True
            _save_bytes(sidecar, bound_bytes)
        require(sidecar.read_bytes() == bound_bytes and output.read_bytes() == report_bytes,
                "published report or receipt changed")
        _guard_checked(record, root, context, {"intake.json": receipt_bytes})
        if log_path:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with _unlinked_output(log_path).open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(bound_receipt, ensure_ascii=False) + "\n")
    except Exception:
        # Remove/restore only exact bytes this invocation wrote. Preserve concurrent edits.
        if published and sidecar.is_file() and sidecar.read_bytes() == bound_bytes:
            if previous is None:
                sidecar.unlink()
            else:
                _save_bytes(sidecar, previous)
        if receipt_written:
            _restore_owned_receipt(root, receipt_bytes, before)
        if created and _unlinked_output(output).is_file() and output.read_bytes() == report_bytes:
            output.unlink()
        raise
    return {"recording": intake["recording"], "report": str(output), "report_sha256": report_sha,
            "receipt": bound_receipt, "contract": contract, "semantic_truth_certified": False, "external_publication": False}


def extend_run(record_path, destination, sources, reason):
    """Create a fresh, exclusive queue revision; never edit the previous run."""
    record_path = Path(record_path).absolute()
    root = record_path.parent
    destination = Path(destination).absolute()
    require(nonempty(reason) and isinstance(sources, list) and sources and all(nonempty(s) for s in sources), "queue extension needs sources and a reason")
    for path in (root, destination, *root.parents, *destination.parents):
        require(not path.is_symlink() and not (hasattr(path, "is_junction") and path.is_junction()), "queue revision paths must not be linked")
    require(not root.resolve().is_relative_to(destination.resolve()) and not destination.resolve().is_relative_to(root.resolve()), "queue revision roots must not overlap")
    require(not destination.exists(), "queue revision destination already exists; refusing overwrite")
    record = load(record_path)
    require(record.get("schema_version") in {2, 3}, "extend a structured run; legacy records require explicit reassessment")
    errors = validate(record, root)
    require(not errors, "; ".join(errors))
    inputs = load(contained(root, "inputs.json"))
    intake = load(contained(root, "intake.json"))
    require(len(sources) == len(set(sources)) and not set(sources) & {s["locator"] for s in record["sources"]}, "source already queued; retain aliases rather than duplicate identities")
    baseline = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and not (hasattr(path, "is_junction") and path.is_junction()), "linked run artifact cannot be copied")
        if path.is_file():
            baseline[path.relative_to(root).as_posix()] = digest(path.read_bytes())
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".aa-revision-", dir=destination.parent)).resolve()
    try:
        for name, sha in baseline.items():
            source_path, target = contained(root, name), stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_path, target)
            require(digest(target.read_bytes()) == sha, "source changed while copying queue revision")
        used = {r["id"] for r in record["recipients"]} | {s["id"] for s in record["sources"]}
        source_number = max([int(s["id"][1:]) for s in record["sources"] if re.fullmatch(r"s\d+", s["id"])] or [0])
        pair_number = max([int(i["id"][1:]) for i in record["items"] if re.fullmatch(r"q\d+", i["id"])] or [0])
        added_sources, added_items = [], []
        for locator in sources:
            source_number += 1
            while f"s{source_number}" in used:
                source_number += 1
            sid = f"s{source_number}"
            used.add(sid)
            row = {"id": sid, "locator": locator, "revision": "unresolved", "kind": "unresolved"}
            record["sources"].append(row)
            inputs["sources"].append(copy.deepcopy(row))
            added_sources.append(sid)
            for recipient in record["recipients"]:
                pair_number += 1
                item = {"id": f"q{pair_number}", "source": sid, "recipient": recipient["id"], "state": "QUEUED", "transitions": ["QUEUED"], "reason": "Newly discovered source; not yet researched"}
                record["items"].append(item)
                inputs["pairs"].append({k: item[k] for k in ("id", "source", "recipient")})
                added_items.append(item["id"])
            intake["artifacts"].extend(gates_module().seed({"sources": [row]}, digest, canonical)["artifacts"])
        generation = f"lineage/g{len(intake['lineage']) + 1}"
        prior = {}
        for name in (record_path.name, "inputs.json", "intake.json"):
            value = contained(root, name).read_bytes()
            target = stage / generation / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(value)
            prior[name] = {"path": f"{generation}/{name}", "sha256": digest(value)}
        intake["lineage"].append({"parent_record": prior[record_path.name], "parent_inputs": prior["inputs.json"],
                                  "parent_intake": prior["intake.json"], "added_sources": added_sources, "added_items": added_items,
                                  "reason": reason, "created_at": now()})
        intake["inputs_sha256"] = digest(canonical(inputs))
        intake["recording"] = {"state": "pending", "path": "run.json", "sha256": None, "index": None}
        save(stage / "run.json", record)
        save(stage / "inputs.json", inputs)
        save(stage / "intake.json", intake)
        errors = validate(record, stage)
        require(not errors, "; ".join(errors))
        require(all(contained(root, name).is_file() and digest(contained(root, name).read_bytes()) == sha for name, sha in baseline.items()), "previous run changed during extension; preserving it")
        require(not destination.exists(), "queue revision destination appeared during staging")
        stage.rename(destination)
        return str(destination / "run.json")
    finally:
        if stage.exists():
            require(stage.parent == destination.parent.resolve() and stage.name.startswith(".aa-revision-") and not stage.is_symlink()
                    and not (hasattr(stage, "is_junction") and stage.is_junction()), "unsafe queue staging cleanup")
            shutil.rmtree(stage)


def invalidate_lessons(data, ident):
    require(isinstance(data, dict) and isinstance(data.get("lessons"), list), "lessons file requires lessons list")
    rows = identifiers(data["lessons"], "lessons")
    require(ident in rows, "unknown lesson")
    for row in rows.values():
        refs(row.get("parents"), rows, "lesson.parents", False)
    affected = {ident}
    while True:
        expanded = affected | {i for i, row in rows.items() if set(row["parents"]) & affected}
        if expanded == affected:
            break
        affected = expanded
    for i in affected:
        rows[i]["status"] = "stale"
        rows[i]["stale_because"] = ident
    return data


# Recipient path rules are data, never bundled authority. A rules file may pin the recipient file it
# was derived from (`source.path` + LF-normalised `source.sha256_lf`); a changed, missing or unchecked
# source fails closed. Classification never grants edit authorization.
PATH_RULE_LISTS = ("governed_prefixes", "governed_exact", "measurement_dependencies",
                   "policy_prefixes", "preflight_self", "documentation_prefixes", "test_suffixes")
FAIL_CLOSED = {"stale", "missing", "unchecked"}


def relative_rule_path(value, prefix=False):
    require(isinstance(value, str) and bool(value), "path must be nonempty text")
    p = value.replace("\\", "/")
    require(not p.startswith("/") and ":" not in p and not any(ord(c) < 32 for c in p), "path must be relative")
    body = p[:-1] if prefix and p.endswith("/") else p
    require(all(part not in ("", ".", "..") for part in body.split("/")), "path must be canonical without traversal")
    require(not prefix or p.endswith("/"), "path prefix must end with /")
    return p


def load_path_rules(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate path-rule JSON key: " + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def normalized_rules(rules):
    require(isinstance(rules, dict) and {"revision", *PATH_RULE_LISTS} <= set(rules) <= {"revision", "source", "derived_from", *PATH_RULE_LISTS}, "complete explicit path rules required")
    require(nonempty(rules["revision"]), "path rules require a revision")
    normalized = {}
    for key in PATH_RULE_LISTS:
        values = rules[key]
        require(isinstance(values, list) and all(isinstance(x, str) and x for x in values), "path rule must be a text list: " + key)
        if key == "test_suffixes":
            require(all(x.startswith(".") and "/" not in x and "\\" not in x for x in values), "invalid test suffix")
            normalized[key] = tuple(values)
        else:
            normalized[key] = tuple(relative_rule_path(x, key.endswith("_prefixes")) for x in values)
    return normalized


def recipient_path_class(path, rules):
    """Classify one path under explicit rules, in the pinned preflight's attribution order."""
    normalized = normalized_rules(rules)
    p = relative_rule_path(path)
    governed = not p.endswith(normalized["test_suffixes"]) and (
        p in normalized["governed_exact"] or p.startswith(normalized["governed_prefixes"]))
    reason = None
    if governed:
        category, safe = "governed", False
    elif p.startswith(normalized["policy_prefixes"]):
        category, safe = "freeze-policy-drift", False
    elif p in normalized["preflight_self"]:
        # The recipient's guard may exempt its own files from drift reports; that is not permission to edit it.
        category, safe = "freeze-checker", False
        reason = "Edits to the freeze checker can weaken the guard itself; they need the recipient owner's explicit approval."
    elif p in normalized["measurement_dependencies"]:
        category, safe = "measurement-dependency", False
    elif p.startswith(normalized["documentation_prefixes"]):
        category, safe = "docs", True
    else:
        category, safe = "ungoverned-needs-disposition", False
    result = {"path": p, "pin": rules["revision"], "class": category, "safe_to_change": safe,
              "authorization": "not-granted; classification is a planning hint under the stated rules"}
    if reason:
        result["reason"] = reason
    return result


def check_rules_source(rules, root=None):
    """Compare the rules' pinned recipient source with the file on disk (CRLF normalised to LF)."""
    source = rules.get("source")
    if source is None:
        return {"status": "caller-attested", "warning": "Rules carry no pinned source; the caller vouches that they match the live recipient."}
    strings(source, ("path", "sha256_lf"), "rules.source")
    require(SHA256.fullmatch(source["sha256_lf"]), "rules.source.sha256_lf must be 64 lowercase hex")
    info = {"path": source["path"], "expected_sha256_lf": source["sha256_lf"]}
    if root is None:
        return {**info, "status": "unchecked", "warning": f"Rules are pinned to {source['path']}; supply --root to compare them with the live file. Results fail closed until then."}
    target = contained(Path(root), relative_rule_path(source["path"]))
    if not target.is_file():
        return {**info, "status": "missing", "warning": f"Pinned rules source {source['path']} is absent under {Path(root).resolve()}; results fail closed."}
    observed = digest(target.read_bytes().replace(b"\r\n", b"\n"))
    if observed != source["sha256_lf"]:
        return {**info, "observed_sha256_lf": observed, "status": "stale",
                "warning": f"{source['path']} differs from the file these rules were derived from; re-derive the rules from the live file. Results fail closed."}
    return {**info, "observed_sha256_lf": observed, "status": "current", "warning": ""}


def classify_paths(paths, rules, root=None):
    freshness = check_rules_source(rules, root)
    results = []
    for path in paths:
        result = recipient_path_class(path, rules)
        if freshness["status"] in FAIL_CLOSED:
            result = {**result, "pinned_class": result["class"], "class": "rules-not-current", "safe_to_change": False}
        results.append(result)
    return {"rules_revision": rules["revision"], "freshness": freshness, "results": results}


def profile_path_class(path, profile, root=None):
    """Classify under a profile's bundled dated rules; never current authority without a matching root."""
    report = classify_paths([path], load_path_rules(profile_path_rules_file(profile)), root)
    return {**report["results"][0], "freshness": report["freshness"]["status"]}


def append_outcome(record_path, item_id, result, ledger_path, receipt=None, reason=None):
    """SKILL.md §8 outcome log: append an implemented plan's acceptance-test result next to the original verdict,
    mechanism value and confidence. Write-only: it never executes anything and never reads earlier ledger lines,
    and the line is calibration data, never an input to a fresh judgment (§0.8)."""
    record_path = Path(record_path)
    record = load(record_path)
    # The recipient has changed since the assessment (that is the point), so replay the record historically.
    errors = validate(record, record_path.resolve().parent, live=False)
    require(not errors, "; ".join(errors))
    require(result in OUTCOME_RESULTS, f"outcome result must be one of {', '.join(OUTCOME_RESULTS)}")
    item = next((x for x in record["items"] if x["id"] == item_id), None)
    require(item is not None and item["state"] == "READY", f"item {item_id} is not a READY pair in this record")
    decision = item["decision"]
    require(decision["result"] in LIVE_RESULTS, f"item {item_id} is {decision['result']}: an outcome records the acceptance test of a transfer plan")
    event = {"ts": now(), "kind": "outcome", "record_sha256": digest(canonical(record)), "item": item_id, "source": item["source"],
             "recipient": item["recipient"], "result": decision["result"], "mechanism_value": decision["mechanism_value"],
             "confidence_level": decision["confidence_level"], "acceptance_test": decision["transfer"]["verification"], "outcome": result,
             "use": "calibration data for reviewing this skill; never an input to a fresh judgment (SKILL.md §0.8)"}
    if result in {"passed", "failed"}:
        require(receipt is not None, f"{result} needs --receipt: the raw acceptance-test output")
    if receipt is not None:
        receipt = Path(receipt)
        require(receipt.is_file() and not receipt.is_symlink(), "receipt must be a regular local file")
        data = receipt.read_bytes()
        event["receipt"] = {"path": str(receipt.resolve()), "sha256": digest(data), "bytes": len(data)}
    if result in {"skipped", "blocked", "not-run"}:
        require(nonempty(reason), f"{result} needs --reason")
    if reason is not None:
        require(nonempty(reason), "reason must be nonempty text")
        event["reason"] = reason
    path = Path(ledger_path)
    require(not path.is_symlink(), "outcome ledger is a link")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Append only: earlier lines are never read, so no past outcome can steer the next judgment.
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init"); p.add_argument("directory"); p.add_argument("--source", action="append", required=True)
    p.add_argument("--recipient", action="append", required=True, help="id=profile; a bare id is `unspecified` and gets no verdict until a routing row records its profile")
    p = sub.add_parser("queue-extend", help="create an exclusive fresh run revision preserving all previous IDs, states and captures")
    p.add_argument("record"); p.add_argument("destination"); p.add_argument("--source", action="append", required=True); p.add_argument("--reason", required=True)
    p = sub.add_parser("record-readback", help="record actual saved JSON/index bytes; does not fetch, execute or index externally")
    p.add_argument("record"); p.add_argument("--index")
    p = sub.add_parser("finalize", help="check saved bytes, record readback and exclusively create/check a report in one operation")
    p.add_argument("record"); p.add_argument("--output", required=True); p.add_argument("--index")
    p.add_argument("--complete", action="store_true", help="require closed coverage and every recipient pair before writing")
    p.add_argument("--session-id", help="optional host session/conversation ID bound into finalize-receipt.json")
    p.add_argument("--turn-id", help="optional host turn ID bound into finalize-receipt.json")
    p.add_argument("--receipt-log", help="optional append-only JSONL receipt log path")
    sub.add_parser("routing-index", help="print every installed profile's routing signals (read this, then only the chosen profiles)")
    p = sub.add_parser("outcome", help="append an implemented plan's acceptance-test result next to its verdict; writes only")
    p.add_argument("record"); p.add_argument("--item", required=True); p.add_argument("--result", choices=OUTCOME_RESULTS, required=True)
    p.add_argument("--receipt", help="raw acceptance-test output (required for passed/failed)"); p.add_argument("--reason"); p.add_argument("--ledger", required=True)
    p = sub.add_parser("capture"); p.add_argument("directory"); p.add_argument("file"); p.add_argument("--subject", required=True); p.add_argument("--revision", required=True)
    p = sub.add_parser("snapshot"); p.add_argument("root"); p.add_argument("--path", action="append", required=True); p.add_argument("--output", required=True)
    p = sub.add_parser("score"); p.add_argument("--rubric", choices=sorted(known_rubrics()), required=True); p.add_argument("--components", nargs=4, type=int, required=True); p.add_argument("--penalty", type=int, default=0)
    p = sub.add_parser("doubt"); p.add_argument("verdict", choices=sorted(RESULTS)); p.add_argument("--score", type=int); p.add_argument("--live", action="store_true", help="a transfer plan is proposed"); p.add_argument("--salvage-found", action="store_true", help="any salvage lens found something"); p.add_argument("--consequential", action="store_true"); p.add_argument("--uncertain", action="store_true")
    for name in ("validate", "status", "handoff", "render", "check-output", "history"):
        p = sub.add_parser(name); p.add_argument("record")
        p.add_argument("--historical", action="store_true", help="Do not check live recipient; replay only, not current decision validation")
        if name == "render": p.add_argument("--output", required=True)
        if name == "handoff": p.add_argument("--output", help="New JSON filename inside the run directory; default stdout")
        if name == "check-output": p.add_argument("output")
        if name == "history": p.add_argument("--ledger", required=True); p.add_argument("--published-report", required=True)
        if name in {"validate", "render", "check-output"}: p.add_argument("--complete", action="store_true", help="require v2 intake closure, all recipient pairs and checked durable recording")
    p = sub.add_parser("classify-path"); p.add_argument("path", nargs="+")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--rules", help="caller-owned path-rules JSON")
    group.add_argument("--profile", help="use references/profiles/<profile>-path-rules.json (a dated pin)")
    p.add_argument("--root", help="recipient root; compares the rules' pinned source file with the live file")
    p = sub.add_parser("invalidate"); p.add_argument("file"); p.add_argument("id"); p.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            init_run(args.directory, args.source, args.recipient); print("Created QUEUED run; no source evaluated.")
        elif args.command == "routing-index":
            # UTF-8 regardless of the console code page: profiles use arrows and dashes.
            sys.stdout.flush()
            sys.stdout.buffer.write(routing_index().encode("utf-8"))
            sys.stdout.buffer.flush()
        elif args.command == "queue-extend":
            print(extend_run(args.record, args.destination, args.source, args.reason))
        elif args.command == "record-readback":
            print(json.dumps(record_readback(args.record, args.index), indent=2))
        elif args.command == "finalize":
            sid = args.session_id or os.environ.get("AA_SESSION_ID") or os.environ.get("CLAUDE_SESSION_ID") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("AGY_CONVERSATION_ID")
            tid = args.turn_id or os.environ.get("AA_TURN_ID")
            rlog = args.receipt_log or os.environ.get("AA_RECEIPT_LOG")
            if not rlog and sid and (args.session_id or _request_binding(sid)[0]):
                rlog = str(Path.home() / ".agents" / "state" / "adopt-adapt-receipts.jsonl")
            print(json.dumps(finalize(args.record, args.output, args.complete, args.index, session_id=sid, turn_id=tid, receipt_log=rlog), indent=2))
        elif args.command == "outcome":
            append_outcome(args.record, args.item, args.result, args.ledger, args.receipt, args.reason)
            print("Appended outcome next to the original verdict; it is calibration data, never an input to a fresh judgment.")
        elif args.command == "capture":
            print(json.dumps(capture(args.directory, args.file, args.subject, args.revision), ensure_ascii=False, indent=2))
        elif args.command == "snapshot":
            save(args.output, snapshot(args.root, args.path)); print("Snapshot saved; scope is explicit selected files.")
        elif args.command == "score":
            print(score(args.rubric, args.components, args.penalty))
        elif args.command == "doubt":
            print(doubt_depth(args.verdict, args.score, args.live, args.consequential, args.uncertain, salvage_found=args.salvage_found))
        elif args.command == "classify-path":
            rules = load_path_rules(args.rules if args.rules else profile_path_rules_file(args.profile))
            report = classify_paths(args.path, rules, args.root)
            print(json.dumps(report, indent=2))
            if report["freshness"]["status"] in FAIL_CLOSED:
                print(f"WARNING: path rules are not current ({report['freshness']['status']}): {report['freshness']['warning']}", file=sys.stderr)
                return 1
        elif args.command == "invalidate":
            save(args.output, invalidate_lessons(load(args.file), args.id)); print("Changed lesson and descendants marked stale.")
        else:
            root = Path(args.record).resolve().parent
            record = load(args.record)
            if args.command == "handoff":
                index = handoff(record, root, not args.historical, Path(args.record).name)
                output = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
                if args.output:
                    require(Path(args.output).name == args.output, "handoff output must be a filename inside the run directory")
                    target = contained(root, args.output)
                    # Exclusive creation preserves earlier reports/indexes, including on retry.
                    with target.open("x", encoding="utf-8", newline="\n") as stream:
                        stream.write(output)
                    print(f"Wrote recovery index {target}; record remains authoritative.")
                else:
                    print(output, end="")
                return 0
            live = not args.historical
            contract, context = _checked_contract(record, root, live, getattr(args, "complete", False))
            saved = context["read_bytes"](Path(args.record).resolve().name)
            require(json.loads(saved.decode("utf-8-sig")) == record, "saved record changed during operation")
            if args.command == "validate":
                checked = [] if args.historical else [r["id"] for r in record["recipients"] if r.get("snapshot") is not None]
                unchecked = [r["id"] for r in record["recipients"] if r["id"] not in checked]
                # R3 fix: v2 reported live_recipient_checked=true even when no snapshot existed.
                _guard_checked(record, root, context, live=live)
                print(json.dumps({"valid_structure_and_bytes": True, "semantic_truth_certified": False, "live_recipient_checked": bool(checked) and not unchecked, "recipients_live_checked": checked, "recipients_not_checked": unchecked, "host_interception": False, "contract": contract}))
            elif args.command == "status":
                status = _record_status(record, contract)
                _guard_checked(record, root, context, live=live)
                print(json.dumps(status, indent=2))
            elif args.command == "render":
                output = _write_checked_report(record, root, context, _render_checked(record, contract), args.output, live)
                print(f"Rendered {Path(args.output)}. Emit its ledger before each result in the chat.")
            elif args.command == "check-output":
                _check_rendering(Path(args.output).read_text(encoding="utf-8"), _render_checked(record, contract))
                _guard_checked(record, root, context, live=live)
                print("Exported report matches checked rendering; unseen chat not checked.")
            elif args.command == "history":
                require(not args.historical, "historical replay cannot create a new live verdict event")
                _check_rendering(Path(args.published_report).read_text(encoding="utf-8"), _render_checked(record, contract))
                path = Path(args.ledger)
                require(not path.is_symlink(), "history destination is a link")
                path.parent.mkdir(parents=True, exist_ok=True)
                # Carries value and confidence so a later acceptance-test outcome can sit next to them (SKILL.md §8 outcome log).
                event = {"ts": now(), "record_sha256": digest(canonical(record)), "decisions": [{"item": x["id"], "source": x["source"], "recipient": x["recipient"], "result": x["decision"]["result"], "mechanism_value": x["decision"]["mechanism_value"], "confidence_level": x["decision"]["confidence_level"]} for x in record["items"] if x["state"] == "READY"]}
                # Deliberately append only: do not read earlier decisions into the process.
                _guard_checked(record, root, context)
                with path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(event, ensure_ascii=False) + "\n")
                _guard_checked(record, root, context)
                print("Appended audit event; command assumes the named report was actually published.")
        return 0
    except (Invalid, ValueError, KeyError, TypeError, AttributeError, IndexError, OSError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
