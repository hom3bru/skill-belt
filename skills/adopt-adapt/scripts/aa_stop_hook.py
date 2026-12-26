#!/usr/bin/env python3
"""Shared adopt-adapt completion gate hook for Claude Code, Codex, and Gemini hosts.

Arms on explicit structured adopt-adapt evaluation requests (after stripping T3 Code
context-handoff wrappers, quoted advisories, and injected mid-turn thread messages),
and asks the host to continue until a fresh, checked complete receipt covers the
request or the retry cap leaves an explicit PARTIAL result.
"""
from __future__ import annotations

import argparse
from collections import deque
import importlib.util
import secrets
import tempfile
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit, urlunsplit

MAX_RETRIES = 2

URL_RE = re.compile(r"https?://[^\s<>\[\]\"')]+", re.I)
ADVISORY_RE = re.compile(
    r"(?:UserPromptSubmit says:\s*)?(?:"
    r"\[CP Handoff Staged[^\]\n]*\]|"
    r"\[Codex guard[^\]\n]*\](?:[^\n]*?Respect safety stops\.)?|"
    r"\[COUNTER-SYSTEM[^\]\n]*\](?:[ \t]*(?:Topic has triggered|Domains:)[^\n]*?Signals: [\w, \-]+\."
    r"(?: (?:Check the served model[^\n]*?claim\.|Advisory only:[^\n]*?note it\.))?)?)", re.I,
)


def extract_active_user_message(raw: str) -> str:
    """Discard only delimited host history, preserving new text after an advisory."""
    text = (raw or "").strip()
    if text.startswith("Context handoff ("):
        boundary = list(re.finditer(r"(?m)^User message:[ \t]*\r?\n", text))
        if boundary:
            text = text[boundary[-1].end():]
        elif "[Historical " in text or "Provider context handoff." in text:
            # Delta events can arrive alone. They contain no delimited new request.
            return ""
    return ADVISORY_RE.sub(" ", text).strip()


FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.S)

INJECTED_PATTERNS = (
    re.compile(r"^\s*\[T3 Code:.*(?:agent|thread)", re.I),
    re.compile(r"^\s*(?:Delegated task|One (?:bounded|small) (?:research )?question)\b", re.I),
    re.compile(r"^\s*\[Historical (?:user|assistant)\b", re.I),
)

META_PATTERNS = (
    re.compile(r"\bhow can we make sure\b", re.I),
    re.compile(r"\baudit that answer\b", re.I),
    re.compile(r"\bsend thread\b", re.I),
    re.compile(r"\bfix (?:the )?(?:validator|hook|skill)\b", re.I),
    re.compile(r"\bupdate (?:the )?skill\b", re.I),
    re.compile(r"\bwhat version\b", re.I),
    re.compile(r"\bcommit and push\b", re.I),
)

EVAL_VERBS_RE = re.compile(
    r"\b(?:evaluate|assess|triage|mine|salvage|adopt[- /]adapt|adopt or adapt|anything useful|review these|check these)\b",
    re.I,
)
ADOPT_ADAPT_RE = re.compile(r"\badopt[- /]adapt\b", re.I)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _norm_url(url: str) -> str:
    cleaned = url.strip().rstrip(".,;!?)")
    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return cleaned.lower()
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))


def is_injected_message(text: str) -> bool:
    return any(p.search(text) for p in INJECTED_PATTERNS)


NON_SOURCE_LABEL = re.compile(r"\b(?:recipient|target|context)(?:\s+(?:repo(?:sitory)?|url))?\s*[:=]\s*<?$", re.I)
RECIPIENT_AFTER_SOURCE = re.compile(
    r"[\s,]*(?:(?:with|using)\s+adopt[- /]adapt\s+)?for\s+(?:(?:the\s+)?(?:recipient|target)\s+)?<?", re.I,
)


def extract_urls(text: str, *, sources_only: bool = False) -> list[str]:
    stripped = FENCE_RE.sub(" ", text)
    seen: list[str] = []
    previous = 0
    for match in URL_RE.finditer(stripped):
        # Classify each occurrence before deduplication. Keep ambiguous URLs as donors.
        between = stripped[previous:match.start()]
        previous = match.end()
        if sources_only and (NON_SOURCE_LABEL.search(between) or
                             (seen and RECIPIENT_AFTER_SOURCE.fullmatch(between))):
            continue
        u = _norm_url(match.group())
        if u not in seen:
            seen.append(u)
    return seen


