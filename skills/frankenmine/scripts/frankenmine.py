#!/usr/bin/env python3
"""Frankenmine local records: never import/execute donor code, fetch URLs or launch tools."""
from __future__ import annotations
import argparse
import ast
import collections
import hashlib
import html
import itertools
import json
import math
import os
from pathlib import Path
import platform
import re
import stat
import struct
import sys
import zlib
from urllib.parse import unquote, urlsplit

PACKAGE = Path(__file__).resolve().parents[1]
SCHEMAS = {"1.0": "schemas/run-1.0.schema.json", "1.1": "schemas/run.schema.json"}
CURRENT_SCHEMA = "1.1"
SEAM_DIMENSIONS = ("exports_consumers", "closure", "initialization", "state_transactions",
                   "resources_lifetime", "concurrency_cancellation", "errors_retries",
                   "serialization", "permissions_effects", "tests", "licensing")
SEMANTIC_DIMENSIONS = ("numeric", "null_missing", "unicode_regex", "equality_order",
                      "time_units", "errors", "async_cancellation", "ownership",
                      "memory_threads", "persistence_transactions", "abi_layout",
                      "serialization", "initialization")
# Routes that move donor behaviour into the product; pattern-only carries a lesson, defer nothing.
REUSE_ROUTES = ("dependency", "narrow-port", "ffi", "process", "rpc", "wasm", "reimplementation")
PROTOCOL_ROUTES = ("process", "rpc")
# Routes that put donor code, or an artifact built from it, into the product. A reimplementation joins
# them when it is rewritten from the donor's code (basis "code"); rebuilt from the idea alone, it does not.
CODE_ROUTES = ("dependency", "narrow-port", "ffi", "process", "rpc", "wasm")
PERMISSION_CATEGORIES = ("source-available", "proprietary")  # code reuse only with explicit permission
INDEPENDENCE_LEVELS = ("self", "fresh-context-same-model", "different-model", "human")
GROUPS = ("donors", "evidence", "supporting_evidence", "discoveries", "candidates", "tests", "receipts",
          "discovery_searches", "capability_map", "designs", "unknowns", "slices")
# 0.3.2 requirement trace (references/contracts.md, Requirement trace): neutral proof levels, lowest first, and the
# optional fields whose use switches the trace rules on.
PROOF_LEVELS = ("unit", "integration", "product-path", "observed")
REQUIREMENT_TRACE_FIELDS = ("cases", "proof", "disposition", "reason")
TEST_TRACE_FIELDS = ("requirements", "cases", "proof", "claims", "normalisation", "ordering", "repeats")
SLICE_LEVELS = ("ready", "partial", "unknown", "failed")  # least to most severe
SCAFFOLD_MARK = "TODO(scaffold)"
# Small extension map for language identity; ambiguous headers map to every plausible language.
LANGUAGE_BY_EXTENSION = {
    ".py": ("python",), ".pyi": ("python",), ".js": ("javascript",), ".mjs": ("javascript",),
    ".cjs": ("javascript",), ".jsx": ("javascript",), ".ts": ("typescript",), ".tsx": ("typescript",),
    ".mts": ("typescript",), ".cts": ("typescript",), ".rs": ("rust",), ".go": ("go",), ".java": ("java",),
    ".kt": ("kotlin",), ".kts": ("kotlin",), ".scala": ("scala",), ".c": ("c",), ".h": ("c", "c++", "objective-c"),
    ".cc": ("c++",), ".cpp": ("c++",), ".cxx": ("c++",), ".hpp": ("c++",), ".hh": ("c++",), ".cs": ("c#",),
    ".rb": ("ruby",), ".php": ("php",), ".swift": ("swift",), ".m": ("objective-c",), ".lua": ("lua",),
    ".dart": ("dart",), ".ex": ("elixir",), ".exs": ("elixir",), ".erl": ("erlang",), ".hs": ("haskell",),
    ".ml": ("ocaml",), ".clj": ("clojure",), ".zig": ("zig",), ".sh": ("shell",), ".bash": ("shell",),
    ".ps1": ("powershell",), ".sql": ("sql",)}
LANGUAGE_ALIASES = {"js": "javascript", "node": "javascript", "nodejs": "javascript", "node.js": "javascript",
                    "ts": "typescript", "py": "python", "python3": "python", "golang": "go", "cpp": "c++",
                    "cxx": "c++", "csharp": "c#", "rs": "rust", "bash": "shell", "sh": "shell", "objc": "objective-c"}
DISCOVERY_CONTENT = ("problem", "mechanism", "invariant", "assumptions", "target_need", "falsifier", "rationale")
UNRESOLVED_MESSAGE = "unresolved items remain; resolve or scope out blockers before readiness"
LIMIT = 8 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key: " + key)
        out[key] = value
    return out