def should_arm(active_text: str) -> tuple[bool, list[str]]:
    if not active_text or is_injected_message(active_text):
        return False, []
    urls = extract_urls(active_text)
    if not urls and re.search(r"\b(?:audit|review|explain|fix|test|update) (?:the )?adopt.adapt (?:skill|hook|validator|workflow)\b", active_text, re.I):
        return False, []
    if not urls and not re.search(r"\b(?:evaluate|assess|mine|salvage|triage|review|batch)\b", active_text, re.I):
        return False, []
    if re.search(r"\b(?:no writes?|read.only|do not write|quick call|manual only|no files?)\b", active_text, re.I):
        return False, []
    if len(urls) < 2 and (any(p.search(active_text) for p in META_PATTERNS) or
                         re.search(r"\b(?:bounded|quick|single.pair|explain (?:the )?adopt.adapt)\b", active_text, re.I)):
        return False, []
    bare = len(urls) >= 2 and not re.search(r"[a-zA-Z]", URL_RE.sub("", active_text))
    explicit = ADOPT_ADAPT_RE.search(active_text)
    batch = len(urls) >= 2 and (EVAL_VERBS_RE.search(active_text) or
                                re.search(r"\b(?:useful|worth|compare|check these)\b", active_text, re.I))
    return bool(bare or explicit or batch), extract_urls(active_text, sources_only=True)


def _safe_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _state_dir() -> Path:
    override = os.environ.get("AA_HOOK_STATE_DIR")
    if override:
        return Path(override)
    return Path.home() / ".agents" / "state" / "adopt-adapt-hook-state"


def _receipt_log_path() -> Path:
    override = os.environ.get("AA_RECEIPT_LOG")
    if override:
        return Path(override)
    return Path.home() / ".agents" / "state" / "adopt-adapt-receipts.jsonl"


def _session_id(payload: dict) -> str:
    for key in ("conversationId", "session_id", "thread_id", "conversation_id"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _prompt_text(payload: dict) -> str:
    for key in ("lastUserInput", "prompt", "user_prompt", "input"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val
    return ""


def _state_path(sid: str) -> Path:
    return _state_dir() / f"{_safe_id(sid)}.json"


def _load_state(sid: str) -> dict:
    p = _state_path(sid)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_state(sid: str, state: dict) -> None:
    p = _state_path(sid)
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=p.parent, delete=False, encoding="utf-8") as stream:
        json.dump(state, stream, ensure_ascii=False, indent=2)
    os.replace(stream.name, p)


def _parse_iso(value: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _receipt_satisfies(receipt: dict, state: dict) -> tuple[bool, str]:
    armed_dt = _parse_iso(str(state.get("armed_at_utc") or ""))
    rec_dt = _parse_iso(str(receipt.get("timestamp_utc") or ""))
    if not armed_dt or not rec_dt or rec_dt < armed_dt:
        return False, "missing or stale timestamp"
    for field in ("session_id", "turn_id", "request_id"):
        if not state.get(field) or receipt.get(field) != state[field]:
            return False, "missing or mismatched " + field
    try:
        spec = importlib.util.spec_from_file_location("aa", Path(__file__).with_name("aa.py"))
        aa = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(aa)
        status = aa.verify_finalization(receipt)
        # Redirects alone cannot cover a second requested source.
        covered = {_norm_url(u) for u in receipt["sources"]}
        missing = set(state["required_urls"]) - covered
        if missing:
            return False, f"receipt underscoped: missing {len(missing)} requested URL(s)"
        if status["complete"]:
            if receipt.get("complete_requested") is not True:
                return False, "certify complete coverage with --complete"
            return True, "complete"
        if status["outstanding"]:
            state["outstanding"] = status["outstanding"]
            return False, "PARTIAL: " + str(len(status["outstanding"])) + " outstanding checks"
    except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError):
        return False, "saved review, evidence, report or receipt no longer verifies"
    return False, "missing checked coverage"


def _find_valid_receipt(state: dict) -> tuple[bool, str]:
    log_path = _receipt_log_path()
    if not log_path.is_file():
        return False, "no finalize receipt found"
    last_reason = "no matching finalize receipt found"
    try:
        with log_path.open(encoding="utf-8") as stream:
            lines = deque(stream, maxlen=200)
    except Exception:
        return False, "unable to read receipt log"
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if not isinstance(rec, dict) or rec.get("request_id") != state.get("request_id"):
            continue
        return _receipt_satisfies(rec, state)
    return False, last_reason


def handle(host: str, event: str, payload: dict) -> dict:
    sid = _session_id(payload)
    if not sid:
        return {}
    if event == "prompt":
        if host == "gemini" and (int(payload.get("invocationNum", 0)) != 0 or payload.get("continuationActive")):
            return {}
        raw = _prompt_text(payload)
        if host == "gemini":
            # Antigravity prepends its mode even to bare link lists and T3 messages.
            raw = re.sub(r"^/plan(?:\s+|$)", "", raw, count=1)
        active = extract_active_user_message(raw)
        if (not active or is_injected_message(active) or payload.get("senderThreadId")
                or payload.get("creationSource") == "mcp" or payload.get("createdBy") == "agent"):
            return {}
        armed, urls = should_arm(active)
        existing = _load_state(sid)
        if armed:
            turn = payload.get("turn_id") or payload.get("turnId")
            if existing.get("armed") and (not turn or turn == existing.get("turn_id")):
                # A repeated model call or a steer must not reset the retry budget or shrink scope.
                urls = list(dict.fromkeys(existing["required_urls"] + urls))
                if urls == existing["required_urls"]:
                    return {}
            else:
                existing = {}
            request = secrets.token_hex(16)
            _save_state(sid, {
                "armed": True, "status": "PENDING", "host": host,
                "armed_at_utc": _now_iso(), "request_id": request,
                "turn_id": turn or request, "required_urls": urls,
                "retry_count": existing.get("retry_count", 0),
                "session_id": sid,
            })
        elif existing.get("armed") and (re.match(r"^(?:cancel|stop|never mind|nevermind)\b", active, re.I)
                or (payload.get("turn_id") and payload["turn_id"] != existing.get("turn_id"))):
            existing.update(armed=False, status="CANCELLED")
            _save_state(sid, existing)
        return {}

    if event == "stop":
        state = _load_state(sid)
        if not state.get("armed") or state.get("host") != host:
            return {}
        turn = payload.get("turn_id") or payload.get("turnId")
        if turn and turn != state.get("turn_id") and state.get("turn_id") != state.get("request_id"):
            return {}  # A delayed Stop must not consume another turn's retries or receipt.
        if host == "gemini" and payload.get("terminationReason", "NO_TOOL_CALL") != "NO_TOOL_CALL":
            state.update(armed=False, status="INTERRUPTED")
            _save_state(sid, state)
            return {}
        ok, detail = _find_valid_receipt(state)
        if ok:
            state.update(armed=False, status="COMPLETE", satisfied_by=detail, outstanding=[])
            _save_state(sid, state)
            return {}
        state["status"] = "PARTIAL"
        if not detail.startswith("PARTIAL:"):
            state["outstanding"] = [detail]
        retries = int(state.get("retry_count", 0))
        if retries >= MAX_RETRIES:
            state.update(armed=False, exhausted_retries=True)
            _save_state(sid, state)
            return {}
        state["retry_count"] = retries + 1
        _save_state(sid, state)
        msg = (
            f"[adopt-adapt gate] PARTIAL ({detail}). "
            "Use the full skill and source-specific salvage. Only with an authorized run directory, "
            f"finalize to a new report with --complete --session-id {sid}. "
            "If this is unrelated, access or writing is unavailable, or checks remain open, "
            "state PARTIAL and list remaining work. Never claim completion. "
            f"Status: {_state_path(sid)}. Retry {retries + 1}/{MAX_RETRIES}."
        )
        if host == "gemini":
            return {"decision": "continue", "reason": msg}
        return {"decision": "block", "reason": msg}

    return {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("claude", "codex", "gemini"), required=True)
    parser.add_argument("--event", choices=("prompt", "stop"), required=True)
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        sid = _session_id(payload)
        was_armed = args.event == "stop" and sid and _load_state(sid).get("armed")
        out = handle(args.host, args.event, payload)
        if was_armed and not out:
            state = _load_state(sid)
            if state.get("exhausted_retries"):
                warning = f"[adopt-adapt] PARTIAL. Completion unverified. See {_state_path(sid)}"
                if args.host == "gemini":
                    print(warning, file=sys.stderr)
                else:
                    out["systemMessage"] = warning
        sys.stdout.write(json.dumps(out, ensure_ascii=False))
        return 0
    except Exception as exc:
        # Avoid a retry loop on malformed host input. Never report success on this path.
        warning = f"[adopt-adapt] PARTIAL. Hook could not verify completion ({type(exc).__name__})."
        print(warning, file=sys.stderr)
        sys.stdout.write(json.dumps({} if args.host == "gemini" else {"systemMessage": warning}))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