def parse_json_bytes(data):
    def finite_float(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON number: " + text)
        return value
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_object, parse_float=finite_float,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON: " + x)))


def load_json(path):
    if path.stat().st_size > LIMIT:
        raise ValueError("JSON exceeds 8 MiB record limit")
    return parse_json_bytes(read_bounded(path))


def is_link(path):
    """Include Windows junctions/reparse points on Python 3.10 and later."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) &
                                            getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def read_bounded(path):
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("not a regular file: " + str(path))
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("file exceeds 8 MiB limit: " + str(path))
    return data


def inside_package(path):
    """True when the path names the package folder or anything under it, however the path is spelled.
    Windows reaches one folder through several spellings (extended-length and UNC prefixes, a trailing space or
    dot), so the nearest existing ancestors are compared as files, not as text."""
    text = str(path)
    if os.name == "nt":
        if text.startswith("\\\\?\\UNC\\"):
            text = "\\\\" + text[8:]
        elif text.startswith(("\\\\?\\", "\\\\.\\")):
            text = text[4:]
    target = Path(text).resolve()
    for ancestor in (target, *target.parents):
        try:
            if ancestor.exists() and os.path.samefile(ancestor, PACKAGE):
                return True
        except OSError:
            continue
    folded = os.path.normcase(str(target))
    package = os.path.normcase(str(PACKAGE))
    return folded == package or folded.startswith(package.rstrip(os.sep) + os.sep)


def refuse_package(path):
    if inside_package(path):
        raise ValueError("refusing to write inside the Frankenmine package root: " + str(Path(path).resolve()) +
                         "; choose an output path outside the skill folder")


def write_new(path, content):
    """Explicit caller-selected output; exclusive create prevents accidental replacement.

    Outputs never land inside this package: an installed skill folder is not a run directory."""
    path = Path(path)
    refuse_package(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def write_new_bytes(path, data):
    """Binary twin of write_new: exclusive create, never inside the package."""
    path = Path(path)
    refuse_package(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def schema_errors(value, schema, root=None, path="$", depth=0):
    """Validate ONLY the JSON Schema features used in our bundled schemas."""
    root = schema if root is None else root
    if depth > 80:
        return [path + ": nesting limit"]
    if "oneOf" in schema:
        variants = [schema_errors(value, item, root, path, depth + 1) for item in schema["oneOf"]]
        matches = sum(not errors for errors in variants)
        if matches == 1:
            return []
        # Preserve specific diagnostics (including stampable missing hashes) for legacy records.
        return min(variants, key=len) if matches == 0 else [path + ": multiple evidence variants match"]
    if "$ref" in schema:
        target = schema["$ref"]
        if not target.startswith("#/$defs/"):
            return [path + ": unsupported schema reference"]
        return schema_errors(value, root["$defs"][target.split("/")[-1]], root, path, depth + 1)
    errors = []
    if "const" in schema and value != schema["const"]:
        errors.append(path + ": const mismatch")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(path + ": invalid enum")
    types = {"object": lambda x: isinstance(x, dict),
             "array": lambda x: isinstance(x, list),
             "string": lambda x: isinstance(x, str),
             "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
             "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
             "boolean": lambda x: isinstance(x, bool),
             "null": lambda x: x is None}
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(types[name](value) for name in allowed):
            return errors + [path + ": expected " + "|".join(allowed)]
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(path + ": missing " + key)
        props = schema.get("properties", {})
        for key, child in value.items():
            if key in props:
                errors.extend(schema_errors(child, props[key], root, path + "." + key, depth + 1))
            elif schema.get("additionalProperties") is False:
                errors.append(path + ": unknown field " + key)
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(path + ": too few items")
        if schema.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in value}) != len(value):
            errors.append(path + ": duplicate items")
        for i, child in enumerate(value):
            if "items" in schema:
                errors.extend(schema_errors(child, schema["items"], root, path + "[" + str(i) + "]", depth + 1))
    elif isinstance(value, str):
        if len(value.strip()) < schema.get("minLength", 0):
            errors.append(path + ": empty string")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(path + ": pattern mismatch")
    elif isinstance(value, int) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(path + ": below minimum")
    return errors


def record_schema_errors(run):
    """Validate against the schema the record declares; 1.0 records keep their frozen contract."""
    version = run.get("schema_version") if isinstance(run, dict) else CURRENT_SCHEMA
    if not isinstance(version, str) or version not in SCHEMAS:
        return ["$.schema_version: unsupported schema_version " + json.dumps(version, ensure_ascii=False) +
                "; supported: " + ", ".join(SCHEMAS)]
    return schema_errors(run, load_json(PACKAGE / SCHEMAS[version]))


# --- readiness text rules ---------------------------------------------------------------
_MARKER = re.compile(r"^\s*(?:(?:todo|to\s+do|tbd|tba|tbc|fixme|xxx|wip|placeholder|fill[\s-]+in|not\s+yet\s+known|"
                     r"to be (?:determined|decided|confirmed))(?![\w-])|\?)", re.I)
_VAGUE_LEAD = ("unknown", "unclear", "unsure", "unspecified", "undecided", "pending", "later")
_EMPTY_WORDS = ("none", "nil", "null", "na")
_NOT_APPLICABLE = re.compile(r"^\s*(?:n\s*/\s*a|n\.\s*a\.?|not[\s_-]*applicable|na\s*:)(?![a-z])", re.I)
_NA_FORM = re.compile(r"^n/a: (?P<reason>\S.*)$", re.I | re.S)
_NONE_FORM = re.compile(r"^none\s*:\s*(?P<reason>\S.*)$", re.I | re.S)


def text_issue(value):
    """Why free text is not yet content, or None. 'n/a: <reason>' is the one not-applicable form,
    and 'none: <reason>' is the honest answer where nothing exists (no effects, no dependencies).

    Unfinished markers (TODO, To do, TBD, WIP, Not yet known, ?, FIXME...) are caught as prefixes.
    A short value (three words or fewer) led by unknown/pending/unclear, or such a word followed by
    ':', is a placeholder; an explanatory sentence that starts with one of those words is content."""
    text = value.strip()
    if _NOT_APPLICABLE.match(text):
        match = _NA_FORM.match(text)
        reason = match.group("reason").strip() if match else ""
        if len(reason) < 8 or text_issue(reason):
            return "not-applicable text must read 'n/a: <reason>' with a real reason"
        return None
    none = _NONE_FORM.match(text)
    if none:
        reason = none.group("reason").strip()
        if len(reason) < 8 or text_issue(reason):
            return "'none: <reason>' needs a real reason"
        return None
    if _MARKER.match(text):
        return "placeholder"
    words = re.findall(r"[^\W_]+", text.casefold())
    if not words or text.casefold().strip(" .!:;,-") in _EMPTY_WORDS:
        return "placeholder (write 'none: <reason>' or 'n/a: <reason>' where nothing applies)"
    if words[0] in _VAGUE_LEAD and (len(words) <= 3 or re.match(r"^\s*[^\W_]+\s*[:;]", text)):
        return "placeholder"
    return None


# Reference, enum, digest and deliberately-uncertain fields are not free-text content.
_SKIP_KEYS = frozenset((
    "id", "donor", "evidence", "discovery", "test", "acceptance", "negative_control", "components",
    "snapshot", "oracle", "raw_output", "url", "revision", "sha256", "oracle_sha256", "raw_sha256",
    "requirement", "by", "path", "need", "target_need", "limitations", "blind_spots", "retrieved",
    "status", "kind", "direction", "stage", "disposition", "route", "phase", "implementation", "purpose",
    "mode", "choice", "dimension", "question", "category", "independence", "basis", "origin", "candidates",
    "date", "pin", "artifacts", "report", "carried_from"))


def placeholder_errors(value, where, errors, skip=_SKIP_KEYS):
    if isinstance(value, dict):
        for key, child in value.items():
            if key not in skip:
                placeholder_errors(child, where + "." + key, errors, skip)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            placeholder_errors(child, where + "[" + str(index) + "]", errors, skip)
    elif isinstance(value, str):
        issue = text_issue(value)
        if issue:
            errors.append("placeholder text in " + where + ": " + issue)


def norm_key(text):
    """Ownership/touch keys compare without case, whitespace or separator differences."""
    return re.sub(r"[\s._:/\\-]+", ":", text.strip().casefold()).strip(":")


def norm_name(text):
    return " ".join(str(text).split()).casefold()


def mentions_name(body, name):
    """The name appears as itself, not inside a longer word (reviewer Ann is not named by `planning`)."""
    return bool(name) and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", body) is not None


def same_path_key(path):
    """One spelling of a record path for comparison: the host's own case rule, no `./`, one separator."""
    return os.path.normcase(os.path.normpath(path))


def derived_independent_pairs(run):
    """Selected pairs with no interaction record whose declared, non-empty touches share no key.

    The rule an explicit `independent` record must meet, applied without the record: a pair that shares
    a normalised key, or whose touches are missing or empty, still needs one."""
    selected = sorted((c for c in run["candidates"] if c["phase"] in ("selected", "design-reviewed")),
                      key=lambda c: c["id"])
    recorded = {frozenset(x["components"]) for x in run["interactions"]}
    pairs = []
    for left, right in itertools.combinations(selected, 2):
        if frozenset((left["id"], right["id"])) in recorded:
            continue
        keys = [{norm_key(k) for k in c.get("touches") or []} for c in (left, right)]
        if all(keys) and not keys[0] & keys[1]:
            pairs.append((left["id"], right["id"]))
    return pairs


_COMMIT = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")
_TAG_DIGEST = re.compile(r"^(?P<tag>[A-Za-z0-9][A-Za-z0-9._+/-]*)@sha256:[0-9a-f]{64}$")
_FLOATING = frozenset(("main", "master", "head", "latest", "trunk", "develop", "dev", "default", "stable",
                       "unpinned", "current", "tip", "release", "nightly", "edge"))


def is_real_pin(revision):
    """A full commit hash, or an immutable tag with a content digest; never a branch-like name."""
    text = revision.strip()
    if _COMMIT.match(text):
        return bool(text.strip("0"))  # an all-zero hash is a placeholder, not a commit
    match = _TAG_DIGEST.match(text)
    return bool(match) and match.group("tag").casefold() not in _FLOATING


_EXACT_VERSION = re.compile(r"^v?\d+(?:\.\d+){0,3}(?:[-+][0-9A-Za-z][0-9A-Za-z.-]*)?$")


def is_exact_pin(text):
    """A retained dependency's pin: a real revision pin, or one exact version (no ranges or tags)."""
    return is_real_pin(text) or bool(_EXACT_VERSION.match(text.strip()))


def language_key(name):
    """Compare language labels without case, version suffixes or common aliases."""
    text = re.sub(r"\s+v?\d[\d.]*$", "", str(name).strip().casefold())
    return LANGUAGE_ALIASES.get(text, text)


def scaffold_marks(value, where="$"):
    """JSON paths of every string the scaffold helper left unfilled."""
    if isinstance(value, dict):
        for key, child in value.items():
            yield from scaffold_marks(child, where + "." + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from scaffold_marks(child, where + "[" + str(index) + "]")
    elif isinstance(value, str) and value.lstrip().startswith(SCAFFOLD_MARK):
        yield where


def is_code_route(candidate):
    """True when the product keeps donor code: a code route, or a reimplementation rewritten from the code."""
    return candidate["route"] in CODE_ROUTES or (candidate["route"] == "reimplementation" and
                                                  candidate.get("basis") == "code")


def needs_of(candidate):
    need = candidate["need"]
    return [need] if isinstance(need, str) else list(need)


def local_bytes(root, relative):
    """Evidence paths are portable, confined and cannot traverse links."""
    if not relative or "\\" in relative or ":" in relative or relative.startswith("/"):
        raise ValueError("evidence path must be portable and relative: " + relative)
    parts = relative.split("/")
    if any(x in ("", ".", "..") for x in parts):
        raise ValueError("unsafe evidence path: " + relative)
    path = root.resolve()
    for part in parts:
        path = path / part
        if is_link(path):
            raise ValueError("evidence links are not followed: " + relative)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("evidence escapes run directory")
    if path.stat().st_size > LIMIT:
        raise ValueError("evidence exceeds 8 MiB limit: " + relative)
    return read_bounded(path)


def png_dimensions(data):
    """Bounded PNG integrity/geometry check for supplied 8-bit RGB/RGBA, noninterlaced frames."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("frame must contain PNG image bytes")
    offset, dimensions, compressed, ended = 8, None, bytearray(), False
    # IDAT chunks form one consecutive sequence, with an optional palette before it.
    idat_state, palette_seen = 0, False
    while offset + 12 <= len(data):
        size = struct.unpack(">I", data[offset:offset + 4])[0]
        name = data[offset + 4:offset + 8]
        if not re.fullmatch(rb"[A-Za-z]{4}", name) or name[2] & 32:
            raise ValueError("invalid PNG chunk name or reserved bit")
        end = offset + 8 + size
        if end + 4 > len(data):
            raise ValueError("truncated PNG chunk")
        content = data[offset + 8:end]
        if zlib.crc32(name + content) != struct.unpack(">I", data[end:end + 4])[0]:
            raise ValueError("PNG chunk CRC mismatch")
        if dimensions is None and name != b"IHDR":
            raise ValueError("PNG must start with IHDR")
        if name != b"IDAT" and idat_state == 1:
            idat_state = 2
        if name == b"IHDR":
            if dimensions is not None or len(content) != 13:
                raise ValueError("invalid PNG header")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", content)
            if not width or not height or depth != 8 or color not in (2, 6) or (compression, filtering, interlace) != (0, 0, 0):
                raise ValueError("PNG needs positive dimensions, 8-bit RGB/RGBA and no interlace")
            dimensions = (width, height)
            row_bytes = width * (3 if color == 2 else 4) + 1
            if row_bytes * height > LIMIT:
                raise ValueError("decoded PNG exceeds 8 MiB limit")
        elif name == b"IDAT":
            if idat_state == 2:
                raise ValueError("PNG IDAT chunks must be consecutive")
            idat_state = 1
            compressed.extend(content)
        elif name == b"PLTE":
            if palette_seen or idat_state or not 0 < size <= 768 or size % 3:
                raise ValueError("invalid PNG palette length, order or repetition")
            palette_seen = True
        elif name == b"IEND":
            if content or end + 4 != len(data):
                raise ValueError("invalid PNG end")
            ended = True
            break
        elif name[0] & 32 == 0:
            raise ValueError("unsupported critical PNG chunk")
        offset = end + 4
    if not ended or dimensions is None or not compressed:
        raise ValueError("incomplete PNG image")
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(bytes(compressed), row_bytes * height + 1)
    except zlib.error as exc:
        raise ValueError("invalid PNG image stream") from exc
    if len(pixels) != row_bytes * height or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("PNG image stream disagrees with dimensions")
    if any(pixels[i] > 4 for i in range(0, len(pixels), row_bytes)):
        raise ValueError("invalid PNG row filter")
    return dimensions


def check_video_evidence(ev, verify_file, errors):
    """Verify declared visual provenance. Extraction authenticity still requires source review."""
    label, video = ev["id"], ev["video"]
    verify_file(video["clip"]["snapshot"], video["clip"]["sha256"], label + " clip")
    parent = verify_file(video["parent_frame"]["snapshot"], video["parent_frame"]["sha256"], label + " parent frame")
    frame = verify_file(ev["snapshot"], ev["sha256"], label + " frame")
    if video["parent_frame"]["clip_sha256"] != video["clip"]["sha256"]:
        errors.append(label + ": parent frame clip hash binding mismatch")
    if video["transform"]["parent_sha256"] != video["parent_frame"]["sha256"]:
        errors.append(label + ": transform parent frame hash binding mismatch")
    t = video["timeline"]
    end = t["origin_pts"] + t["duration_pts"]
    if not t["origin_pts"] <= t["start_pts"] <= t["frame_pts"] <= t["end_pts"] <= end or t["frame_pts"] >= end:
        errors.append(label + ": invalid or out-of-range presentation timestamp interval")
    if ev["observation"] == "narration" and ev["kind"] != "claimed":
        errors.append(label + ": narration supports claimed content only")
    transform = video["transform"]
    scale = transform["scale"]
    if scale <= 0 or (isinstance(scale, float) and not math.isfinite(scale)):
        errors.append(label + ": scale must be positive and finite")
        return
    if parent is None or frame is None:
        return
    try:
        width, height = png_dimensions(parent)
        frame_width, frame_height = png_dimensions(frame)
    except ValueError as exc:
        errors.append(label + ": " + str(exc))
        return
    crop = transform["crop"]
    if crop["x"] + crop["width"] > width or crop["y"] + crop["height"] > height:
        errors.append(label + ": crop exceeds parent frame dimensions")
        return
    output_width, output_height = crop["width"], crop["height"]
    if transform["rotation"] in (90, 270):
        output_width, output_height = output_height, output_width
    if (output_width * scale, output_height * scale) != (frame_width, frame_height):
        errors.append(label + ": transformed crop dimensions disagree with frame image")


def evidence_location(ev, line_separator="–"):
    """One locator representation for the dossier and conclusion-free review packet."""
    if ev.get("type") == "video-frame":
        return (ev["path"] + " video-frame " + ev["snapshot"] + " sha256 " + ev["sha256"] +
                " observation " + ev["observation"] +
                " provenance " + json.dumps(ev["video"], ensure_ascii=False, sort_keys=True))
    return ev["path"] + " lines " + str(ev["start_line"]) + line_separator + str(ev["end_line"])


def salvage_errors(salvage, tests):
    """Check an explicit build option, never grant rights or certify clean-room separation."""
    problems = []
    if salvage.get("route") == "blocked":
        detail = salvage.get("detail", "")
        if salvage.get("blocker") not in ("patent", "terms", "trademark", "hard-line"):
            problems.append("name a patent, terms, trademark or hard-line blocker")
        if not detail or text_issue(detail) or _NA_FORM.match(detail) or _NONE_FORM.match(detail):
            problems.append("placeholder blocker detail; name the restriction and affected unit")
    else:
        if salvage.get("route") not in ("reimplementation-idea", "pattern-only"):
            problems.append("build our own route must be reimplementation-idea or pattern-only with an implementation plan")
        plan = salvage.get("implementation_plan", "")
        if not plan or text_issue(plan) or _NA_FORM.match(plan) or _NONE_FORM.match(plan):
            problems.append("implementation plan required; a pattern-only lesson alone is not build-own salvage")
        for key, purposes in (("acceptance", ("product", "adapter", "integration")),
                              ("negative_control", ("negative-control",))):
            ident = salvage.get(key, "")
            test = tests.get(ident)
            if not test:
                problems.append(key + ": unknown build-own test " + ident)
            elif test.get("purpose") not in purposes:
                problems.append(key + ": wrong build-own test purpose for " + ident)
            elif not test.get("frozen", False):
                problems.append(key + ": build-own test " + ident + " not frozen")
            elif test.get("status") in ("fail", "skipped", "blocked"):
                problems.append(key + ": build-own test " + ident + " is " + test["status"])
        if salvage.get("acceptance") == salvage.get("negative_control"):
            problems.append("acceptance and negative_control must differ")
    return problems


def licence_exclusion(rights, reason):
    # Structured restrictions cannot be bypassed by spelling or an unrelated prose reason.
    # Prose detection is conservative: a licence mention in an exclusion reason needs accounting.
    return (rights.get("status") in ("restricted", "unknown") or
            rights.get("route") == "unresolved" or rights.get("category") == "unknown" or
            bool(re.search(r"licen[cs]|copyright", reason, re.I)))


# Rights that let a part keep donor code. A part on another route then says why it stitches none.
CODE_RIGHTS = ("licensed-reuse", "permission")
# Conservative reason detection: refuse only a reason that rests on domain or purpose labels alone. A concrete
# incompatibility word lets it through, except in a reason that opens with a label for what the source is or does
# (stereotype_reason, 0.3.5): that one needs file:line evidence, or no open need / coverage by another part. Review
# still judges whether the stated incompatibility is real.
_DOMAIN_REASON = re.compile(
    r"\b(?:domains?|purposes?|unrelated|irrelevant|not\s+relevant|off[\s-]?topic|use[\s-]?cases?|"
    r"(?:different|other|another|wrong|separate)\s+(?:product|category|field|area|industry|sector|genre|niche|"
    r"application|problem|space|market|vertical)s?|"
    r"(?:intended|designed|built|meant|made|aimed|focused|specific)\s+(?:for|at|on|to))\b", re.I)
_CONCRETE_STEMS = (
    "semantic|behavio|contract|interface|invariant|assumption|algorithm|heuristic|threshold|closure|dependenc|"
    "runtime|platform|language|interpreter|compil|toolchain|version|performance|latency|throughput|speed|memory|"
    "alloc|thread|concurren|async|blocking|cost|budget|price|expens|size|footprint|bloat|maint|unmaintained|upstream|"
    "abandon|update|secur|insecur|vulnerab|trust|untrust|unsafe|sandbox|persist|transaction|format|schema|serializ|"
    r"protocol|encoding|precision|accura|numeric|overflow|float|error|exception|retry|retries|licen[cs]|copyright|"
    r"patent|trademark|obligation|permission|coupl|global|side[\s-]?effect|network|filesystem|install|binary|native|"
    r"compat|incompatib|unicode|time\s?zone|ordering|determinis|test|oracle|ownership|lifetime|initiali|privacy|"
    r"credential|browser|scal|resource|quota|requirement|non[\s-]?goal|correct|quality|fidelity|"
    # A source need not contribute: no open need, or coverage by another part, is a real reason.
    r"no\s+open\s+need|not\s+needed|unneeded|unnecessar|already\s+cover|covered\s+by|duplicat|redundan|overlap")
_CONCRETE_WORDS = "|".join(["api", "abi", "ffi", "wasm", "state", "states", "stateful", "stateless", "terms",
                            r"i/o", "gpu", "cpu", "inputs?", "outputs?", "notices?"] +
                           sorted({n for names in LANGUAGE_BY_EXTENSION.values() for n in names
                                   if n.isalpha() and len(n) >= 4}))
_CONCRETE_REASON = re.compile(r"\b(?:" + _CONCRETE_STEMS + r")|\b(?:" + _CONCRETE_WORDS + r")\b", re.I)
# 0.3.5: a label for what a source is or does is a stereotype, not a mismatch. "Cypress is a browser test framework" and
# "Radar fetches feeds, not signed archives" lost real findings in the 2026-12 speed review, and both passed the domain
# check: the first names no domain word, and concrete words such as "browser" and "test" do not rescue a label. The whole
# reason that opens with such a label passes only with file:line evidence of the mismatch, or no open need / coverage.
# Words are whitespace-free tokens joined by mandatory whitespace, so the pattern cannot backtrack exponentially. A
# word may hold inner dots (radar.fetch, v1.2) but not a sentence-final one, so "framework. Our ..." ends the clause.
_WORD = r"[\w@/+#'-]+(?:\.[\w@/+#'-]+)*"
_CLAUSE_END = (r"(?=\s*(?:[;:,!?()\[\]–—]|\.(?:\s|$)|\s-\s|$)|\s+(?:so|because|since|as|and|but|which|that|while|"
               r"whereas|thus|hence|therefore|though|although|yet)\b)")
_STEREOTYPE = re.compile(
    # "Cypress is a browser test framework", "X is a <domain> tool", "X is not a Y": an identity label.
    r"^(?:" + _WORD + r"\s+){0,4}?(?:is|are|was|were)\s+(?:not\s+)?"
    r"(?:(?:just|only|merely|mainly|mostly|primarily|basically|essentially|simply|really|purely)\s+)?"
    r"an?\s+" + _WORD + r"(?:\s+" + _WORD + r"){0,7}?" + _CLAUSE_END +
    # "Radar fetches feeds, not signed archives": a contrast label in the opening clause. Words cannot cross a
    # clause mark, so a long opening clause ("Radar fetches RSS and Atom feeds over plain HTTP, not ...") still counts.
    r"|^(?:" + _WORD + r"\s+){0,11}?" + _WORD + r"\s*,\s*not\s+" + _WORD, re.I)
# Markdown emphasis and quotes around a name, and a leading disposition ("Rejected:"), do not hide a label.
_LABEL_MARKUP = re.compile("[`\"*_“”]")
_DISPOSITION_PREFIX = re.compile(r"^[A-Za-z][\w-]*\s*:\s+")
# File:line evidence: the extension starts with a letter, so a version or ratio ("v12.3:1") is not a citation.
_FILE_LINE = re.compile(r"[\w./\\-]+\.[A-Za-z][A-Za-z0-9]{0,7}:\d+|#L\d+", re.I)
_NEED_OR_COVERAGE = re.compile(r"no\s+open\s+need|not\s+needed|unneeded|unnecessar|already\s+cover|covered\s+by|"
                               r"duplicat|redundan|overlap", re.I)
# A negation in the three words before a need or coverage phrase ("does not overlap", "unrelated to any duplicate")
# denies it, so it is not a need or coverage reason.
_NEGATION = re.compile(r"\b(?:not|no|never|any|without|nor)\b|n't\b", re.I)


def stereotype_reason(text):
    """True when a reason opens by labelling what a source is or does ('X is a Y', 'X does A, not B')."""
    flat = " ".join((text or "").replace("’", "'").replace("‘", "'").split())
    flat = _DISPOSITION_PREFIX.sub("", _LABEL_MARKUP.sub("", flat), count=1)
    return bool(_STEREOTYPE.match(flat))


def need_or_coverage(text):
    """True when a reason says, without negating it, that no open need requires the part or another part covers it."""
    flat = (text or "").replace("’", "'").replace("‘", "'")
    for match in _NEED_OR_COVERAGE.finditer(flat):
        # A negation in an earlier clause does not negate this need or coverage reason.
        clause = re.split(r"[.;:!?]", flat[:match.start()])[-1]
        if not _NEGATION.search(" ".join(clause.split()[-3:])):
            return True
    return False


SEARCH_OUTCOMES = ("results", "none", "error")
_RISK_EVIDENCE = re.compile(_FILE_LINE.pattern + r"|https?://\S+", re.I)


def donor_risk_errors(donor, candidates, errors):
    """0.3.5: the optional per-donor risk record, in adopt-adapt's donor-risk shape {code, evidence, status, scope}.
    Evidence cites file:line or a URL. A present risk forbids taking that donor as a dependency, as adopt-adapt forbids
    ADOPT; another route must carry the fix in its seam, which review judges. A missing field means not screened; an
    empty list would read as neither, so a screen lists each code it checked, absent ones included."""
    if "risks" in donor and not donor["risks"]:
        errors.append(donor["id"] + ": risks is empty; list each screened code, absent ones included, or omit risks "
                      "if the donor was not screened")
    for index, risk in enumerate(donor.get("risks", [])):
        where = donor["id"] + ": risks[" + str(index) + "] " + risk["code"]
        if not _RISK_EVIDENCE.search(risk["evidence"]):
            errors.append(where + ": evidence must cite file:line or a URL")
        if risk["status"] == "present":
            for c in candidates:
                if (c["donor"] == donor["id"] and c["phase"] in ("selected", "design-reviewed") and
                        c["route"] == "dependency"):
                    errors.append(c["id"] + ": donor " + donor["id"] + " has present risk " + risk["code"] +
                                  "; a dependency takes it as-is, so choose a route that removes the risk and "
                                  "record the fix in the seam")


def search_outcome_errors(item, sid, errors):
    """0.3.5 query ledger: every logged search says what came back. A query that found nothing or failed stays a row
    (outcome none or error), so a claimed search can be told from one that silently failed. A row written before 0.3.5
    has no outcome: it still loads and reports, and check names the field to add."""
    outcome = item.get("outcome")
    if outcome is None:
        errors.append(sid + ": record outcome (results, none or error; 0.3.5); keep a query that found nothing or "
                      "failed as its own row")
    elif outcome == "results" and not item.get("considered"):
        errors.append(sid + ": outcome results needs the sources considered; a query that found nothing is outcome "
                      "none")
    elif outcome in ("none", "error") and item.get("chosen"):
        errors.append(sid + ": outcome " + outcome + " cannot choose a source; log the query that found it as its "
                      "own row")


def declined_reason_issue(reason):
    """Why a reason for stitching no donor code, where code was lawful or previously qualified, falls short; or None."""
    text = (reason or "").strip()
    options = ("an incompatibility (semantics, closure, runtime, cost or maintenance), or that "
               "no open need requires it, or another part already covers it")
    concrete = "name the concrete reason: " + options
    if not text:
        return "state the concrete reason: " + options
    if text_issue(text) or _NA_FORM.match(text) or _NONE_FORM.match(text):
        return "placeholder reason; " + concrete
    if _DOMAIN_REASON.search(text) and not _CONCRETE_REASON.search(text):
        return "domain or purpose mismatch alone is not a reason; " + concrete
    if stereotype_reason(text) and not _FILE_LINE.search(text) and not need_or_coverage(text):
        return ("a label for what the source is or does ('X is a Y', 'X does A, not B') is a stereotype, not a "
                "reason; cite the concrete mismatch with file:line evidence, or say " +
                options.split(", or that ", 1)[1])
    return None


START_KINDS = ("anchor-donor", "product-shape", "user-journey", "scope-width")
_SHAPE_CHANGE = re.compile(r"^changes the shape because\s+(?P<reason>\S.*)$", re.I | re.S)


def slice_error(a, b, candidates, reasons, errors):
    """0.3.3: a design whose candidate parts are a subset of another's, in the same shape family, is a slice of it,
    not an alternative (references/designs.md). An undeclared family counts as shared; new: and existing: parts are
    not compared, so a design with no candidate parts is never a slice. chosen_design.slice_reason lets slices stand."""
    if "slice_reason" in reasons:
        return
    families = [x.get("shape_family") for x in (a, b)]
    if all(families) and families[0] != families[1]:
        return
    pa, pb = ({ref for ref in x["parts"] if ref in candidates} for x in (a, b))
    family = families[0] if all(families) else "not declared on both, so taken as shared"
    fix = ("; record a design that differs in mechanism, product shape or the owner of the main state" +
           ("" if all(families) else ", declare each design's shape_family if their shapes differ") +
           ", or give chosen_design.slice_reason")
    if pa and pa == pb:
        errors.append("designs " + a["id"] + " and " + b["id"] + " carry the same candidate parts in the same shape "
                      "family (" + family + ")" + fix)
        return
    for small, big, parts, other in ((a, b, pa, pb), (b, a, pb, pa)):
        if parts and parts < other:
            errors.append("design " + small["id"] + " is a slice of design " + big["id"] + ": its candidate parts are "
                          "a subset of " + big["id"] + "'s in the same shape family (" + family + ")" + fix)
            return


def design_errors(run, by, selected_ids, prior_designs, errors):
    """0.3: the capability map, and 2-3 contrasting designs converging on one (references/designs.md).

    The design rules switch on when a record carries a designs block, which `init` writes; any supplied capability
    map is checked. A record with neither keeps its 0.2.4 result, unless its prior record had designs."""
    donors, candidates = by["donors"], by["candidates"]
    designs, chosen_design = run.get("designs"), run.get("chosen_design")
    capabilities = run.get("capability_map")
    # A continuation keeps every recorded design, chosen or not, as an alternative; deleting the block is no exit.
    present = {d["id"] for d in designs or []}
    for ident in prior_designs:
        if ident not in present:
            errors.append("prior design " + ident + " was dropped; a continuation keeps every recorded design, chosen "
                          "or not, as an alternative")
    if designs is not None and not capabilities and any(d["status"] == "reviewed" for d in run["donors"]):
        errors.append("capability_map: map capabilities across the reviewed donors (similar or unique, kept or dropped "
                      "with a reason); see references/designs.md")
    names = {}
    for item in capabilities or []:
        label = "capability " + item["id"]
        providers = set()
        for p in item["providers"]:
            donor = donors.get(p["donor"])
            if donor is None:
                errors.append(label + ": provider names unknown donor " + p["donor"])
            elif donor["status"] != "reviewed":
                errors.append(label + ": provider donor " + p["donor"] + " is not reviewed; map capabilities only from "
                              "reviewed donors")
            providers.add((p["donor"], norm_name(p["unit"])))
        if item["kind"] == "similar" and len(providers) < 2:
            errors.append(label + ": kind similar needs two or more distinct providers; found " + str(len(providers)))
        elif item["kind"] == "unique" and len(providers) != 1:
            errors.append(label + ": kind unique needs exactly one provider; found " + str(len(providers)))
        name = norm_name(item["capability"])
        if name in names:
            errors.append(label + ": listed twice (same capability as " + names[name] + "); a capability keeps at most "
                          "one chosen implementation")
        names.setdefault(name, item["id"])
        placeholder_errors({k: v for k, v in item.items() if k != "reason"}, "capability_map[" + item["id"] + "]",
                           errors)
        chosen = item["chosen"]
        if chosen is None:
            # Dropping a capability needs the reason a declined code seam needs; "no open need" is one.
            issue = declined_reason_issue(item["reason"])
            if issue:
                errors.append(label + ": dropped; " + issue)
            continue
        if text_issue(item["reason"]):
            errors.append(label + ": kept without a real reason (" + text_issue(item["reason"]) + "); say why its "
                          "usefulness for the focus outweighs its bloat, or why this provider")
        part = candidates.get(chosen)
        if part is None:
            errors.append(label + ": chosen names unknown candidate " + chosen)
            continue
        if chosen not in selected_ids:
            errors.append(label + ": chosen candidate " + chosen + " is not selected")
        sources = sorted({donor for donor, _ in providers})
        if part["donor"] not in sources:
            errors.append(label + ": chosen candidate " + chosen + " comes from donor " + part["donor"] + ", not one "
                          "of its providers (" + ", ".join(sources) + ")")

    if designs is None:
        if chosen_design is not None:
            errors.append("chosen_design: needs a designs block (2-3 contrasting designs)")
        return
    if not designs:
        errors.append("designs: record 2-3 contrasting designs from different starting points (or one, with "
                      "chosen_design.one_design_reason); see references/designs.md")
    elif len(designs) > 3:
        errors.append("designs: at most three designs; converge before presenting (found " + str(len(designs)) + ")")
    reasons = chosen_design or {}
    if chosen_design is None:
        if designs:
            errors.append("chosen_design: name the recommended design (chosen_design.design and rationale)")
    else:
        placeholder_errors(chosen_design, "chosen_design", errors)
        if designs and chosen_design["design"] not in present:
            errors.append("chosen_design: names unknown design " + chosen_design["design"])
    if len(designs) == 1 and "one_design_reason" not in reasons:
        errors.append("designs: one design needs chosen_design.one_design_reason (the user asked for one, or only one "
                      "viable design)")
    scopes = {d["scope"] for d in designs}
    if len(designs) >= 2 and not ("narrow" in scopes and scopes - {"narrow"}) and "same_scope_reason" not in reasons:
        errors.append("designs: include a narrow-and-deep design and a broader one, or record "
                      "chosen_design.same_scope_reason")
    for d in designs:
        label = "design " + d["id"]
        placeholder_errors({k: v for k, v in d.items() if k not in ("parts", "shape_changes")},
                           "designs[" + d["id"] + "]", errors)
        start = d["starting_point"]
        if "donor" in start and start["donor"] not in donors:
            errors.append(label + ": starting point names unknown donor " + start["donor"])
        elif start["kind"] == "anchor-donor" and "donor" not in start:
            errors.append(label + ": an anchor-donor starting point needs donor (the donor it grows from)")
        for ref in d["parts"]:
            prefix = next((p for p in ("new:", "existing:") if ref.startswith(p)), None)
            if prefix:
                if text_issue(ref[len(prefix):] or "?"):
                    errors.append(label + ": part " + ref + " needs a name")
                continue
            part = candidates.get(ref)
            if part is None:
                errors.append(label + ": part " + ref + " names no candidate (use a candidate ID, new:<component> or "
                              "existing:<product>)")
                continue
            # Every design passes the same checks: its parts face the route and rights gates a selected part faces.
            if part["route"] == "defer":
                errors.append(label + ": part " + ref + " is on route defer; qualify it or leave it out of the design")
            donor = donors.get(part["donor"])
            if donor is not None and donor["status"] != "reviewed":
                errors.append(label + ": part " + ref + " donor " + part["donor"] + " is not reviewed")
            rights = part["rights"]
            if rights["status"] != "reviewed" or rights["route"] == "unresolved":
                errors.append(label + ": part " + ref + " rights unresolved or restricted")
            elif is_code_route(part):
                if rights["route"] not in CODE_RIGHTS:
                    errors.append(label + ": part " + ref + " route " + part["route"] + " reuses donor code; rights "
                                  "route " + rights["route"] + " does not permit it")
                elif rights.get("category") in PERMISSION_CATEGORIES and rights["route"] != "permission":
                    errors.append(label + ": part " + ref + ": " + rights["category"] + " code needs rights route "
                                  "permission")
        for change in d.get("shape_changes", []):
            match = _SHAPE_CHANGE.match(change.strip())
            if not match or text_issue(match.group("reason")):
                errors.append(label + ": a shape change must read 'changes the shape because <reason>'")
    for a, b in itertools.combinations(designs, 2):
        starts = [(x["starting_point"]["kind"], x["starting_point"].get("donor", ""),
                   norm_name(x["starting_point"]["detail"])) for x in (a, b)]
        if starts[0] == starts[1]:
            errors.append("designs " + a["id"] + " and " + b["id"] + " start from the same point (" + starts[0][0] +
                          "); diverge from different starting points")
        if set(a["parts"]) == set(b["parts"]) and norm_name(a["shape"]) == norm_name(b["shape"]):
            errors.append("designs " + a["id"] + " and " + b["id"] + " have the same parts and shape; record "
                          "genuinely different designs")
            continue
        slice_error(a, b, candidates, reasons, errors)
    chosen = next((d for d in designs if d["id"] == reasons.get("design")), None)
    if chosen is not None:
        # The chosen design is the selected collection: its candidate parts are exactly the selected candidates.
        listed = {ref for ref in chosen["parts"] if ref in candidates}
        for ref in chosen["parts"]:
            if ref in candidates and ref not in selected_ids:
                errors.append("chosen design " + chosen["id"] + ": part " + ref + " is not selected; the chosen "
                              "design's parts are the selected candidates")
        for ident in sorted(selected_ids - listed):
            errors.append("chosen design " + chosen["id"] + ": selected candidate " + ident + " is not one of its parts")


def uses_trace(run):
    """0.3.2: the trace rules apply when a record uses any 0.3.2 field. `init` writes an empty `unknowns` block, so
    every new record meets them; a record written before 0.3.2 carries none and keeps its result."""
    return ("unknowns" in run or "slices" in run or
            any(key in r for r in run["brief"]["requirements"] for key in REQUIREMENT_TRACE_FIELDS) or
            any(key in t for t in run["tests"] for key in TEST_TRACE_FIELDS))


DEAD_TEST_STATUSES = {"fail", "skipped", "blocked"}  # a test in one of these cannot be what traces a requirement


def in_scope(requirement):
    return requirement.get("disposition", "in-scope") == "in-scope"


def proving_tests(tests, ident):
    """Frozen tests that name a requirement. A negative control shows the oracle is live, not that the need holds."""
    return [t for t in tests if ident in t.get("requirements", []) and t["frozen"] and t["purpose"] != "negative-control"]


def profile_shortfall(requirement, tests):
    """The declared case kinds the tests leave uncovered, and the highest proof level they reach when it is short."""
    covered = {kind for t in tests for kind in t.get("cases", [])}
    missing = [kind for kind in requirement.get("cases", []) if kind not in covered]
    levels = [t["proof"] for t in tests if "proof" in t]
    highest = max(levels, key=PROOF_LEVELS.index) if levels else None
    short = "proof" in requirement and (highest is None or
                                        PROOF_LEVELS.index(highest) < PROOF_LEVELS.index(requirement["proof"]))
    return missing, short, highest


def profile_notes(requirement, tests):
    missing, short, _ = profile_shortfall(requirement, tests)
    return (["cases missing: " + ", ".join(missing)] if missing else []) + (
        ["proof below " + requirement["proof"]] if short else [])


def trace_errors(run, by, prior_requirements, errors):
    """0.3.2: each in-scope requirement is traced to a frozen test meeting its profile; unknowns and slices stay
    consistent; an oracle may not normalise away what it claims (references/contracts.md, Requirement trace)."""
    requirements = {r["id"]: r for r in run["brief"]["requirements"]}
    for t in run["tests"]:
        for ident in t.get("requirements", []):
            if ident not in requirements:
                errors.append(t["id"] + ": names unknown requirement " + ident)
        claims = {norm_name(c) for c in t.get("claims", [])}
        if "normalisation" in t and not claims:
            errors.append(t["id"] + ": normalisation needs claims (the fields or properties the test asserts), so the "
                          "check can see that none is normalised away")
        for item in t.get("normalisation", []):
            if norm_name(item["field"]) in claims:
                errors.append(t["id"] + ": normalisation removes claimed field " + item["field"] + "; a normalisation "
                              "may not erase what the test asserts")
    for r in run["brief"]["requirements"]:
        ident = r["id"]
        if not in_scope(r):
            if "reason" not in r:
                errors.append("requirement " + ident + ": disposition " + r["disposition"] + " needs a reason (the "
                              "requirement stays listed, never deleted)")
            continue
        tests = proving_tests(run["tests"], ident)
        if not tests:
            errors.append("requirement " + ident + ": no frozen test names it; add " + ident + " to the requirements "
                          "of a test that proves it (every in-scope requirement needs one before design readiness)")
            continue
        if all(t.get("status") in DEAD_TEST_STATUSES for t in tests):
            errors.append("requirement " + ident + ": every frozen test naming it is failed, skipped or blocked; it needs "
                          "a naming test that is planned, passing or inconclusive")
            continue
        missing, short, highest = profile_shortfall(r, tests)
        if missing:
            errors.append("requirement " + ident + ": declared case kinds not covered by the tests naming it: " +
                          ", ".join(missing))
        if short:
            errors.append("requirement " + ident + ": no test naming it reaches proof level " + r["proof"] +
                          " (highest: " + (highest or "none") + ")")
    for ident in prior_requirements:
        if ident not in requirements:
            errors.append("prior requirement " + ident + " was dropped; keep it with disposition out-of-scope or "
                          "deferred and a reason")
    for u in run.get("unknowns", []):
        label = "unknown " + u["id"]
        for ident in u["affects"]:
            if ident not in requirements:
                errors.append(label + ": affects unknown requirement " + ident)
        for key in ("question", "next_evidence", "resolution"):
            if key in u and text_issue(u[key]):
                errors.append("placeholder text in unknowns[" + u["id"] + "]." + key + ": " + text_issue(u[key]))
        if u["status"] == "resolved" and "resolution" not in u:
            errors.append(label + ": resolved needs a resolution (the evidence that settled it)")
        if u["status"] == "open" and u["blocks"]:
            errors.append(label + " is open and blocks readiness: " + u["question"] + " (next evidence: " +
                          u["next_evidence"] + ")")
    for s in run.get("slices", []):
        label = "slice " + s["id"]
        for ident in s["requirements"]:
            if ident not in requirements:
                errors.append(label + ": names unknown requirement " + ident)
        for ident in s.get("deferred", []):
            if ident not in requirements:
                errors.append(label + ": deferred names unknown requirement " + ident)
            elif ident in s["requirements"]:
                errors.append(label + ": requirement " + ident + " is both closed and deferred")
        for ident in s["tests"]:
            if ident not in by["tests"]:
                errors.append(label + ": names unknown test " + ident)
        for ident in s.get("allowed_unknowns", []):
            u = by["unknowns"].get(ident)
            if u is None:
                errors.append(label + ": allows unknown " + ident + ", which is not in unknowns")
            elif u["blocks"] and u["status"] == "open":
                errors.append(label + ": allows blocking unknown " + ident + "; a blocking unknown blocks readiness "
                              "and cannot be allowed")


def measured_impact(run, root):
    import fit
    ref = run["impact"]
    data = local_bytes(root, ref["path"])
    if digest(data) != ref["sha256"]:
        raise ValueError("measurement hash mismatch")
    record = parse_json_bytes(data)
    selected = {c["id"] for c in run["candidates"] if c["phase"] in ("selected", "design-reviewed")}
    artifacts = {a["path"]: a["sha256"] for a in run.get("artifacts", [])}
    if not artifacts or not isinstance(record, dict) or record.get("artifacts") != artifacts:
        raise ValueError("measurements must bind to current product artifacts")
    return fit.impact(record, selected)


def check(run, root):
    errors = record_schema_errors(run)
    if errors:
        return errors
    # Rules that need a 1.1 field apply to 1.1 records; a 1.0 record keeps its frozen messages.
    v11 = run["schema_version"] == "1.1"
    group = {g: run.get(g, []) for g in GROUPS}
    all_ids = [x["id"] for g in GROUPS for x in group[g]]
    if len(all_ids) != len(set(all_ids)):
        errors.append("duplicate stable IDs")
    by = {g: {x["id"]: x for x in group[g]} for g in GROUPS}
    brief = run["brief"]
    needs = {x["id"] for x in brief["requirements"]}
    if len(needs) != len(brief["requirements"]) or (not needs and brief.get("question") != "exploratory"):
        errors.append("requirements must have unique nonempty IDs")

    def refs(values, kind, label, nonempty=True, groups=None):
        if nonempty and not values:
            errors.append(label + ": no " + kind + " links")
        for ident in values:
            if not any(ident in by[g] for g in (groups or (kind,))):
                errors.append(label + ": unknown " + kind + " " + ident)

    def required_test(ident, label):
        refs([ident], "tests", label)
        test = by["tests"].get(ident)
        if test and test["status"] in ("fail", "skipped", "blocked", "inconclusive"):
            errors.append(label + ": required test is " + test["status"])
        return test

    def verify_file(path, expected, label):
        try:
            data = local_bytes(root, path)
            if digest(data) != expected:
                errors.append(label + ": hash mismatch")
            return data
        except (OSError, ValueError) as exc:
            errors.append(label + ": " + str(exc))
            return None

    if "source_review" in run:
        import source_review
        try:
            source_review.checked(run, root)
        except (OSError, ValueError, RecursionError) as exc:
            errors.append("source review: " + str(exc))
        if run["mode"] == "implementation" and "impact" not in run:
            errors.append("source-reviewed implementation needs paired impact measurements")
    if "impact" in run:
        try:
            measured_impact(run, root)
        except (OSError, ValueError, RecursionError) as exc:
            errors.append("impact: " + str(exc))
    placeholder_errors(brief, "brief", errors)
    for ev in run["evidence"]:
        refs([ev["donor"]], "donors", ev["id"])
        donor = by["donors"].get(ev["donor"])
        if donor and ev["revision"] != donor["revision"]:
            errors.append(ev["id"] + ": donor revision mismatch")
        if ev.get("type") == "video-frame":
            check_video_evidence(ev, verify_file, errors)
            placeholder_errors(ev, "evidence[" + ev["id"] + "]", errors)
            continue
        data = verify_file(ev["snapshot"], ev["sha256"], ev["id"])
        if data is not None:
            try:
                count = len(data.decode("utf-8").splitlines())
                if not 1 <= ev["start_line"] <= ev["end_line"] <= count:
                    errors.append(ev["id"] + ": invalid source line range")
            except UnicodeError:
                errors.append(ev["id"] + ": source evidence must be UTF-8 text")
        placeholder_errors(ev, "evidence[" + ev["id"] + "]", errors)
        # Claim strength is supplied by the author. Hash/line checks cannot prove
        # either wiring or an observation; the independent review must inspect it.

    for item in group["supporting_evidence"]:
        # Weaker than source snapshots: documentation, observation, images and derived graphs.
        sid, kind, data, donor = item["id"], item["kind"], None, None
        if "donor" in item:
            refs([item["donor"]], "donors", sid)
            donor = by["donors"].get(item["donor"])
        if "snapshot" in item:
            if "sha256" not in item:
                errors.append(sid + ": snapshot needs sha256")
            else:
                data = verify_file(item["snapshot"], item["sha256"], sid)
        elif kind in ("screenshot", "static-graph", "license-scan"):
            errors.append(sid + ": " + kind + " evidence needs a local snapshot and sha256")
        if kind == "license-scan":
            # Scanner output is accepted as data; the helper never installs or runs a scanner.
            for field in ("tool", "tool_version"):
                if not item.get(field) or text_issue(item[field]):
                    errors.append(sid + ": license-scan evidence needs " + field + " (the scanner and its version)")
            if donor is not None and "revision" in item and item["revision"] != donor["revision"]:
                errors.append(sid + ": license-scan revision must equal the donor revision")
        if "url" in item:
            parsed = urlsplit(item["url"])
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                errors.append(sid + ": url must be absolute http(s)")
        if kind in ("documentation", "product-observation") and not ("url" in item and "retrieved" in item):
            errors.append(sid + ": " + kind + " evidence needs url and retrieved date")
        if kind == "screenshot" and "retrieved" not in item:
            errors.append(sid + ": screenshot evidence needs a retrieved date")
        if kind == "static-graph":
            if donor is None:
                errors.append(sid + ": static-graph evidence must name its donor")
            elif item.get("revision") != donor["revision"]:
                errors.append(sid + ": static-graph revision field must equal the donor revision")
            if data is not None:
                try:
                    graph = parse_json_bytes(data)
                except (ValueError, UnicodeError):
                    graph = None
                    errors.append(sid + ": static graph is not valid JSON")
                if graph is not None and (not isinstance(graph, dict) or graph.get("revision") != item.get("revision")):
                    errors.append(sid + ": graph revision does not match the recorded donor revision")
        placeholder_errors(item, "supporting_evidence[" + sid + "]", errors)

    for d in run["donors"]:
        if d["status"] == "queued":
            errors.append(d["id"] + ": donor still queued")
        placeholder_errors(d, "donors[" + d["id"] + "]", errors)
        donor_risk_errors(d, run["candidates"], errors)
        if d["status"] == "reviewed":
            mine = [x for x in run["discoveries"] if x["donor"] == d["id"]]
            if {x["direction"] for x in mine} != {"target-led", "donor-led"}:
                errors.append(d["id"] + ": dual discovery missing")
            if not any(e["donor"] == d["id"] for e in run["evidence"]):
                errors.append(d["id"] + ": reviewed without evidence")
            for donor_led in (x for x in mine if x["direction"] == "donor-led"):
                for target_led in (x for x in mine if x["direction"] == "target-led"):
                    if all(norm_name(donor_led[k]) == norm_name(target_led[k]) for k in DISCOVERY_CONTENT):
                        errors.append(d["id"] + ": donor-led discovery " + donor_led["id"] + " duplicates target-led " +
                                      target_led["id"] + "; record a genuinely donor-led lesson (or a bounded no-gain search)")
    for clue in run["discoveries"]:
        refs([clue["donor"]], "donors", clue["id"])
        refs(clue["evidence"], "evidence", clue["id"])
        if not any(by["evidence"].get(e, {}).get("donor") == clue["donor"] for e in clue["evidence"]):
            errors.append(clue["id"] + ": discovery lacks matching donor evidence")
        if clue["target_need"] not in needs and not clue["target_need"].startswith("hypothesis:"):
            errors.append(clue["id"] + ": unknown target need/hypothesis")
        placeholder_errors(clue, "discoveries[" + clue["id"] + "]", errors)
    for item in group["discovery_searches"]:
        sid = "discovery_searches[" + item["id"] + "]"
        # The outcome word "none" is a value, not a placeholder.
        placeholder_errors({k: v for k, v in item.items() if k != "outcome"}, sid, errors)
        search_outcome_errors(item, sid, errors)
    marks = list(scaffold_marks(run))
    if marks:
        errors.append("scaffold placeholders remain (" + str(len(marks)) + " values, first at " + marks[0] +
                      "); fill or remove every " + SCAFFOLD_MARK + " value")

    # Seam ledger: every code seam the prior revision recorded stays accounted for in this one. A rejected or
    # deferred seam stays in the record, so checking each revision against the one before carries the whole ledger.
    prior_seams, prior_ids, carried, prior_designs = {}, set(), collections.defaultdict(list), []
    prior_requirements, prior_traced = [], False
    if "prior_record" in run:
        data = verify_file(run["prior_record"]["path"], run["prior_record"]["sha256"], "prior_record")
        prior = None
        if data is not None:
            try:
                prior = parse_json_bytes(data)
                shape = record_schema_errors(prior) if isinstance(prior, dict) else ["$: not a JSON object"]
            except (ValueError, UnicodeError) as exc:
                shape = [str(exc)]
            if shape:
                errors.append("prior_record: not a valid run record (" + shape[0] + ")")
                prior = None
        if prior is not None:
            old = prior.get("source_review", {}).get("findings", [])
            current = {x["id"]: x for x in run.get("source_review", {}).get("findings", [])}
            for finding in old:
                if current.get(finding["id"], {}).get("mechanism") != finding["mechanism"]:
                    errors.append("dropped or changed prior mechanism " + finding["id"])
            prior_ids = {p["id"] for p in prior["candidates"]}
            prior_seams = {p["id"]: p for p in prior["candidates"] if is_code_route(p)}
            prior_designs = [d["id"] for d in prior.get("designs", [])]
            prior_requirements = [r["id"] for r in prior["brief"]["requirements"]]
            prior_traced = uses_trace(prior)
            # 0.3.5: the query ledger is append-only across revisions, failed and empty queries included.
            # A kept row keeps what it logged: a prior row with an outcome keeps that outcome, and every prior row keeps
            # its source, query and date, so a failed query cannot be rewritten into a successful one. A row written
            # before 0.3.5 may gain its outcome.
            current_searches = {s["id"]: s for s in group["discovery_searches"]}
            for s in prior.get("discovery_searches", []):
                now = current_searches.get(s["id"])
                if now is None:
                    errors.append("discovery search " + s["id"] + " from prior_record was dropped; keep every logged "
                                  "query, including ones that found nothing or failed")
                    continue
                fields = ("outcome", "source", "query", "date") if "outcome" in s else ("source", "query", "date")
                changed = [f for f in fields if now.get(f) != s.get(f)]
                if changed:
                    errors.append("discovery search " + s["id"] + " from prior_record changed its " +
                                  ", ".join(changed) + "; a logged query keeps what it logged, so log a rerun as "
                                  "a new row")
    for c in run["candidates"]:
        for pid in prior_seams:
            if pid in (c["id"], c.get("carried_from")):
                carried[c["id"]].append(pid)

    selected = [c for c in run["candidates"] if c["phase"] in ("selected", "design-reviewed")]
    selected_ids = {c["id"] for c in selected}
    if run["unresolved"]:
        errors.append(UNRESOLVED_MESSAGE)
    owned = {}
    for index, entry in enumerate(run["ownership"]):
        key = norm_key(entry["key"])
        if key in owned:
            errors.append("ownership conflict: multiple entries for one state/policy/interface (" + entry["key"].strip() + ")")
        owned.setdefault(key, entry)
        placeholder_errors(entry, "ownership[" + str(index) + "]", errors)
    owners = {norm_name(x["owner"]) for x in run["ownership"]}
    for c in run["candidates"]:
        cid = c["id"]
        refs([c["donor"]], "donors", cid)
        refs(c["evidence"], "evidence", cid)
        refs(c["discovery"], "discoveries", cid)
        for need in needs_of(c):
            if need not in needs:
                errors.append(cid + ": unestablished target requirement " + need)
        if run["mode"] == "design" and c["implementation"] != "not-started":
            errors.append(cid + ": design cannot claim implementation")
        if c["route"] != "pattern-only":
            # Only a pattern-only lesson may use the short seam; every other route records the full boundary.
            missing = [d for d in SEAM_DIMENSIONS if d not in c["seam"]]
            if missing:
                errors.append(cid + ": route " + c["route"] + " needs every seam dimension; missing " +
                              ", ".join(missing))
        if c["route"] == "defer" and c in selected:
            errors.append(cid + ": deferred route cannot be selected")
        salvage = c.get("licence_salvage")
        if c["phase"] in ("rejected", "deferred"):
            donor = by["donors"].get(c["donor"], {})
            reason = c["alternative"] + " " + c["rights"]["rationale"]
            if donor.get("status") in ("blocked", "deferred"):
                reason += " " + donor.get("reason", "")
            if licence_exclusion(c["rights"], reason) and not salvage:
                errors.append(cid + ": add licence_salvage (schema 1.1): build our own with an independent "
                              "implementation plan and tests, or name a noncopyright blocker")
        if salvage is not None:
            errors.extend(cid + " licence_salvage: " + p for p in salvage_errors(salvage, by["tests"]))
        if c["implementation"] in ("tested", "demonstrated"):
            for ident in (c["acceptance"], c["negative_control"]):
                if by["tests"].get(ident, {}).get("status") != "pass":
                    errors.append(cid + ": runtime promotion without passed acceptance/control")
            if c["implementation"] == "demonstrated":
                errors.append(cid + ": demonstrated benefit needs independent evaluation beyond this helper")
        if c in selected or c["implementation"] in ("tested", "demonstrated"):
            acceptance = required_test(c["acceptance"], cid + " acceptance")
            if acceptance and acceptance["purpose"] not in ("product", "adapter", "integration"):
                errors.append(cid + ": acceptance must test product, adapter or integration behavior")
            control = required_test(c["negative_control"], cid + " control")
            if control and control["purpose"] != "negative-control":
                errors.append(cid + ": control is not a negative-control test")
            if c["acceptance"] == c["negative_control"]:
                errors.append(cid + ": acceptance and control must differ")
        if c not in selected:
            continue
        if not c["closure"]:
            errors.append(cid + ": selected closure must be recorded, including reasoned no-dependency cases")
        if not any(by["discoveries"].get(d, {}).get("donor") == c["donor"] for d in c["discovery"]):
            errors.append(cid + ": selected unit lacks matching donor discovery")
        for label, text in c["seam"].items():
            if label != "evidence" and text_issue(text):
                errors.append(cid + ": unexplained seam field " + label + ": " + text_issue(text))
        if c["route"] == "pattern-only" and "adaptation" not in c["seam"] and \
                not all(d in c["seam"] for d in SEAM_DIMENSIONS):
            errors.append(cid + ": pattern-only seam needs adaptation (the assumptions the pattern relied on in the "
                          "donor, and why they hold in the product), or the full seam")
        seam_evidence = c["seam"].get("evidence", [])
        if not seam_evidence:
            errors.append(cid + ": seam lacks evidence links (add seam.evidence; schema 1.1)")
        else:
            refs(seam_evidence, "evidence", cid + " seam", groups=("evidence", "supporting_evidence"))
            if not any(by["evidence"].get(e, {}).get("donor") == c["donor"] for e in seam_evidence):
                errors.append(cid + ": seam evidence lacks matching donor source evidence")
            for e in seam_evidence:
                extra = by["supporting_evidence"].get(e)
                if extra and (extra["kind"] != "static-graph" or extra.get("donor") != c["donor"]):
                    errors.append(cid + ": seam may cite only source evidence or a static graph of its own donor: " + e)
        placeholder_errors({k: v for k, v in c.items() if k not in ("seam", "protocol", "deltas")},
                           "candidates[" + cid + "]", errors)
        if c["route"] in PROTOCOL_ROUTES:
            protocol = c.get("protocol")
            if not protocol:
                errors.append(cid + ": " + c["route"] + " route needs a protocol contract (protocol fields)")
            else:
                for label, text in protocol.items():
                    if text_issue(text):
                        errors.append(cid + ": unexplained protocol field " + label + ": " + text_issue(text))
                if all(_NOT_APPLICABLE.match(text) for text in protocol.values()):
                    errors.append(cid + ": " + c["route"] + " protocol cannot be entirely n/a")
        if not any(by["evidence"].get(e, {}).get("donor") == c["donor"] for e in c["evidence"]):
            errors.append(cid + ": selected unit lacks matching donor provenance")
        own_sources = [by["evidence"][e] for e in c["evidence"]
                       if e in by["evidence"] and by["evidence"][e]["donor"] == c["donor"]]
        if is_code_route(c) and own_sources and all(e.get("type") == "video-frame" for e in own_sources):
            errors.append(cid + ": video pixels cannot qualify donor code reuse; inspect source code evidence")
        donor = by["donors"].get(c["donor"])
        if donor and donor["status"] != "reviewed":
            errors.append(cid + ": selected donor not reviewed")
        if donor and not is_real_pin(donor["revision"]):
            errors.append(cid + ": selected donor " + donor["id"] + " needs a real pin, not " + repr(donor["revision"]) +
                          " (full commit hash, or <immutable-tag>@sha256:<64-hex digest>)")
        if donor and c["source_language"].strip().casefold() not in {x.strip().casefold() for x in donor["languages"]}:
            errors.append(cid + ": source language not declared by donor")
        if c["target_language"].strip().casefold() != brief["target_language"].strip().casefold():
            errors.append(cid + ": target language disagrees with product brief")
        rights = c["rights"]
        if rights["status"] != "reviewed" or rights["route"] == "unresolved":
            errors.append(cid + ": rights unresolved or restricted")
        if rights.get("category") == "unknown":
            errors.append(cid + ": rights category unknown; classify it (open-source, source-available, "
                          "proprietary, public-domain or task-authored)")
        refs(rights["evidence"], "evidence", cid + " rights", groups=("evidence", "supporting_evidence"))
        if any(by["evidence"].get(e, {}).get("type") == "video-frame" for e in rights["evidence"]):
            errors.append(cid + ": video pixels cannot clear rights; cite separate rights evidence")
        scans = [by["supporting_evidence"][e] for e in rights["evidence"] if e in by["supporting_evidence"]]
        for scan in scans:
            if scan["kind"] != "license-scan" or scan.get("donor") != c["donor"]:
                errors.append(cid + ": rights may cite only source evidence or a license-scan of its own donor: " +
                              scan["id"])
        if not any(by["evidence"].get(e, {}).get("donor") == c["donor"] for e in rights["evidence"]) and not any(
                scan["kind"] == "license-scan" and scan.get("donor") == c["donor"] for scan in scans):
            errors.append(cid + ": rights lack matching donor evidence")
        category = rights.get("category")
        if v11 and category is None:
            errors.append(cid + ": record rights.category (open-source, source-available, proprietary, "
                          "public-domain or task-authored)")
        if v11 and c["route"] == "reimplementation" and "basis" not in c:
            errors.append(cid + ": reimplementation needs basis: code (rewritten from the donor's source) or "
                          "idea (rebuilt from the documented behaviour)")
        if is_code_route(c):
            route_label = c["route"] + (" from code" if c["route"] == "reimplementation" else "")
            if rights["route"] not in ("licensed-reuse", "permission"):
                errors.append(cid + ": route " + route_label + " reuses donor code; rights route " + rights["route"] +
                              " does not permit it (use licensed-reuse or permission, or reimplement from the idea)")
            elif category in PERMISSION_CATEGORIES and rights["route"] != "permission":
                errors.append(cid + ": " + category + " code needs rights route permission for " + route_label)
        elif c["route"] != "defer" and (rights["route"] in CODE_RIGHTS or carried.get(cid)):
            # Lawful or previously qualified donor code kept only as an idea: say concretely why.
            issue = declined_reason_issue(c.get("code_reuse_declined"))
            if issue:
                why = ("carries prior code seam " + ", ".join(carried[cid]) if carried.get(cid) else
                       "rights allow code reuse")
                errors.append(cid + ": " + why + " but route " + c["route"] + (" from the idea" if c.get("basis") ==
                              "idea" else "") + " stitches no donor code; record code_reuse_declined: " + issue)
        for index, item in enumerate(c["closure"]):
            where = cid + " closure[" + str(index) + "]"
            if isinstance(item, dict):
                refs(item.get("evidence", []), "evidence", where, nonempty=False,
                     groups=("evidence", "supporting_evidence"))
                if item["category"] == "unknown":
                    errors.append(where + ": licence category unknown for " + item["name"])
                if item["disposition"] == "unresolved":
                    errors.append(where + ": dependency " + item["name"] + " has an unresolved disposition")
                if item["disposition"] in ("retain", "bridge"):
                    if not is_exact_pin(item["pin"]):
                        errors.append(where + ": retained " + item["name"] + " needs an exact pin (commit, "
                                      "tag@sha256 or one exact version), not " + repr(item["pin"]))
                    if item["category"] in PERMISSION_CATEGORIES and rights["route"] != "permission":
                        errors.append(where + ": retained " + item["category"] + " dependency " + item["name"] +
                                      " needs rights route permission")
            elif c["route"] in CODE_ROUTES and not _NONE_FORM.match(item.strip()) and not _NA_FORM.match(item.strip()):
                errors.append(cid + ": route " + c["route"] + " retains donor code; record retained dependencies as "
                              "structured closure items {name, pin, category, disposition}, or write 'none: <reason>'")
        implied = set()
        for e in c["evidence"]:
            source = by["evidence"].get(e)
            if source and source["donor"] == c["donor"] and source.get("type") != "video-frame":
                implied.update(LANGUAGE_BY_EXTENSION.get(os.path.splitext(source["path"])[1].casefold(), ()))
        if implied and language_key(c["source_language"]) not in implied:
            errors.append(cid + ": source_language " + repr(c["source_language"]) + " disagrees with the evidence "
                          "file extension(s), which imply " + ", ".join(sorted(implied)))
        if norm_name(c["owner"]) not in owners:
            errors.append(cid + ": no authoritative owner entry")
        for key in c.get("touches", []):
            if norm_key(key) not in owned:
                errors.append(cid + ": touched key " + repr(key) + " has no ownership entry")
        crosses = c["source_language"].strip().casefold() != c["target_language"].strip().casefold()
        if crosses and c["route"] in REUSE_ROUTES:
            deltas = c.get("deltas", [])
            dimensions = [x["dimension"] for x in deltas]
            if set(dimensions) != set(SEMANTIC_DIMENSIONS) or len(dimensions) != len(set(dimensions)):
                errors.append(cid + ": incomplete or duplicate semantic delta dimensions")
            for delta in deltas:
                if delta["status"] == "unknown":
                    errors.append(cid + ": semantic mismatch unresolved: " + delta["dimension"])
                if delta["status"] != "not-applicable":
                    # A not-applicable delta needs only its reason; every other status carries the full mapping.
                    missing = [k for k in ("donor_semantics", "target_semantics", "conversion", "test") if k not in delta]
                    if missing:
                        errors.append(cid + ": delta " + delta["dimension"] + " needs " + ", ".join(missing) +
                                      " (only a not-applicable delta may omit them)")
                    if "test" in delta:
                        required_test(delta["test"], cid + " delta")
            placeholder_errors(deltas, "candidates[" + cid + "].deltas", errors)

    for pid, p in prior_seams.items():
        carriers = [c for c in run["candidates"] if pid in carried.get(c["id"], [])]
        if not carriers:
            errors.append("prior code seam " + pid + " (" + p["route"] + ", " + p["unit"] + ") was dropped: carry it "
                          "stitched on a code route, or rejected/deferred with code_reuse_declined (same id, or "
                          "carried_from)")
        for c in carriers:
            if c in selected:
                continue  # stitched, or a downgrade the selected-part rule already checked
            if c["phase"] in ("rejected", "deferred"):
                issue = declined_reason_issue(c.get("code_reuse_declined"))
                if issue:
                    errors.append(c["id"] + ": prior code seam " + pid + " is " + c["phase"] +
                                  "; record code_reuse_declined: " + issue)
            else:
                errors.append(c["id"] + ": prior code seam " + pid + " is parked in phase " + c["phase"] +
                              "; stitch it (select it on a code route) or reject/defer it with code_reuse_declined")
    for c in run["candidates"]:
        if "carried_from" in c and c["carried_from"] not in prior_ids:
            errors.append(c["id"] + ": carried_from " + c["carried_from"] + " names no candidate in prior_record")
    design_errors(run, by, selected_ids, prior_designs, errors)
    if v11 and (uses_trace(run) or prior_traced):  # deleting every trace field is no exit from a traced record
        trace_errors(run, by, prior_requirements, errors)

    choice = run["decision"]["choice"]
    if choice == "fusion" and not any(c["route"] in REUSE_ROUTES for c in selected):
        errors.append("fusion needs at least one selected donor unit on a reuse route (" + ", ".join(REUSE_ROUTES) +
                      "); lessons alone are minimal-fresh or best-existing")
    if choice in ("best-existing", "minimal-fresh"):
        reuse = [c["id"] for c in selected if c["route"] != "pattern-only"]
        if reuse:
            errors.append("non-fusion choice must defer/reject fusion candidates; only pattern-only lessons may stay "
                          "selected: " + ", ".join(reuse))
    coverage = collections.defaultdict(set)
    for c in selected:
        for need in needs_of(c):
            coverage[need].add(c["id"])
    mapped = set()
    for entry in run.get("requirement_coverage", []):
        req = entry["requirement"]
        if req not in needs:
            errors.append("requirement_coverage: unknown requirement " + req)
        if req in mapped:
            errors.append("requirement_coverage: duplicate entry for " + req)
        mapped.add(req)
        for ref in entry["by"]:
            prefix = next((p for p in ("new:", "existing:") if ref.startswith(p)), None)
            if prefix:
                if text_issue(ref[len(prefix):] or "?"):
                    errors.append("requirement_coverage " + req + ": " + prefix + "<" +
                                  ("component" if prefix == "new:" else "product") + "> needs a name")
            elif ref not in by["candidates"]:
                errors.append("requirement_coverage " + req + ": unknown candidate " + ref)
            elif ref not in selected_ids:
                errors.append("requirement_coverage " + req + ": candidate " + ref + " is not selected")
            coverage[req].add(ref)
    # The coverage map is selected parts' needs plus requirement_coverage. In 1.1 every decision maps
    # every requirement; a 1.0 record keeps its original fusion-only rule.
    if choice == "fusion" or (v11 and choice != "defer"):
        # 0.3.2: an out-of-scope or deferred requirement stays listed but needs no part.
        missing = sorted(needs - set(coverage) - {r["id"] for r in brief["requirements"] if not in_scope(r)})
        if missing:
            errors.append("selected " + choice + " does not account for every requirement: " + ", ".join(missing) +
                          " (map each to selected candidates, new:<component> or existing:<product> in "
                          "requirement_coverage)")
    for label, text in run["global_review"].items():
        if text_issue(text):
            errors.append("global interaction review incomplete: " + label + ": " + text_issue(text))
    covered = set()
    for index, inter in enumerate(run["interactions"]):
        components = inter["components"]
        label = "interaction " + " / ".join(components)
        refs(components, "candidates", "interaction")
        if len(components) < 2 or len(set(components)) != len(components):
            errors.append("interaction requires distinct components")
        pair = frozenset(components)
        if len(pair) == 2:
            if pair in covered:
                errors.append("duplicate interaction pair")
            covered.add(pair)
        placeholder_errors(inter, "interactions[" + str(index) + "]", errors)
        if not pair <= selected_ids:
            continue
        if inter["status"] == "independent":
            surfaces = [by["candidates"].get(ident, {}).get("touches") for ident in components]
            if any(item is None for item in surfaces):
                errors.append(label + ": independent disposition needs declared touches on every component")
                continue
            if any(not item for item in surfaces):
                # An empty surface is undeclared, not proven disjoint.
                errors.append(label + ": independent disposition needs non-empty touches on every component")
                continue
            shared = set()
            for left, right in itertools.combinations([{norm_key(k) for k in item} for item in surfaces], 2):
                shared |= left & right
            if shared:
                errors.append(label + ": independent but both touch " + ", ".join(sorted(shared)))
            continue
        if inter["status"] not in ("compatible", "resolved"):
            errors.append("unresolved multi-donor interaction")
            continue
        refs(inter.get("evidence", []), "evidence", "interaction")
        if "test" not in inter:
            errors.append(label + ": compatible/resolved disposition needs an interaction or integration test "
                          "(or an independent disposition with disjoint touches)")
            continue
        test = required_test(inter["test"], "interaction")
        if test and test["purpose"] not in ("interaction", "integration"):
            errors.append(label + ": test " + inter["test"] + " has purpose " + test["purpose"] +
                          "; verify with an interaction or integration test (a negative control cannot verify an interaction)")
        elif test and len(pair) >= 3 and test["purpose"] != "integration":
            errors.append(label + ": a group interaction needs an integration test exercising every part together, "
                          "not the pairwise " + test["purpose"] + " test " + inter["test"])
    derived = {frozenset(pair) for pair in derived_independent_pairs(run)}
    for pair in itertools.combinations(sorted(selected_ids), 2):
        if frozenset(pair) not in covered and frozenset(pair) not in derived:
            errors.append("missing interaction review: " + " / ".join(pair))
    # Higher-order sharing: a key touched by three or more selected parts needs one group record.
    touched = collections.defaultdict(set)
    for c in selected:
        for key in c.get("touches", []):
            touched[norm_key(key)].add(c["id"])
    for key, parts in sorted(touched.items()):
        if len(parts) < 3:
            continue
        group_records = [inter for inter in run["interactions"] if parts <= set(inter["components"])]
        verified = [inter for inter in group_records if inter["status"] in ("compatible", "resolved") and
                    by["tests"].get(inter.get("test"), {}).get("purpose") == "integration"]
        if not group_records:
            errors.append("key " + key + " is touched by " + ", ".join(sorted(parts)) + ": record one group interaction "
                          "covering all of them, verified by an integration test (pairwise records do not cover it)")
        elif not verified:
            errors.append("group interaction for key " + key + " must be compatible or resolved and verified by an "
                          "integration test")
    if {x["kind"] for x in run["alternatives"]} != {"best-existing", "minimal-fresh", "fusion"}:
        errors.append("compare best existing, minimal fresh and fusion")
    directions = {}
    for index, alt in enumerate(run["alternatives"]):
        refs(alt["evidence"], "evidence", "alternative " + alt["kind"],
             groups=("evidence", "supporting_evidence", "discovery_searches"))
        placeholder_errors(alt, "alternatives[" + str(index) + "]", errors)
        names = [norm_name(d["name"]) for d in alt.get("dimensions", [])]
        if len(names) != len(set(names)):
            errors.append("alternative " + alt["kind"] + ": duplicate dimension name")
        for dimension in alt.get("dimensions", []):
            name = norm_name(dimension["name"])
            if directions.setdefault(name, dimension["direction"]) != dimension["direction"]:
                errors.append("dimension " + dimension["name"] + " must keep one direction across alternatives "
                              "(higher or lower is better)")
    placeholder_errors(run["decision"], "decision", errors)
    if choice == "defer":
        errors.append("design decision deferred")
    review_problems = review_issues(run["review"])
    if review_problems:
        errors.append("independent design review not accepted: " + "; ".join(review_problems))
    report = run["review"].get("report")
    if report and "sha256" in report:
        # The saved report is the review's evidence: hashed bytes that name the reviewer and level.
        data = verify_file(report["path"], report["sha256"], "review report")
        if data is not None:
            try:
                body = " ".join(data.decode("utf-8").split()).casefold()
            except UnicodeError:
                errors.append("review report must be UTF-8 text")
            else:
                level = run["review"].get("independence", "")
                if not mentions_name(body, norm_name(run["review"]["reviewer"])) or (level and not mentions_name(body, level)):
                    errors.append("review report does not name the recorded reviewer (" + run["review"]["reviewer"] +
                                  ") and independence level (" + (level or "not recorded") + ")")

    history = collections.defaultdict(list)
    for receipt in run["receipts"]:
        history[receipt["test"]].append(receipt)
    latest = {}
    for ident, items in history.items():
        sequences = [r.get("sequence") for r in items]
        if len(items) > 1 and (None in sequences or len(set(sequences)) != len(sequences)):
            errors.append(ident + ": several receipts need unique sequence numbers (the latest decides status)")
            latest[ident] = items[-1]
        else:
            latest[ident] = max(items, key=lambda r: r.get("sequence") or 0)
    donor_files = {e["snapshot"] for e in run["evidence"]}
    for ev in run["evidence"]:
        if ev.get("type") == "video-frame":
            donor_files.update(ev["video"][key]["snapshot"] for key in ("clip", "parent_frame"))
    donor_folders = {s.rsplit("/", 1)[0] for s in donor_files if "/" in s}
    donor_keys = {same_path_key(s) for s in donor_files}
    folder_keys = {same_path_key(s) + os.sep for s in donor_folders}
    for test in run["tests"]:
        verify_file(test["oracle"], test["oracle_sha256"], test["id"] + " oracle")
        if same_path_key(test["oracle"]) in donor_keys or same_path_key(test["oracle"]).startswith(tuple(folder_keys) or ("\0",)):
            errors.append(test["id"] + ": oracle " + test["oracle"] + " is a donor file or sits in a donor snapshot "
                          "folder; keep oracles independent of donor code")
        if not test["frozen"]:
            errors.append(test["id"] + ": oracle not frozen")
        items = history.get(test["id"], [])
        if test["status"] in ("pass", "fail", "inconclusive") and not items:
            errors.append(test["id"] + ": executed status needs exactly one receipt or an ordered receipt history")
        if test["status"] in ("not-run", "skipped", "blocked") and items:
            errors.append(test["id"] + ": unexecuted status has receipt")
        placeholder_errors(test, "tests[" + test["id"] + "]", errors)
    for receipt in run["receipts"]:
        refs([receipt["test"]], "tests", receipt["id"])
        verify_file(receipt["raw_output"], receipt["raw_sha256"], receipt["id"] + " raw")
        if receipt["cases"] != receipt["passed"] + receipt["failed"] + receipt["skipped"]:
            errors.append(receipt["id"] + ": inconsistent counts")
        placeholder_errors(receipt, "receipts[" + receipt["id"] + "]", errors)
        if latest.get(receipt["test"]) is not receipt:
            continue  # Earlier attempts stay as history; the latest receipt decides the status.
        test = by["tests"].get(receipt["test"], {})
        if test.get("status") == "pass":
            if receipt["cases"] <= 0 or receipt["passed"] <= 0 or receipt["failed"] or receipt["skipped"] or receipt["exit_code"]:
                errors.append(receipt["id"] + ": empty, failing, skipped or nonzero run cannot pass")
            if test.get("purpose") == "negative-control" and not receipt["control_detected"]:
                errors.append(receipt["id"] + ": negative control not detected")
        if test.get("status") == "fail" and not (receipt["failed"] > 0 or receipt["exit_code"] != 0):
            errors.append(receipt["id"] + ": failure status lacks failing observation")
    if v11:
        receipt_artifact_errors(run, by, latest, verify_file, errors)
    return errors


def receipt_artifact_errors(run, by, latest, verify_file, errors):
    """Bind 1.1 receipts to the product bytes they tested, and product files to their provenance."""
    manifest, current = {}, {}
    for item in run.get("artifacts", []):
        where = "artifact " + item["path"]
        if item["path"] in manifest:
            errors.append(where + ": listed twice in the artifact manifest")
        manifest[item["path"]] = item
        data = verify_file(item["path"], item["sha256"], where)
        if data is not None:
            current[item["path"]] = digest(data)
        for ident in item.get("candidates", []):
            if ident not in by["candidates"]:
                errors.append(where + ": unknown candidate " + ident)
        if item["origin"] in ("reused", "adapted"):
            if not item.get("unit") or text_issue(item["unit"]):
                errors.append(where + ": reused or adapted artifacts name their donor unit (unit)")
            parts = [by["candidates"][i] for i in item.get("candidates", []) if i in by["candidates"]]
            if not parts:
                errors.append(where + ": reused or adapted artifacts name the part they came from (candidates)")
            elif not any(is_code_route(part) for part in parts):
                errors.append(where + ": " + item["origin"] + " code needs a part on a code route (dependency, "
                              "narrow-port, ffi, process, rpc, wasm or reimplementation from code); its parts "
                              "reused only the idea")
    paths = collections.Counter(r["raw_output"] for r in run["receipts"])
    for receipt in run["receipts"]:
        if paths[receipt["raw_output"]] > 1 and not receipt.get("raw_shared"):
            errors.append(receipt["id"] + ": shares raw output " + receipt["raw_output"] + " with another receipt; "
                          "give each receipt its own raw output or declare raw_shared: <reason>")
        if latest.get(receipt["test"]) is not receipt:
            continue  # An earlier attempt may have tested earlier bytes; only the latest must be current.
        for item in receipt.get("artifacts", []):
            if item["path"] not in manifest:
                errors.append(receipt["id"] + ": artifact " + item["path"] + " is not in the artifact manifest")
            elif item["path"] in current and item["sha256"] != current[item["path"]]:
                errors.append(receipt["id"] + ": artifact " + item["path"] + " changed since this receipt (stale; "
                              "rerun and add a receipt with the next sequence)")
    for c in run["candidates"]:
        if c["implementation"] not in ("tested", "demonstrated"):
            continue
        mine = {path for path, item in manifest.items() if c["id"] in item.get("candidates", [])}
        if not mine:
            errors.append(c["id"] + ": " + c["implementation"] + " needs product artifacts listed for this part "
                          "(artifacts[].candidates)")
            continue
        for ident in (c["acceptance"], c["negative_control"]):
            receipt = latest.get(ident)
            if receipt is None or not any(item["path"] in mine for item in receipt.get("artifacts", [])):
                errors.append(c["id"] + ": the latest receipt for " + ident + " must list a product artifact of "
                              "this part (receipt.artifacts)")


def review_issues(review):
    """Design readiness needs an accepted review by someone other than the author, above self level."""
    problems = []
    if review["disposition"] != "accepted":
        problems.append("disposition " + review["disposition"])
    level = review.get("independence")
    if level is None:
        problems.append("record review.independence (" + " | ".join(INDEPENDENCE_LEVELS) + "; schema 1.1)")
    elif level == "self":
        problems.append("independence is self")
    if level is not None and "independent" in review and review["independent"] != (level != "self"):
        problems.append("independent flag contradicts review.independence")
    author = review.get("author")
    if author is None:
        problems.append("record review.author (schema 1.1)")
    elif norm_name(author) == norm_name(review["reviewer"]):
        problems.append("reviewer is the author")
    for label in ("reviewer", "author"):
        if label in review and text_issue(review[label]):
            problems.append("placeholder " + label)
    if review["disposition"] == "accepted":
        # An accepted review is an artifact, not a claim: its saved report is hashed and checked in check().
        if not review.get("report"):
            problems.append("no saved review report: cite the reviewer's saved report as review.report "
                            "(path and sha256 inside the run root)")
        if not review["findings"]:
            problems.append("record at least one finding (or one reading 'none: <reason>')")
    return problems


def implementation_state(run):
    """Implementation evidence, kept apart from design readiness."""
    if run.get("mode") != "implementation":
        return dict(state="design-mode", detail="design mode; no component is implemented or tested")
    tests = {t["id"]: t for t in run.get("tests", [])}
    selected = [c for c in run.get("candidates", []) if c["phase"] in ("selected", "design-reviewed")]
    selected_ids = {c["id"] for c in selected}
    required = []
    for c in selected:
        required += [c["acceptance"], c["negative_control"]]
        if c["source_language"].strip().casefold() != c["target_language"].strip().casefold() and c["route"] in REUSE_ROUTES:
            required += [d["test"] for d in c.get("deltas", []) if d["status"] != "not-applicable" and "test" in d]
    for inter in run.get("interactions", []):
        if frozenset(inter["components"]) <= selected_ids and inter["status"] in ("compatible", "resolved") and "test" in inter:
            required.append(inter["test"])
    statuses = collections.Counter(tests.get(t, {}).get("status", "missing") for t in dict.fromkeys(required))
    built = collections.Counter(c["implementation"] for c in selected)
    verified = bool(selected) and set(built) == {"tested"} and set(statuses) == {"pass"}
    detail = ("components " + ", ".join(k + " " + str(v) for k, v in sorted(built.items())) if built else
              "no selected donor components") + "; required tests " + (
              ", ".join(k + " " + str(v) for k, v in sorted(statuses.items())) or "none")
    return dict(state="recorded-checks-pass" if verified else "unverified", detail=detail)


def skeleton():
    return dict(schema_version=CURRENT_SCHEMA, id="new-product", mode="design", synthetic=False,
                brief=dict(outcome="TODO: new product outcome", users="TODO", question="product-led", non_goals=[],
                           requirements=[], constraints=[], target_language="TODO",
                           write_scope="TODO: isolated output root", authorization="Design only; no donor execution"),
                donors=[], evidence=[], supporting_evidence=[], discoveries=[], candidates=[], ownership=[],
                interactions=[], requirement_coverage=[],
                global_review=dict(cycles="Unknown", shared_versions="Unknown", resource_budget="Unknown", higher_order="Unknown"),
                alternatives=[], decision=dict(choice="defer", rationale="Await source analysis and alternatives"),
                tests=[], receipts=[], review=dict(author="Builder (name your agent and host)", reviewer="not-run",
                                                  independence="self", independent=False, disposition="not-run", findings=[],
                                                  adjudication="Independent review not yet requested"),
                unresolved=["Populate brief, register all donors before triage, then inspect sources."])


def decision_donors(path):
    """Register manifest declarations only; never retrieve or qualify their sources."""
    manifest = load_json(path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("decisions"), list) or not manifest["decisions"]:
        raise ValueError("decisions input requires an object with a nonempty decisions array")

    def text(value, label):
        if not isinstance(value, str) or not value or value != value.strip() or any(
                ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise ValueError(label + " must be a nonempty, trimmed text string without control/surrogate characters")
        return value

    donors, seen = [], set()
    for index, decision in enumerate(manifest["decisions"]):
        label = "decisions[" + str(index) + "]"
        if not isinstance(decision, dict):
            raise ValueError(label + " must be an object")
        ident = text(decision.get("id"), label + ".id")
        if ident in seen:
            raise ValueError("duplicate decision ID: " + ident)
        seen.add(ident)
        url = text(decision.get("source_url"), label + ".source_url")
        parsed = urlsplit(url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or any(char.isspace() for char in url) or "\\" in url
                or re.search(r"%(?![0-9a-fA-F]{2})", url)):
            raise ValueError(label + ".source_url must be an absolute HTTP(S) URL without credentials or whitespace")
        port = parsed.port  # Validate malformed/out-of-range ports without opening a connection.
        catalogue = text(decision["catalogue_id"], label + ".catalogue_id") if "catalogue_id" in decision else None
        # Only a literal full commit in an unambiguous GitHub blob/tree path is a pin.
        source_path = parsed.path[:-1] if parsed.path.endswith("/") else parsed.path
        match = re.fullmatch(r"/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/(blob|tree)/([0-9a-fA-F]{40})(?:/(.+))?", source_path)
        suffix = match.group(5) if match else None
        safe_path = match and all(part not in (".", "..") for part in match.group(1, 2)) and (match.group(3) == "tree" or suffix) and all(
            unquote(part) not in ("", ".", "..") and "/" not in unquote(part) and "\\" not in unquote(part)
            for part in (suffix.split("/") if suffix else []))
        pinned = parsed.hostname.lower() == "github.com" and port in (None, 443 if parsed.scheme == "https" else 80) and safe_path
        revision = match.group(4).lower() if pinned else "unpinned"
        blind_spots = ["Registration only: source not inspected; languages, closure, rights and runtime behavior unassessed."]
        blind_spots.append("URL declares a full commit; source existence and revision were not verified." if pinned else
                           "Unpinned: URL does not declare an unambiguous GitHub blob/tree full commit.")
        donors.append(dict(id=ident, url=url, revision=revision, languages=[], status="queued",
            reason="Registered from decisions input before triage; decision metadata is not source evidence.",
            scope="Registration only" + ("; catalogue_id=" + catalogue if catalogue else "; catalogue_id not supplied"),
            blind_spots=blind_spots))
    return donors


def inspect_python(root, revision):
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("donor root is not a directory")
    records, edges, omissions = [], [], []
    skipped = {".git", ".venv", "venv", "node_modules", "__pycache__"}
    for directory, folders, files in os.walk(root, followlinks=False,
            onerror=lambda exc: omissions.append(str(exc.filename) + ": unreadable directory: " + str(exc))):
        keep = []
        for folder in sorted(folders):
            entry = Path(directory) / folder
            if folder in skipped or is_link(entry):
                omissions.append(entry.relative_to(root).as_posix() + ": skipped directory/link")
            else:
                keep.append(folder)
        folders[:] = keep
        for filename in sorted(files):
            if not filename.endswith(".py"):
                continue
            path = Path(directory) / filename
            rel = path.relative_to(root).as_posix()
            if is_link(path):
                omissions.append(rel + ": skipped link")
                continue
            try:
                if path.stat().st_size > LIMIT:
                    raise ValueError("source exceeds 8 MiB")
                raw = read_bounded(path)
                tree = ast.parse(raw, filename=rel)
            except (OSError, SyntaxError, ValueError, UnicodeError) as exc:
                omissions.append(rel + ": " + type(exc).__name__ + ": " + str(exc))
                continue
            records.append(dict(id=rel, sha256=digest(raw), revision=revision,
                                lines=len(raw.splitlines()), top_level_effects=[
                                    getattr(n, "lineno", 0) for n in tree.body
                                    if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                                                          ast.Import, ast.ImportFrom))]))
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    for name in n.names:
                        edge = dict(source=rel, target=name.name, line=n.lineno, relation="import",
                                    evidence="static", resolution="unresolved-module")
                        if name.asname:
                            edge["alias"] = name.asname
                        edges.append(edge)
                elif isinstance(n, ast.ImportFrom):
                    edge = dict(source=rel, target="." * n.level + (n.module or ""), line=n.lineno,
                                relation="import", evidence="static", resolution="unresolved-module",
                                names=[name.name for name in n.names])
                    aliases = {name.name: name.asname for name in n.names if name.asname}
                    if aliases:
                        edge["aliases"] = aliases
                    edges.append(edge)
                elif isinstance(n, ast.Call):
                    edges.append(dict(source=rel, target=ast.unparse(n.func), line=n.lineno,
                                      relation="call", evidence="static", resolution="unresolved-symbol"))
    return dict(schema_version="1.1", adapter="python-ast", tool_version=platform.python_version(),
                revision=revision, root=str(root), nodes=records, edges=edges, omissions=omissions,
                limits=["Syntax-level candidates only; no donor imports/execution.",
                        "Calls/imports unresolved; external deps, dynamic dispatch/imports, reflection, generated code,",
                        "framework injection, initialization in decorators/classes and runtime state need manual inspection.",
                        "No rights clearance, complete closure or seam qualification is implied."])


def closure_label(item):
    if isinstance(item, str):
        return item
    return (item["name"] + " @ " + item["pin"] + " (" + item["category"] + ", " + item["disposition"] +
            (", " + item["license"] if "license" in item else "") + ")")


def pareto_view(alternatives):
    """Non-dominated alternatives over the dimensions every scored alternative shares; None when unscored."""
    scored = [a for a in alternatives if a.get("dimensions")]
    if len(scored) < 2:
        return None
    tables = [{norm_name(d["name"]): (d["value"], d["direction"]) for d in a["dimensions"]} for a in scored]
    shared = sorted(set.intersection(*(set(t) for t in tables)))
    if not shared:
        return None

    def at_least(x, y, key):
        (vx, direction), (vy, _) = tables[x][key], tables[y][key]
        return vx <= vy if direction == "lower" else vx >= vy

    dominated = []
    for x in range(len(scored)):
        for y in range(len(scored)):
            if x != y and all(at_least(y, x, k) for k in shared) and any(not at_least(x, y, k) for k in shared):
                dominated.append((scored[x], scored[y]))
                break
    losers = {id(a) for a, _ in dominated}
    return dict(dimensions=shared, front=[a for a in scored if id(a) not in losers], dominated=dominated)


def capability_lines(run, plain):
    """0.3 dossier section: what each donor can do, which capabilities overlap, and what was kept or dropped."""
    if "capability_map" not in run:
        return []
    caps = run["capability_map"]
    kinds = collections.Counter(c["kind"] for c in caps)
    kept = sum(c["chosen"] is not None for c in caps)
    lines = ["", "## Capability map", "",
             "Similar: " + str(kinds["similar"]) + " · Unique: " + str(kinds["unique"]) + " · Kept: " + str(kept) +
             " · Dropped: " + str(len(caps) - kept), ""]
    if caps:
        lines.extend(["| Capability | What it does | Kind | Providers | Kept | Reason |",
                      "| --- | --- | --- | --- | --- | --- |"])
        lines.extend("| " + " | ".join([plain(c["id"]), plain(c["capability"]), plain(c["kind"]),
                                        "; ".join(plain(p["donor"]) + ": " + plain(p["unit"]) for p in c["providers"]),
                                        "dropped" if c["chosen"] is None else plain(c["chosen"]),
                                        plain(c["reason"])]) + " |" for c in caps)
    return lines


def design_counts(run, design):
    """Stitched, borrowed and new parts of a design, derived from its parts so they cannot drift."""
    candidates = {c["id"]: c for c in run["candidates"]}
    parts = design["parts"]
    stitched = sum(1 for p in parts if p in candidates and is_code_route(candidates[p]))
    borrowed = sum(1 for p in parts if p in candidates and not is_code_route(candidates[p]))
    new = sum(1 for p in parts if p.startswith("new:"))
    existing = sum(1 for p in parts if p.startswith("existing:"))
    return stitched, borrowed, new, existing


def design_lines(run, plain, joined):
    """0.3 dossier section: the designs side by side, recommended first."""
    if "designs" not in run:
        return []
    chosen_design = run.get("chosen_design") or {}
    chosen = chosen_design.get("design")
    ordered = sorted(run["designs"], key=lambda d: d["id"] != chosen)  # stable: recommended first, then as recorded
    lines = ["", "## Designs", "",
             "Recommended first. Counts come from each design's parts: stitched keeps donor code on a code route, "
             "borrowed takes an idea without donor code, new is authored.", ""]
    if ordered:
        def start(d):
            point = d["starting_point"]
            return (plain(point["kind"]) + (" (" + plain(point["donor"]) + ")" if "donor" in point else "") + ": " +
                    plain(point["detail"]))

        def counts(d):
            stitched, borrowed, new, existing = design_counts(run, d)
            return " · ".join(map(str, (stitched, borrowed, new))) + (" · existing " + str(existing) if existing else "")
        rows = [("Design", lambda d: plain(d["id"]) + (" (recommended)" if d["id"] == chosen else "")),
                ("Starting point", start), ("Shape", lambda d: plain(d["shape"])),
                ("Shape family", lambda d: plain(d.get("shape_family", "not declared"))),
                ("Scope", lambda d: plain(d["scope"])), ("Focus", lambda d: plain(d["focus"])),
                ("Leaves out", lambda d: "; ".join(plain(x) for x in d["leaves_out"])),
                ("Parts", lambda d: joined(d["parts"])), ("Stitched · borrowed · new", counts),
                ("Dependencies", lambda d: plain(d["costs"]["dependencies"])),
                ("Persistent state", lambda d: plain(d["costs"]["persistent_state"])),
                ("Processes", lambda d: plain(d["costs"]["processes"])),
                ("Maintenance", lambda d: plain(d["costs"]["maintenance"])),
                ("Strongest reason against", lambda d: plain(d["reason_against"])),
                ("Shape changes", lambda d: "; ".join(plain(x) for x in d.get("shape_changes", [])) or "none")]
        table = ["| " + label + " | " + " | ".join(cell(d) for d in ordered) + " |" for label, cell in rows]
        lines.extend([table[0], "| " + " | ".join(["---"] * (len(ordered) + 1)) + " |"] + table[1:])
    lines.extend(["", "- Recommended: " + (plain(chosen) + " — " + plain(chosen_design.get("rationale", ""))
                                           if chosen else "not recorded")])
    if "one_design_reason" in chosen_design:
        lines.append("- One design: " + plain(chosen_design["one_design_reason"]))
    if "same_scope_reason" in chosen_design:
        lines.append("- One scope: " + plain(chosen_design["same_scope_reason"]))
    if "slice_reason" in chosen_design:
        lines.append("- Slice reason: " + plain(chosen_design["slice_reason"]))
    return lines


def requirement_states(run):
    """0.3.2: each requirement's state from the frozen tests naming it and the open unknowns affecting it.

    out-of-scope or deferred (with reason) > failed > unknown (an open unknown, even when tests pass) > untraced >
    tested (every naming test passed and the profile is met) > untested. Inconclusive never counts as tested."""
    open_unknowns = collections.defaultdict(list)
    for u in run.get("unknowns", []):
        if u["status"] == "open":
            for ident in u["affects"]:
                open_unknowns[ident].append(u["id"])
    states = {}
    for r in run["brief"]["requirements"]:
        ident = r["id"]
        if not in_scope(r):
            states[ident] = (r["disposition"], r.get("reason", "no reason recorded"))
            continue
        tests = proving_tests(run["tests"], ident)
        listed = ("tests " + ", ".join(t["id"] + " (" + t["status"] + ")" for t in tests) if tests else
                  "no frozen test names it")
        statuses = {t["status"] for t in tests}
        notes = profile_notes(r, tests) if tests else []
        if "fail" in statuses:
            states[ident] = ("failed", listed)
        elif open_unknowns[ident]:
            states[ident] = ("unknown", "open unknown " + ", ".join(open_unknowns[ident]) + "; " + listed)
        elif not tests:
            states[ident] = ("untraced", listed)
        elif statuses == {"pass"} and not notes:
            states[ident] = ("tested", listed)
        else:
            states[ident] = ("untested", "; ".join([listed] + notes))
    return states


def slice_states(run, errors):
    """0.3.2: each declared slice boundary as ready, partial, unknown or failed, with reasons.

    A slice closes its requirements with its own tests; every other in-scope requirement that is still open must be
    listed in its deferred set. A record finding on a slice test or its receipt keeps the slice from ready."""
    states = requirement_states(run)
    tests = {t["id"]: t for t in run["tests"]}
    requirements = {r["id"]: r for r in run["brief"]["requirements"]}
    receipts = collections.defaultdict(list)
    for receipt in run["receipts"]:
        receipts[receipt["test"]].append(receipt["id"])
    result = []
    for s in run.get("slices", []):
        found = {"level": "ready", "reasons": []}

        def mark(level, why):
            if SLICE_LEVELS.index(level) > SLICE_LEVELS.index(found["level"]):
                found["level"] = level
            found["reasons"].append(why)
        mine = [tests[ident] for ident in s["tests"] if ident in tests]
        for t in mine:
            if t["status"] == "fail":
                mark("failed", "test " + t["id"] + " failed")
            elif t["status"] == "inconclusive":
                mark("unknown", "test " + t["id"] + " is inconclusive")
        allowed, noted = set(s.get("allowed_unknowns", [])), []
        for ident in s["requirements"]:
            r = requirements.get(ident)
            if r is None:
                mark("partial", ident + " is not a brief requirement")
                continue
            for u in run.get("unknowns", []):
                if u["status"] == "open" and ident in u["affects"]:
                    if u["id"] in allowed:
                        noted.append("allowed unknown " + u["id"])
                    else:
                        mark("unknown", "open unknown " + u["id"] + " affects " + ident)
            proving = proving_tests(mine, ident)
            if not proving:
                mark("partial", ident + ": no slice test names it")
                continue
            for t in proving:
                if t["status"] not in ("pass", "fail", "inconclusive"):
                    mark("partial", ident + ": test " + t["id"] + " is " + t["status"])
            for note in profile_notes(r, proving):
                mark("partial", ident + ": " + note)
        deferred = s.get("deferred", [])
        for r in run["brief"]["requirements"]:
            if in_scope(r) and r["id"] not in s["requirements"] and r["id"] not in deferred and \
                    states[r["id"]][0] != "tested":
                mark("partial", r["id"] + " is open and not listed in deferred")
        ids = [t["id"] for t in mine] + [ident for t in mine for ident in receipts[t["id"]]]
        for error in errors:
            hit = next((i for i in ids if error.startswith(i + ":") or error.startswith(i + " ")), None)
            if hit:
                mark("unknown", "record finding on " + hit)
        reasons = found["reasons"] if found["level"] != "ready" else (
            ["closes " + ", ".join(s["requirements"])] + (["deferred " + ", ".join(deferred)] if deferred else []))
        result.append((s["id"], found["level"], reasons + list(dict.fromkeys(noted))))
    return result


def trace_lines(run, errors, plain, joined):
    """0.3.2 dossier sections: the requirement trace, the unknowns register and any slice boundaries."""
    if not uses_trace(run):
        return []
    lines = ["", "## Requirement trace", "",
             "A requirement is tested only when every frozen test naming it passed and its profile is met; an open "
             "unknown holds it at unknown, and inconclusive never counts as passed.", ""]
    lines.extend("- " + plain(ident) + ": " + plain(state) + " — " + plain(detail)
                 for ident, (state, detail) in requirement_states(run).items())
    lines.extend(["", "## Unknowns", ""])
    for u in run.get("unknowns", []):
        status = u["status"] + (", blocks readiness" if u["blocks"] and u["status"] == "open" else "")
        lines.append("- " + plain(u["id"]) + " (" + plain(status) + "): " + plain(u["question"]) + " — affects " +
                     joined(u["affects"]) + "; next evidence: " + plain(u["next_evidence"]) +
                     ("; resolution: " + plain(u["resolution"]) if "resolution" in u else ""))
    if not run.get("unknowns"):
        lines.append("- none recorded")
    if "slices" in run:
        lines.extend(["", "## Slices", ""])
        lines.extend("- " + plain(ident) + ": " + plain(level) + " — " + "; ".join(plain(x) for x in reasons)
                     for ident, level, reasons in slice_states(run, errors))
        if not run["slices"]:
            lines.append("- none recorded")
    return lines


def report(run, errors, include_record=False, root=None):
    """Render the run as a readable dossier. Every record value is escaped as inert text."""
    def plain(value):
        # Donor-controlled fields must remain inert text in a rendered dossier.
        value = html.escape(str(value), quote=False).replace("\r", " ").replace("\n", " ")
        return re.sub(r"([\\`*_{}\[\]()#+.!|>~\-])", r"\\\1", value)

    def joined(values):
        return ", ".join(plain(v) for v in values) if values else "none"

    impl = implementation_state(run)
    readiness = ("design-blocked (" + str(len(errors)) + " findings)") if errors else "design-ready (record consistency only)"
    impl_label = {"design-mode": "not applicable", "unverified": "unverified",
                  "recorded-checks-pass": "recorded checks pass"}[impl["state"]]
    # Lead with what the design stitches: donor code kept on a code route versus ideas borrowed without code.
    selected = [c for c in run["candidates"] if c["phase"] in ("selected", "design-reviewed")]
    stitched = [c["id"] for c in selected if is_code_route(c)]
    borrowed = [c["id"] for c in selected if not is_code_route(c)]
    decided = {need for c in selected for need in needs_of(c)} | {
        e["requirement"] for e in run.get("requirement_coverage", [])}
    open_needs = [x["id"] for x in run["brief"]["requirements"] if x["id"] not in decided and in_scope(x)]
    lines = ["# Frankenmine dossier: " + plain(run.get("id", "invalid")), "",
             "Stitched code units: " + str(len(stitched)) + " (" + joined(stitched) + ") · Borrowed ideas: " +
             str(len(borrowed)) + " (" + joined(borrowed) + ")",
             "Open needs: " + joined(open_needs), "",
             "Design readiness: " + readiness,
             "Implementation: " + impl_label + " — " + plain(impl["detail"]),
             "Schema " + plain(run.get("schema_version", "unknown")) + "; mode " + plain(run.get("mode", "unknown")) +
             "; synthetic data: " + plain(run.get("synthetic", "unknown")), "",
             "This is a structural report, not semantic proof, authorization, or live-agent qualification. "
             "Supporting evidence is weaker than pinned source snapshots.", "", "## Findings", ""]
    lines.extend("- " + plain(item) for item in errors)
    if not errors:
        lines.append("- No structural/readiness errors detected.")
    if "source_review" in run:
        lines.extend(["", "## Mechanism decisions", ""])
        for row in run["source_review"]["findings"]:
            lines.append("- " + plain(row["mechanism"]) + " (" + plain(row["evidence"]) + ") " +
                         plain(row["action"]) + " " + plain(row.get("candidate", row.get("reason", ""))))
    if "impact" in run and root is not None and not errors:
        lines.extend(["", "## Paired impact (positive deltas improve)", ""])
        for metric, result in measured_impact(run, root)["metrics"].items():
            for group in ("vs", "marginal", "standalone", "interaction"):
                if group not in result:
                    continue
                rows = {"combined": result[group]} if group == "interaction" else result[group]
                for part, row in rows.items():
                    lines.append("- " + plain(metric) + " " + group + " " + plain(part) +
                                 " mean " + plain(row["mean"]) + ", worst " + plain(row["worst"]) +
                                 ", losses " + joined(row["losses"]))
            analysis = result["attribution"]
            if analysis:
                lines.append("- Attribution " + plain(analysis["method"]) + ", measured " +
                             str(analysis["measured"]) + "/" + str(analysis["possible"]) + " subsets")
                for part, obs in analysis.get("contributions", {}).items():
                    lines.append("- " + plain(part) + " average contribution " + plain(obs["mean"]) +
                                 ", losses " + joined(obs["losses"]))
                for pair in analysis["pairs"]:
                    lines.append("- " + joined(pair["parts"]) + " interaction range " +
                                 plain(pair["weakest"]["delta"]) + " to " + plain(pair["strongest"]["delta"]) +
                                 ", contexts " + str(pair["contexts"]) + "/" + str(pair["possible"]) +
                                 ", reversals " + joined(pair["reversals"]))
    elif "source_review" in run:
        lines.append("Product benefit unverified here. Inspect evidence and paired comparisons.")
    brief = run["brief"]
    lines.extend(["", "## Brief", "",
                  "- Outcome: " + plain(brief["outcome"]), "- Users: " + plain(brief["users"]),
                  "- Question: " + plain(brief.get("question", "not recorded")),
                  "- Target language: " + plain(brief["target_language"]),
                  "- Write scope: " + plain(brief["write_scope"]), "- Authorization: " + plain(brief["authorization"])])
    lines.extend("- Requirement " + plain(x["id"]) + ": " + plain(x["criterion"]) for x in brief["requirements"])
    lines.extend("- Non-goal: " + plain(x) for x in brief["non_goals"])
    lines.extend("- Constraint: " + plain(x) for x in brief["constraints"])
    lines.extend(capability_lines(run, plain))
    lines.extend(design_lines(run, plain, joined))
    lines.extend(["", "## Donor accounting", ""])
    for d in run["donors"]:
        lines.append("- " + plain(d["id"]) + " @ " + plain(d["revision"]) + ": " + plain(d["status"]) + " — " +
                     plain(d["reason"]) + ". Languages: " + joined(d["languages"]) + ". Scope: " + plain(d["scope"]) +
                     ". Blind spots: " + joined(d["blind_spots"]) + (
                         ". Risks: " + "; ".join(plain(r["code"]) + " " + plain(r["status"]) + " (" +
                                                 plain(r["evidence"]) + "; scope " + plain(r["scope"]) + ")"
                                                 for r in d["risks"]) if d.get("risks") else ""))
    lines.extend(["", "## Evidence", ""])
    for e in run["evidence"]:
        lines.append("- " + plain(e["id"]) + " [" + plain(e["kind"]) + "] " + plain(e["donor"]) + " " + plain(evidence_location(e)) +
                     " — " + plain(e["scope"]) +
                     " (limits: " + plain(e["limitations"]) + ")")
    if run.get("supporting_evidence"):
        lines.extend(["", "Supporting evidence (weaker than source snapshots):", ""])
        for e in run["supporting_evidence"]:
            where = e.get("url") or e.get("snapshot") or "no locator"
            lines.append("- " + plain(e["id"]) + " [" + plain(e["kind"]) + "] " + plain(where) +
                         (", retrieved " + plain(e["retrieved"]) if "retrieved" in e else "") + " — " + plain(e["scope"]) +
                         " (limits: " + plain(e["limitations"]) + ")")
    lines.extend(["", "## Lesson ledger", ""])
    for d in run["donors"]:
        clues = [x for x in run["discoveries"] if x["donor"] == d["id"]]
        if not clues:
            continue
        lines.extend(["### " + plain(d["id"]), ""])
        for x in clues:
            lines.extend(["- " + plain(x["direction"]) + " · " + plain(x["stage"]) + " · " + plain(x["disposition"]) +
                          " — " + plain(x["problem"]) + " → " + plain(x["mechanism"]),
                          "  - Invariant: " + plain(x["invariant"]) + "; assumptions: " + plain(x["assumptions"]),
                          "  - Need or hypothesis: " + plain(x["target_need"]) + "; falsifier: " + plain(x["falsifier"]),
                          "  - Evidence: " + joined(x["evidence"]) + "; rationale: " + plain(x["rationale"])])
        lines.append("")
    lines.extend(["## Contracts", ""])
    for c in run["candidates"]:
        rights = c["rights"]
        salvage = c.get("licence_salvage")
        if salvage:
            lines.extend(["### " + plain(c["id"]) + ": Build our own option", ""])
            if salvage["route"] == "blocked":
                lines.append("- Build our own blocked: " + plain(salvage["blocker"]) + " — " + plain(salvage["detail"]))
            else:
                lines.append("- Build our own (option, not selected reuse): " + plain(salvage["implementation_plan"]) +
                             "; acceptance " + plain(salvage["acceptance"]) +
                             "; negative control " + plain(salvage["negative_control"]))
        heading = "- Original candidate: " if salvage else "### " + plain(c["id"]) + ": "
        lines.extend([heading + plain(c["route"]) + "; design " + plain(c["phase"]) +
                      "; implementation " + plain(c["implementation"]), "",
                      "- Donor " + plain(c["donor"]) + ", unit " + plain(c["unit"]) + "; needs: " + joined(needs_of(c)),
                      "- Owner " + plain(c["owner"]) + "; caller " + plain(c["caller"]) + "; touches: " +
                      joined(c.get("touches", [])),
                      "- Contract: " + plain(c["contract"]) + "; intentional changes: " + plain(c["intentional_changes"]),
                      "- Closure: " + joined([closure_label(x) for x in c["closure"]]),
                      "- Seam (evidence: " + joined(c["seam"].get("evidence", [])) + "):"])
        lines.extend("  - " + plain(k) + ": " + plain(v) for k, v in c["seam"].items() if k != "evidence")
        lines.append("- Rights: " + plain(rights["status"]) + " / " + plain(rights["route"]) + " / " +
                     plain(rights.get("category", "category not recorded")) + " — " + plain(rights["license"]) +
                     "; unit " + plain(rights["unit"]) + "; obligations: " + joined(rights["obligations"]) +
                     "; evidence: " + joined(rights["evidence"]) + "; rationale: " + plain(rights["rationale"]))
        if is_code_route(c):
            lines.append("- Reuse donor code: requires clearance for this route and retained dependencies.")
        elif c["route"] == "reimplementation" and c.get("basis") == "idea":
            lines.append("- Build our own: independent implementation from the idea; no donor material copied.")
        if not is_code_route(c):
            lines.append("- Reuse donor code: none on this route.")
        deltas = c.get("deltas", [])
        if deltas:
            counts = collections.Counter(x["status"] for x in deltas)
            lines.append("- Semantic deltas: " + ", ".join(plain(k) + " " + str(v) for k, v in sorted(counts.items())))
            lines.extend("  - " + plain(x["dimension"]) + " (" + plain(x["status"]) + "): " +
                         plain(x.get("donor_semantics", "not recorded")) + " → " +
                         plain(x.get("target_semantics", "not recorded")) + "; conversion: " +
                         plain(x.get("conversion", "not recorded")) + "; test: " + plain(x.get("test", "not recorded"))
                         for x in deltas if x["status"] != "not-applicable")
        if c["route"] in PROTOCOL_ROUTES and c.get("protocol"):
            lines.append("- Protocol:")
            lines.extend("  - " + plain(k) + ": " + plain(v) for k, v in c["protocol"].items())
        lines.extend(["- Recovery: " + plain(c["recovery"]) + "; maintenance: " + plain(c["maintenance"]) +
                      "; update: " + plain(c["update_strategy"]),
                      "- Acceptance " + plain(c["acceptance"]) + "; negative control " + plain(c["negative_control"]) +
                      "; falsifier: " + plain(c["falsifier"]) + "; alternative: " + plain(c["alternative"]), ""])
    lines.extend(["## Requirement coverage", ""])
    for req in brief["requirements"]:
        covering = [c["id"] for c in selected if req["id"] in needs_of(c)]
        for entry in run.get("requirement_coverage", []):
            if entry["requirement"] == req["id"]:
                covering += [x for x in entry["by"] if x not in covering]
        lines.append("- " + plain(req["id"]) + ": " + (joined(covering) if covering else "not covered" if in_scope(req)
                                                        else plain(req["disposition"]) + " (not required)"))
    lines.extend(trace_lines(run, errors, plain, joined))
    lines.extend(["", "## Ownership", ""])
    lines.extend("- " + plain(x["key"]) + " → " + plain(x["owner"]) + ": " + plain(x["rationale"]) for x in run["ownership"])
    lines.extend(["", "## Interactions", ""])
    for x in run["interactions"]:
        lines.append("- " + " / ".join(plain(c) for c in x["components"]) + ": " + plain(x["status"]) + " — " +
                     plain(x["rationale"]) + " (test: " + plain(x.get("test", "none")) + "; evidence: " +
                     joined(x.get("evidence", [])) + ")")
    lines.extend("- " + plain(left) + " / " + plain(right) + ": independent (derived: declared touches are disjoint)"
                 for left, right in derived_independent_pairs(run))
    review = run["global_review"]
    lines.append("- Global review — cycles: " + plain(review["cycles"]) + "; shared versions: " +
                 plain(review["shared_versions"]) + "; resource budget: " + plain(review["resource_budget"]) +
                 "; higher-order: " + plain(review["higher_order"]))
    if run.get("discovery_searches"):
        lines.extend(["", "## Donor search", ""])
        for s in run["discovery_searches"]:
            lines.append("- " + plain(s["id"]) + " (" + plain(s["date"]) + ") " + plain(s["source"]) +
                         (" — query: " + plain(s["query"]) if "query" in s else "") + "; outcome: " +
                         plain(s.get("outcome", "not recorded")) + "; considered: " +
                         joined(s["considered"]) + "; chosen: " + joined(s.get("chosen", [])) + "; rejected: " +
                         joined(s.get("rejected", [])) + " — " + plain(s["reason"]))
    lines.extend(["", "## Alternatives and decision", ""])
    for a in run["alternatives"]:
        lines.append("- " + plain(a["kind"]) + " — " + plain(a["name"]) + ": " + plain(a["tradeoffs"]) +
                     " (evidence: " + joined(a["evidence"]) + ")" + (
                         "; dimensions: " + ", ".join(plain(d["name"]) + " " + plain(d["value"]) + " (" +
                                                      plain(d["direction"]) + " is better)" for d in a["dimensions"])
                         if a.get("dimensions") else ""))
    front = pareto_view(run["alternatives"])
    if front:
        lines.append("- Pareto set on " + joined(front["dimensions"]) + ": " +
                     joined(a["kind"] + " (" + a["name"] + ")" for a in front["front"]))
        lines.append("- Dominated: " + ("; ".join(plain(a["kind"]) + " (by " + plain(b["kind"]) + ")"
                                                  for a, b in front["dominated"]) or "none"))
        if run["decision"]["choice"] in {a["kind"] for a, _ in front["dominated"]}:
            lines.append("- Note: the decision chooses a dominated alternative (" + plain(run["decision"]["choice"]) +
                         "); its rationale must justify that.")
    lines.append("- Decision: " + plain(run["decision"]["choice"]) + ". " + plain(run["decision"]["rationale"]))
    if run.get("artifacts"):
        lines.extend(["", "## Product artifacts and provenance", ""])
        for a in run["artifacts"]:
            lines.append("- " + plain(a["path"]) + " [" + plain(a["origin"]) + "] parts: " + joined(a.get("candidates", [])) +
                         ("; donor unit " + plain(a["unit"]) if "unit" in a else "") + "; sha256 " + plain(a["sha256"][:12]))
    lines.extend(["", "## Tests and receipts", ""])
    for t in run["tests"]:
        lines.append("- " + plain(t["id"]) + " (" + plain(t["purpose"]) + "): " + plain(t["status"]) + "; oracle " +
                     plain(t["oracle"]) + ("; frozen" if t["frozen"] else "; NOT frozen") + " — " + plain(t["spec"]) +
                     ("; proves " + joined(t["requirements"]) if t.get("requirements") else ""))
        receipts = sorted((r for r in run["receipts"] if r["test"] == t["id"]), key=lambda r: r.get("sequence") or 0)
        for r in receipts:
            lines.append("  - receipt " + ("#" + plain(r["sequence"]) + " " if "sequence" in r else "") + plain(r["id"]) +
                         ": exit " + plain(r["exit_code"]) + "; cases " + plain(r["cases"]) + ", passed " + plain(r["passed"]) +
                         ", failed " + plain(r["failed"]) + ", skipped " + plain(r["skipped"]) +
                         ("; control detected" if r["control_detected"] else "") + "; raw " + plain(r["raw_output"]) +
                         ("; tested " + joined(x["path"] for x in r["artifacts"]) if r.get("artifacts") else ""))
    rv = run["review"]
    lines.extend(["", "## Review", "",
                  "- Author: " + plain(rv.get("author", "not recorded")) + "; reviewer: " + plain(rv["reviewer"]) +
                  "; independence: " + plain(rv.get("independence", "not recorded")) + "; disposition: " + plain(rv["disposition"]) +
                  "; saved report: " + (plain(rv["report"]["path"]) if rv.get("report") else "none")])
    lines.extend("- Finding: " + plain(x) for x in rv["findings"])
    lines.extend(["- Adjudication: " + plain(rv["adjudication"]), "", "## Unresolved", ""])
    lines.extend(("- " + plain(x) for x in run["unresolved"]) if run["unresolved"] else ["- none"])
    lines.append("")
    if include_record:
        record = encode(run).rstrip()
        fence = "`" * max(3, 1 + max((len(x) for x in re.findall(r"`+", record)), default=0))
        lines.extend(["## Full portable record", "", fence + "json", record, fence, ""])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="create an incomplete run; refuses replacement")
    p.add_argument("output", type=Path)
    p.add_argument("--decisions", type=Path, help="register queued donors from a local decisions manifest; no retrieval")
    p = sub.add_parser("inspect-python", help="static syntax inventory; no donor execution")
    p.add_argument("root", type=Path)
    p.add_argument("--revision", required=True)
    p.add_argument("--output", type=Path, required=True)
    # 0.3.1 seam helpers (scripts/seams.py): static reads only, labelled heuristic or static, never a combined score.
    p = sub.add_parser("inspect-js", help="heuristic JS/TS import scan (lexer-lite); no donor execution")
    p.add_argument("root", type=Path)
    p.add_argument("--revision", required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("seam-report", help="raw cut vector per unit from an inspect-python or inspect-js graph")
    p.add_argument("graph", type=Path)
    p.add_argument("--unit", action="append", required=True, help="graph file or folder; repeatable")
    p.add_argument("--entry", action="append", default=[], help="entrypoint file for reachability; repeatable")
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("provenance-lint", help="check stitched files' SPDX and donor-pin headers against a manifest")
    p.add_argument("dir", type=Path)
    p.add_argument("--manifest", type=Path, required=True)
    for name in ("check", "report", "handoff"):
        p = sub.add_parser(name)
        p.add_argument("run", type=Path)
        if name in ("report", "handoff"):
            p.add_argument("--output", type=Path, required=True)
        if name == "report":
            p.add_argument("--include-record", action="store_true", help="append the raw JSON record to the dossier")
        if name == "handoff":
            p.add_argument("--decisions", type=Path, help="optional original manifest; exact ID/URL joins only")
    p = sub.add_parser("check-lite", help="structure, checklist and file-hash check of a lite dossier")
    p.add_argument("dossier", type=Path)
    p = sub.add_parser("review-packet", help="write a conclusion-free packet for a fresh design reviewer")
    p.add_argument("run", type=Path)
    p.add_argument("--output", type=Path, required=True, help="new directory; never reused")
    p = sub.add_parser("stamp", help="fill missing file hashes into a NEW record or lite dossier (.md); recorded "
                                     "hashes are never rewritten")
    p.add_argument("run", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("scaffold-lite", help="write a lite dossier with numbered rows; it blocks until filled")
    p.add_argument("--output", type=Path, required=True)
    for flag in ("--donors", "--parts", "--requirements"):
        p.add_argument(flag, type=int, required=True)
    p.add_argument("--product", help="product name for the title")
    p = sub.add_parser("scaffold", help="add a candidate stub with placeholder seam and delta blocks to a NEW record")
    p.add_argument("run", type=Path)
    for flag in ("--donor", "--unit", "--route", "--id", "--output"):
        p.add_argument(flag, required=True, type=Path if flag == "--output" else str)
    p.add_argument("--source-language", help="defaults to the donor's first language")
    p.add_argument("--basis", choices=("code", "idea"), help="reimplementation only: rewritten from code, or from the idea")
    p = sub.add_parser("discover", help="shortlist boundaries from a Python or JS graph")
    p.add_argument("graph", type=Path)
    p.add_argument("--need", required=True)
    p.add_argument("--limit", type=int, default=6)
    p.add_argument("--report", action="store_true", help="include cut vectors in the same pass")
    p = sub.add_parser("discover-batch", help="share one inventory across up to 32 distinct needs")
    p.add_argument("graph", type=Path)
    p.add_argument("--need", action="append", required=True)
    p.add_argument("--limit", type=int, default=6)
    p.add_argument("--report", action="store_true")
    p.add_argument("--output", type=Path, help="save compact details to a new local file")
    p.add_argument("--previous", type=Path)
    p.add_argument("--previous-sha256")
    p = sub.add_parser("show-discovery", help="read a single need or unit from a saved discovery batch")
    p.add_argument("batch", type=Path)
    p.add_argument("--sha256", required=True)
    view = p.add_mutually_exclusive_group(required=True)
    view.add_argument("--need")
    view.add_argument("--unit")
    p = sub.add_parser("stage-edit", help="apply exact anchors to a new staged file")
    p.add_argument("source", type=Path)
    p.add_argument("spec", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("stage-symbol", help="edit a named function in a new file")
    p.add_argument("source", type=Path)
    p.add_argument("spec", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("extract-unit", help="review or stage a pinned import closure")
    p.add_argument("root", type=Path)
    p.add_argument("graph", type=Path)
    p.add_argument("--sha256", required=True)
    p.add_argument("--unit", action="append", required=True)
    p.add_argument("--output", type=Path)
    p = sub.add_parser("impact-plan", help="freeze complete subsets or reproducible addition orders")
    p.add_argument("--part", action="append", required=True)
    p.add_argument("--budget", type=int, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--pair", nargs=2, action="append", default=[], help="reserve a high-risk pair first")
    p = sub.add_parser("impact", help="compare paired ablations against baselines")
    p.add_argument("measurements", type=Path)
    p = sub.add_parser("audit-reads", help="plan or reconcile critical source reads")
    p.add_argument("run", type=Path)
    p.add_argument("--log", action="append", type=Path, default=[])
    p.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command in ("discover-batch", "show-discovery"):
            import discovery_batch
            try:
                result = discovery_batch.command(args)
            except (AttributeError, IndexError, KeyError, TypeError) as exc:
                raise ValueError("invalid discovery data: " + str(exc)) from exc
            print(encode(result), end="")
            return 0
        if args.command == "stage-symbol":
            import symbols
            print(encode(symbols.stage(args.source, load_json(args.spec), args.output)), end="")
            return 0
        if args.command == "extract-unit":
            import extraction
            result = extraction.extract(args.root, args.graph, args.sha256, args.unit, args.output)
            print(encode(result), end="")
            return 2 if result["status"] == "blocked" else 0
        if args.command == "impact-plan":
            import interactions
            print(encode(interactions.plan(args.part, args.budget, args.seed, args.pair)), end="")
            return 0
        if args.command in ("impact", "discover", "stage-edit"):
            import fit
            if args.command == "impact":
                result = fit.impact(load_json(args.measurements))
            elif args.command == "stage-edit":
                result = fit.stage(args.source, load_json(args.spec), args.output)
            else:
                result = fit.discover(load_json(args.graph), args.need, args.limit, args.report)
            print(encode(result), end="")
            return 0
        if args.command == "audit-reads":
            import source_review
            run = load_json(args.run)
            problems = record_schema_errors(run)
            if problems:
                raise ValueError(problems[0])
            proof, pending = source_review.audit(run, args.run.parent, args.log)
            result = dict(pending=pending, complete=len(proof["complete"]))
            if args.output:
                data = encode(proof).encode("utf-8")
                write_new_bytes(args.output, data)
                result["sha256"] = digest(data)
            print(encode(result), end="")
            return 2 if pending else 0
        if args.command == "check-lite":
            from lite_check import check_lite
            result = check_lite(args.dossier)
            print(encode(result), end="")
            return 0 if result["status"] == "lite-complete" else 2
        if args.command == "scaffold-lite" or (args.command == "stamp" and args.run.suffix.casefold() == ".md"):
            import lite_check
            if args.command == "stamp":
                result = lite_check.stamp_lite(args.run, args.output)
            else:
                result = lite_check.scaffold_lite(args.output, args.donors, args.parts, args.requirements, args.product)
            print(encode(result), end="")
            return 0 if result.get("ok", True) else 2
        if args.command in ("review-packet", "stamp", "scaffold"):
            import authoring
            if args.command == "review-packet":
                result = authoring.review_packet(args.run, args.output)
            elif args.command == "stamp":
                result = authoring.stamp(args.run, args.output)
            else:
                result = authoring.scaffold(args.run, args.output, donor=args.donor, unit=args.unit, route=args.route,
                                            ident=args.id, source_language=args.source_language, basis=args.basis)
            print(encode(result), end="")
            return 0 if result.get("ok", True) else 2
        if args.command == "init":
            run = skeleton()
            # 0.3: a new record carries the capability map and designs blocks; their presence switches the design
            # rules on, so records written before 0.3 keep their results (references/contracts.md, Designs).
            # 0.3.2: and an empty unknowns block, whose presence switches the requirement-trace rules on.
            run.update(capability_map=[], designs=[], unknowns=[])
            result = {"status": "created-incomplete", "path": str(args.output)}
            if args.decisions is not None:
                run["donors"] = decision_donors(args.decisions)
                run["unresolved"] = ["Populate brief, triage queued decisions, then inspect in-scope sources."]
                result["donors_registered"] = len(run["donors"])
            write_new(args.output, encode(run))
            print(encode(result), end="")
            return 0
        if args.command in ("inspect-js", "seam-report", "provenance-lint"):
            import seams
            if args.command == "provenance-lint":
                result = seams.provenance_lint(args.dir, args.manifest)
                print(encode(result), end="")
                return 0 if result["status"] == "provenance-consistent" else 2
            output = args.output.resolve()
            refuse_package(output)
            if output.exists():
                raise ValueError("output already exists; choose a new path: " + str(output))
            if args.command == "inspect-js":
                result = seams.inspect_js(args.root, args.revision)
                write_new(output, encode(result))
                print(encode({"status": "static-inventory", "label": result["label"], "nodes": len(result["nodes"]),
                              "edges": len(result["edges"]), "unresolved": len(result["unresolved"]),
                              "omissions": len(result["omissions"]), "qualified": False, "path": str(output)}), end="")
                return 0
            graph_path = args.graph.resolve()
            raw = read_bounded(graph_path)
            result = seams.seam_report(parse_json_bytes(raw), args.unit, args.entry, graph_path=str(graph_path),
                                       graph_sha256=digest(raw))
            write_new(output, encode(result))
            print(encode({"status": "seam-report", "label": result["label"], "units": len(result["units"]),
                          "path": str(output), "scope": "raw cut vectors and a Pareto view; no combined score; "
                                                        "hard blockers are the author's to judge"}), end="")
            return 0
        if args.command == "inspect-python":
            result = inspect_python(args.root, args.revision)
            write_new(args.output, encode(result))
            print(encode({"status": "static-inventory", "nodes": len(result["nodes"]),
                          "omissions": len(result["omissions"]), "qualified": False}), end="")
            return 0
        run = load_json(args.run)
        errors = check(run, args.run.parent)
        if args.command == "handoff":
            from synthesis_handoff import build_index
            index = build_index(run, args.run, errors, args.decisions)
            write_new(args.output, encode(index))
            print(encode({"status": index["status"], "path": str(args.output),
                          "scope": "Derived continuation index; no benefit or temporal freshness qualification"}), end="")
            return 2 if index["status"] == "blocked" else 0
        shape_errors = record_schema_errors(run)
        if args.command == "report":
            if shape_errors:
                print(encode({"status": "invalid-record", "errors": shape_errors}), end="")
                return 2
            write_new(args.output, report(run, errors, include_record=args.include_record, root=args.run.parent))
        impl = None if shape_errors else implementation_state(run)
        status = "design-blocked" if errors else "design-ready"
        if not errors and impl and impl["state"] != "design-mode":
            status += "; implementation-" + impl["state"]
        result = {"status": status, "scope": "record consistency; no semantic or live-agent qualification",
                  "errors": errors}
        if impl:
            result["implementation"] = impl["detail"]
        print(encode(result), end="")
        return 2 if errors else 0
    except (OSError, ValueError, KeyError, RecursionError) as exc:
        print(encode({"status": "error", "reason": str(exc)}), end="", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
