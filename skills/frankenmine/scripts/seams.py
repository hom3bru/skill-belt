"""Seam helpers (0.3.1): a heuristic JS/TS import scan, a raw cut vector per unit, and a provenance lint.

Standard library only. Nothing here imports, executes or fetches donor code: sources are read as bytes and
tokenized or parsed by `ast`. Every result is a static lower bound; see references/seam-playbook.md.
"""
from __future__ import annotations
import ast
import collections
import json
import os
from pathlib import Path
import platform
import posixpath
import re
import sys

import frankenmine as fm

JS_EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
PROBE_EXTENSIONS = (".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
# A TypeScript ESM import names the emitted file ('./x.js') while the source is './x.ts'.
EMITTED_SOURCE = {".js": (".ts", ".tsx"), ".jsx": (".tsx",), ".mjs": (".mts",), ".cjs": (".cts",)}
SKIPPED_DIRECTORIES = {".git", ".venv", "venv", "node_modules", "__pycache__"}
NODE_BUILTINS = {"assert", "async_hooks", "buffer", "child_process", "cluster", "console", "crypto", "dgram", "dns",
                 "events", "fs", "http", "http2", "https", "module", "net", "os", "path", "perf_hooks", "process",
                 "querystring", "readline", "stream", "string_decoder", "timers", "tls", "tty", "url", "util", "v8",
                 "vm", "worker_threads", "zlib"}
MAX_TEMPLATE_NESTING = 64
JS_LIMITS = ["Heuristic lexer-lite scan: comments, strings, template bodies and regex literals are skipped, ${} "
             "expressions are scanned; odd regex-versus-division cases and JSX text can still mislead it.",
             "Import bindings only: call sites and symbol identity are not resolved, so a shadowed name with the "
             "same spelling is not told apart; use a symbol-aware tool or verify each match by hand.",
             "Relative specifiers are probed with extension and index files; tsconfig.json compilerOptions.paths "
             "are read only from the scanned root, and 'extends', project references, package exports, "
             "package.json imports and bundler aliases are not followed.",
             "Computed and template specifiers stay unresolved (a template gets a glob); reachability is a lower "
             "bound. No rights clearance, complete closure or seam qualification is implied."]

# ---- JS/TS lexer-lite -------------------------------------------------------------------------------------------

Token = collections.namedtuple("Token", "kind value line depth nested")
REGEX_AFTER_NAMES = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do",
                     "else", "yield", "await", "export", "default", "extends"}
CONTINUING_NAMES = {"export", "import", "default", "new", "typeof", "void", "delete", "await", "yield", "in", "of",
                    "instanceof", "as", "satisfies", "extends", "implements", "case", "throw", "declare", "abstract",
                    "async", "function", "class", "const", "let", "var", "type", "interface", "enum", "namespace"}
NOT_STATEMENT_START = {"else", "catch", "finally", "as", "satisfies", "in", "of", "instanceof", "extends",
                       "implements", "from"}


class Lexer:
    """Tokenize JS/TS source without parsing it. Templates carry their ${} expressions as nested token lists."""

    def __init__(self, text):
        self.text, self.i, self.line = text, 0, 1
        if text.startswith("#!"):
            end = text.find("\n")
            self.i = len(text) if end < 0 else end

    def ident_char(self, ch):
        return ch.isalnum() or ch in "_$" or ord(ch) > 127

    def run(self, stop_on_brace=False, nesting=0):
        text, out, depth = self.text, [], 0
        while self.i < len(text):
            ch = text[self.i]
            if ch == "\n":
                self.line += 1
                self.i += 1
            elif ch in " \t\r\f\v﻿   ":
                self.i += 1
            elif text.startswith("//", self.i):
                end = text.find("\n", self.i)
                self.i = len(text) if end < 0 else end
            elif text.startswith("/*", self.i):
                end = text.find("*/", self.i + 2)
                end = len(text) if end < 0 else end + 2
                self.line += text.count("\n", self.i, end)
                self.i = end
            elif ch in "'\"":
                out.append(Token("string", self.string(ch), self.line, depth, None))
            elif ch == "`":
                line = self.line
                quasis, nested = self.template(nesting)
                out.append(Token("template", quasis, line, depth, nested))
            elif ch == "/" and self.regex_allowed(out):
                start_line = self.line
                if self.regex():
                    out.append(Token("regex", "", start_line, depth, None))
                else:
                    out.append(Token("punct", "/", start_line, depth, None))
                    self.i += 1
            elif ch.isdigit() or (ch == "." and self.i + 1 < len(text) and text[self.i + 1].isdigit()):
                start = self.i
                while self.i < len(text) and (text[self.i].isalnum() or text[self.i] in "._"):
                    self.i += 1
                out.append(Token("number", text[start:self.i], self.line, depth, None))
            elif self.ident_char(ch) or (ch == "#" and self.i + 1 < len(text) and self.ident_char(text[self.i + 1])):
                start = self.i
                self.i += 1
                while self.i < len(text) and self.ident_char(text[self.i]):
                    self.i += 1
                out.append(Token("name", text[start:self.i], self.line, depth, None))
            elif ch in "([{":
                out.append(Token("punct", ch, self.line, depth, None))
                depth += 1
                self.i += 1
            elif ch in ")]}":
                if ch == "}" and stop_on_brace and depth == 0:
                    self.i += 1
                    return out
                depth = max(0, depth - 1)
                out.append(Token("punct", ch, self.line, depth, None))
                self.i += 1
            else:
                out.append(Token("punct", ch, self.line, depth, None))
                self.i += 1
        return out

    def string(self, quote):
        text, start = self.text, self.i + 1
        self.i += 1
        while self.i < len(text):
            ch = text[self.i]
            if ch == "\\":
                if self.i + 1 < len(text) and text[self.i + 1] == "\n":
                    self.line += 1
                self.i += 2
            elif ch == quote:
                self.i += 1
                return re.sub(r"\\(.)", r"\1", text[start:self.i - 1], flags=re.S)
            elif ch == "\n":  # unterminated (often JSX text): stop at the line end
                return re.sub(r"\\(.)", r"\1", text[start:self.i], flags=re.S)
            else:
                self.i += 1
        return text[start:]

    def template(self, nesting):
        if nesting >= MAX_TEMPLATE_NESTING:
            raise ValueError("template literals nest deeper than " + str(MAX_TEMPLATE_NESTING))
        text, quasis, nested, part = self.text, [], [], []
        self.i += 1
        while self.i < len(text):
            ch = text[self.i]
            if ch == "\\":
                part.append(text[self.i:self.i + 2])
                self.line += text.count("\n", self.i, self.i + 2)
                self.i += 2
            elif ch == "`":
                self.i += 1
                quasis.append("".join(part))
                return quasis, nested
            elif text.startswith("${", self.i):
                quasis.append("".join(part))
                part = []
                self.i += 2
                nested.append(self.run(stop_on_brace=True, nesting=nesting + 1))
            else:
                if ch == "\n":
                    self.line += 1
                part.append(ch)
                self.i += 1
        quasis.append("".join(part))
        return quasis, nested

    def regex_allowed(self, out):
        if self.text.startswith(("//", "/*"), self.i):
            return False
        if not out:
            return True
        prev = out[-1]
        if prev.kind in ("number", "string", "template", "regex"):
            return False
        if prev.kind == "name":
            return prev.value in REGEX_AFTER_NAMES
        return prev.value not in (")", "]")

    def regex(self):
        text, j, in_class = self.text, self.i + 1, False
        while j < len(text):
            ch = text[j]
            if ch == "\n":
                return False
            if ch == "\\":
                j += 2
                continue
            if ch == "[":
                in_class = True
            elif ch == "]":
                in_class = False
            elif ch == "/" and not in_class:
                j += 1
                while j < len(text) and (text[j].isalnum() or text[j] == "_"):
                    j += 1
                self.i = j
                return True
            j += 1
        return False


def is_punct(token, value):
    return token is not None and token.kind == "punct" and token.value == value


def is_name(token, value=None):
    return token is not None and token.kind == "name" and (value is None or token.value == value)


def at(tokens, k):
    return tokens[k] if 0 <= k < len(tokens) else None


def specifier_of(token):
    """(specifier, glob, kind_suffix) for a string or template argument; None when computed."""
    if token is None:
        return None
    if token.kind == "string":
        return token.value, None, ""
    if token.kind == "template":
        if not token.nested:
            return token.value[0], None, ""
        return "${…}".join(token.value), "*".join(token.value), "-template"
    return None


def clause_names(tokens):
    """Imported (or re-exported) names: the exporter-side names, '*' for a namespace, 'default' for a default."""
    names, brace, k = [], 0, 0
    while k < len(tokens):
        t = tokens[k]
        if is_punct(t, "{"):
            brace += 1
        elif is_punct(t, "}"):
            brace -= 1
        elif is_punct(t, "*"):
            names.append("*")
            if is_name(at(tokens, k + 1), "as"):
                k += 2
        elif t.kind in ("name", "string") and t.value != "as":
            if brace:
                if t.kind == "name" and t.value == "type" and at(tokens, k + 1) is not None and \
                        at(tokens, k + 1).kind in ("name", "string") and at(tokens, k + 1).value != "as":
                    k += 1
                    continue
                names.append(t.value)
                if is_name(at(tokens, k + 1), "as"):
                    k += 2
            elif t.kind == "name":
                names.append("default")
        k += 1
    return names


def scan_clause(tokens, start, limit=2000):
    """From tokens[start], find `from <string>` at brace level 0. Returns (index of the string, clause) or None."""
    brace, k = 0, start
    while k < len(tokens) and k - start < limit:
        t = tokens[k]
        if is_name(t, "from") and brace == 0 and at(tokens, k + 1) is not None and at(tokens, k + 1).kind == "string":
            return k + 1, tokens[start:k]
        if is_punct(t, "{"):
            brace += 1
        elif is_punct(t, "}"):
            brace -= 1
            if brace < 0:
                return None
        elif t.kind == "punct" and t.value not in ("*", ","):
            return None
        elif t.kind not in ("name", "string", "punct"):
            return None
        elif brace == 0 and t.kind == "name" and k > start and is_punct(at(tokens, k - 1), "}"):
            return None  # `export { a } <newline> next` : a local export list, not a re-export
        k += 1
    return None


def find_imports(tokens, found):
    for k, t in enumerate(tokens):
        if t.kind == "template":
            for nested in t.nested:
                find_imports(nested, found)
            continue
        if t.kind != "name" or t.value not in ("import", "export", "require"):
            continue
        prev = at(tokens, k - 1)
        if is_punct(prev, ".") or is_name(prev, "function"):
            continue
        nxt = at(tokens, k + 1)
        if t.value == "require" or (t.value == "import" and is_punct(nxt, "(")):
            if not is_punct(nxt, "("):
                continue
            base = "require" if t.value == "require" else "dynamic"
            arg, close = at(tokens, k + 2), at(tokens, k + 3)
            spec = specifier_of(arg) if (is_punct(close, ")") or is_punct(close, ",")) else None
            if spec is None:
                found.append(dict(specifier=None, line=t.line, kind=base + "-computed", names=[]))
            else:
                edge = dict(specifier=spec[0], line=t.line, kind=base + spec[2], names=[])
                if spec[1] is not None:
                    edge["glob"] = spec[1]
                found.append(edge)
        elif t.value == "import":
            if nxt is None or is_punct(nxt, "."):
                continue
            if nxt.kind == "string":
                found.append(dict(specifier=nxt.value, line=t.line, kind="side-effect", names=[]))
                continue
            start, type_only = k + 1, False
            if is_name(nxt, "type") and not is_name(at(tokens, k + 2), "from") and not is_punct(at(tokens, k + 2), ","):
                start, type_only = k + 2, True
            kind = "type-import" if type_only else "import"
            # A phase keyword can also be a default binding. Inspect the following
            # tokens after comments have been removed, never the raw whitespace.
            if is_name(nxt, "defer") and is_punct(at(tokens, k + 2), "*"):
                start, kind = k + 2, "defer-import"
            elif (is_name(nxt, "source") and is_name(at(tokens, k + 2))
                  and is_name(at(tokens, k + 3), "from")):
                start, kind = k + 2, "source-import"
            hit = scan_clause(tokens, start)
            if hit:
                found.append(dict(specifier=tokens[hit[0]].value, line=t.line,
                                  kind=kind, names=clause_names(hit[1])))
        else:  # export … from
            start, type_only = k + 1, False
            if is_name(nxt, "type") and (is_punct(at(tokens, k + 2), "{") or is_punct(at(tokens, k + 2), "*")):
                start, type_only = k + 2, True
            elif not (is_punct(nxt, "{") or is_punct(nxt, "*")):
                continue
            hit = scan_clause(tokens, start)
            if hit:
                found.append(dict(specifier=tokens[hit[0]].value, line=t.line,
                                  kind="type-reexport" if type_only else "reexport", names=clause_names(hit[1])))
    return found


def ends_expression(token):
    if token.kind in ("number", "string", "template", "regex"):
        return True
    if token.kind == "name":
        return token.value not in CONTINUING_NAMES
    return token.value in (")", "]", "}")


def statements(tokens):
    """Top-level statements as token slices, by `;`, closing braces and line breaks (an ASI approximation)."""
    out, current, prev = [], [], None
    for t in tokens:
        if t.depth == 0 and prev is not None and current:
            start = False
            if is_punct(prev, ";"):
                start = True
            elif t.kind == "punct" and t.value in ".,?:=+-*/%&|^<>!([)]{};":  # `): { a: T } {` is one function
                start = False
            elif is_name(t) and t.value in NOT_STATEMENT_START:
                start = False
            elif is_punct(prev, "}") and prev.depth == 0:
                start = True
            elif t.line > prev.line and ends_expression(prev):
                start = True
            if start:
                out.append(current)
                current = []
        if not (t.depth == 0 and is_punct(t, ";")):
            current.append(t)
        elif current:
            out.append(current)
            current = []
        if t.depth == 0:
            prev = t
    if current:
        out.append(current)
    return out


DECLARATIONS = {"function", "class", "const", "let", "var", "interface", "enum", "declare", "namespace", "abstract"}


def classify(statement):
    """('declaration'|'import'|'export'|'directive'|'effect', declared name or None, mutable)"""
    first, second = statement[0], at(statement, 1)
    if is_name(first, "import"):
        return ("effect", None, False) if is_punct(second, "(") or is_punct(second, ".") else ("import", None, False)
    if is_name(first, "module") and is_punct(second, "."):
        return "export", None, False
    if is_name(first, "exports") and (is_punct(second, ".") or is_punct(second, "=")):
        return "export", None, False
    if first.kind == "string" and len(statement) == 1:
        return "directive", None, False
    lead = statement[1:] if is_name(first, "export") else statement
    if lead and is_name(lead[0], "default"):
        lead = lead[1:]
    while lead and is_name(lead[0]) and lead[0].value in ("declare", "abstract", "async"):
        lead = lead[1:]
    if lead and is_name(lead[0]) and (lead[0].value in DECLARATIONS or
                                      (lead[0].value in ("type", "module") and is_name(at(lead, 1)))):
        keyword = lead[0].value
        rest = [t for t in lead[1:] if not is_punct(t, "*")]
        name = rest[0].value if rest and rest[0].kind == "name" else None
        return "declaration", name, keyword in ("let", "var")
    if is_name(first, "export"):
        return "export", None, False
    return "effect", None, False


def js_effect_hints(tokens):
    hints = []
    kinds = {"localStorage": "persistence", "sessionStorage": "persistence", "indexedDB": "persistence",
             "writeFile": "persistence", "writeFileSync": "persistence", "appendFile": "persistence",
             "appendFileSync": "persistence", "createWriteStream": "persistence", "fetch": "network",
             "XMLHttpRequest": "network", "WebSocket": "network"}
    for k, t in enumerate(tokens):
        if t.kind != "name":
            continue
        if t.value in kinds and not is_punct(at(tokens, k + 1), ":"):
            hints.append(dict(line=t.line, kind=kinds[t.value], name=t.value,
                              scope="module" if t.depth == 0 else "function"))
        elif t.value == "process" and is_punct(at(tokens, k + 1), ".") and is_name(at(tokens, k + 2), "env"):
            hints.append(dict(line=t.line, kind="env", name="process.env",
                              scope="module" if t.depth == 0 else "function"))
    return hints


def strip_jsonc(text):
    out, k, in_string = [], 0, False
    while k < len(text):
        ch = text[k]
        if in_string:
            out.append(ch)
            if ch == "\\":
                out.append(text[k + 1:k + 2])
                k += 2
                continue
            if ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            out.append(ch)
        elif text.startswith("//", k):
            end = text.find("\n", k)
            k = len(text) if end < 0 else end
            continue
        elif text.startswith("/*", k):
            end = text.find("*/", k + 2)
            k = len(text) if end < 0 else end + 2
            continue
        elif ch == ",":
            rest = text[k + 1:].lstrip()
            rest = re.sub(r"^(//[^\n]*\n\s*|/\*.*?\*/\s*)+", "", rest, flags=re.S)
            if not rest[:1] in ("}", "]"):
                out.append(ch)
        else:
            out.append(ch)
        k += 1
    return "".join(out)


def read_tsconfig(root):
    path = root / "tsconfig.json"
    if not path.exists():
        return dict(status="absent"), []
    try:
        if fm.is_link(path):
            raise ValueError("tsconfig.json is a link")
        config = json.loads(strip_jsonc(fm.read_bounded(path).decode("utf-8-sig")))
        options = config.get("compilerOptions") or {}
        paths = options.get("paths") or {}
        base = posixpath.normpath(options.get("baseUrl") or ".")
        if not isinstance(paths, dict) or not all(isinstance(v, list) for v in paths.values()):
            raise ValueError("compilerOptions.paths is not an object of lists")
    except (OSError, ValueError, UnicodeError, AttributeError) as exc:
        return dict(status="unreadable: " + str(exc)), []
    status = dict(status="read", path="tsconfig.json", paths=len(paths), base=base,
                  extends_followed=False if "extends" in config else None)
    # Exact patterns first, then the longest prefix before '*', as TypeScript prefers the most specific match.
    ordered = sorted(paths.items(), key=lambda kv: ("*" in kv[0], -len(kv[0].split("*")[0])))
    return status, [(pattern, targets, base) for pattern, targets in ordered]


def inspect_js(root, revision):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("donor root is not a directory")
    sources, omissions = {}, []
    for directory, folders, files in os.walk(root, followlinks=False,
            onerror=lambda exc: omissions.append(str(exc.filename) + ": unreadable directory: " + str(exc))):
        keep = []
        for folder in sorted(folders):
            entry = Path(directory) / folder
            if folder in SKIPPED_DIRECTORIES or fm.is_link(entry):
                omissions.append(entry.relative_to(root).as_posix() + ": skipped directory/link")
            else:
                keep.append(folder)
        folders[:] = keep
        for filename in sorted(files):
            if not filename.endswith(JS_EXTENSIONS):
                continue
            path = Path(directory) / filename
            rel = path.relative_to(root).as_posix()
            if fm.is_link(path):
                omissions.append(rel + ": skipped link")
                continue
            try:
                sources[rel] = fm.read_bounded(path)
            except (OSError, ValueError) as exc:
                omissions.append(rel + ": " + type(exc).__name__ + ": " + str(exc))
    tsconfig, aliases = read_tsconfig(root)
    nodes, edges, unresolved = [], [], []
    for rel in sorted(sources):
        raw = sources[rel]
        try:
            tokens = Lexer(raw.decode("utf-8-sig")).run()
        except (UnicodeError, ValueError) as exc:
            omissions.append(rel + ": " + type(exc).__name__ + ": " + str(exc))
            continue
        effects, mutable, symbols = [], [], []
        for statement in statements(tokens):
            kind, name, is_mutable = classify(statement)
            if kind == "effect":
                effects.append(statement[0].line)
            elif kind == "declaration" and name:
                symbols.append(name)
                if is_mutable:
                    mutable.append(dict(name=name, line=statement[0].line))
        language = "typescript" if rel.endswith((".ts", ".tsx", ".mts", ".cts")) else "javascript"
        nodes.append(dict(id=rel, sha256=fm.digest(raw), revision=revision, lines=len(raw.splitlines()),
                          language=language, top_level_effects=effects, mutable_state=mutable, symbols=symbols,
                          effect_hints=js_effect_hints(tokens)))
        for found in find_imports(tokens, []):
            edge = dict(source=rel, target=None, specifier=found["specifier"], line=found["line"], relation="import",
                        kind=found["kind"], evidence="static", resolution="unresolved", names=found["names"])
            if "glob" in found:
                edge["glob"] = found["glob"]
            resolution, target, extra = resolve_js(rel, found, sources, root, aliases, tsconfig)
            edge.update(resolution=resolution, target=target, **extra)
            edges.append(edge)
            if resolution == "unresolved":
                unresolved.append({k: edge[k] for k in ("source", "specifier", "glob", "line", "kind", "reason")
                                   if k in edge})
    edges.sort(key=lambda e: (e["source"], e["line"], e["specifier"] or ""))
    return dict(schema_version="1.1", adapter="js-lexer-lite", label="heuristic",
                tool_version=platform.python_version(), revision=revision, root=str(root), tsconfig=tsconfig,
                nodes=nodes, edges=edges, unresolved=unresolved, omissions=omissions, limits=list(JS_LIMITS))


def probe(base, sources, root):
    candidates = [base]
    stem, ext = posixpath.splitext(base)
    candidates += [stem + alt for alt in EMITTED_SOURCE.get(ext, ())]
    candidates += [base + e for e in PROBE_EXTENSIONS] + [base + "/index" + e for e in PROBE_EXTENSIONS]
    for candidate in candidates:
        if candidate in sources:
            return "resolved", candidate
    path = root / base
    if base and path.is_file() and not fm.is_link(path):
        return "asset", base
    return None, None


def resolve_js(source, found, sources, root, aliases, tsconfig):
    spec = found["specifier"]
    if spec is None:
        return "unresolved", None, dict(reason="computed specifier")
    if "glob" in found:
        return "unresolved", None, dict(reason="dynamic template specifier; glob only")
    if spec.startswith(("./", "../")) or spec in (".", ".."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(source), spec))
        if base == ".." or base.startswith("../"):
            return "unresolved", None, dict(reason="escapes the scanned root")
        resolution, target = probe(base, sources, root)
        if resolution:
            return resolution, target, {}
        return "unresolved", None, dict(reason="relative target not found")
    if spec.startswith("/"):
        return "unresolved", None, dict(reason="absolute path specifier")
    for pattern, targets, base in aliases:
        if "*" in pattern:
            prefix, _, suffix = pattern.partition("*")
            if not (spec.startswith(prefix) and spec.endswith(suffix) and len(spec) >= len(prefix) + len(suffix)):
                continue
            star = spec[len(prefix):len(spec) - len(suffix)]
        elif spec != pattern:
            continue
        else:
            star = ""
        for target in targets:
            mapped = posixpath.normpath(posixpath.join(base, str(target).replace("*", star)))
            resolution, hit = probe(mapped, sources, root)
            if resolution:
                return resolution, hit, dict(via="tsconfig-paths")
        return "unresolved", None, dict(reason="path alias target not found")
    if spec.startswith("#"):
        return "unresolved", None, dict(reason="package imports map (package.json imports not read)")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", spec) and not spec.startswith("node:"):
        return "unresolved", None, dict(reason="URL or scheme specifier")
    if spec.startswith(("@/", "~")) or (spec.startswith("@") and "/" not in spec):
        reason = ("path alias (no matching tsconfig paths entry)" if tsconfig.get("status") == "read" else
                  "path alias (tsconfig paths not read)")
        return "unresolved", None, dict(reason=reason)
    if spec.startswith("node:"):
        return "external-package", spec, {}
    parts = spec.split("/")
    package = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
    return "external-package", package, {}


# ---- Python graph resolution and AST effects ---------------------------------------------------------------------

IO_CALLS = {"print", "input", "open"}
IO_METHODS = {"write_text", "write_bytes", "read_text", "read_bytes", "mkdir", "unlink", "touch", "rmdir"}
CALL_PREFIXES = (("os.environ", "env"), ("os.getenv", "env"), ("os.putenv", "env"),
                 ("requests.", "network"), ("httpx.", "network"), ("urllib.request.", "network"),
                 ("http.client.", "network"), ("socket.", "network"), ("aiohttp.", "network"),
                 ("subprocess.", "process"), ("os.system", "process"), ("os.popen", "process"),
                 ("os.exec", "process"), ("os.spawn", "process"), ("multiprocessing.", "process"),
                 ("shutil.", "io"), ("os.remove", "io"), ("os.unlink", "io"), ("os.makedirs", "io"),
                 ("os.mkdir", "io"), ("os.rename", "io"), ("os.replace", "io"), ("sys.stdout.", "io"),
                 ("sys.stderr.", "io"))
PERSISTENCE_CALLS = {"sqlite3.connect", "shelve.open", "pickle.dump", "json.dump", "dbm.open", "marshal.dump"}
DYNAMIC_IMPORTS = {"importlib.import_module", "__import__", "importlib.__import__"}
MUTATING_METHODS = {"append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault", "add",
                    "discard", "popitem", "appendleft", "sort", "reverse"}
MUTABLE_FACTORIES = {"list", "dict", "set", "defaultdict", "OrderedDict", "deque", "Counter",
                     "collections.defaultdict", "collections.OrderedDict", "collections.deque", "collections.Counter"}
MODULE_SIDE_EFFECT_KINDS = {"call", "io", "env", "network", "process", "persistence", "dynamic-import",
                            "dynamic-code", "top-level-statement"}
INIT_KINDS = {"decorator", "main-guard"}


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def call_kind(name, func):
    if name in DYNAMIC_IMPORTS:
        return "dynamic-import"
    if name in ("exec", "eval"):
        return "dynamic-code"
    if name in PERSISTENCE_CALLS:
        return "persistence"
    if name in IO_CALLS:
        return "io"
    for prefix, kind in CALL_PREFIXES:
        if name and (name == prefix.rstrip(".") or name.startswith(prefix)):
            return kind
    if isinstance(func, ast.Attribute) and func.attr in IO_METHODS:
        return "io"
    return None


def python_effects(tree):
    """Effects and init flags by AST walk; never imports or runs the module."""
    effects, symbols, globals_mutable, dynamic = [], [], set(), []

    def add(node, kind, name, scope):
        effects.append(dict(line=getattr(node, "lineno", 0), kind=kind, name=name, scope=scope))

    for statement in tree.body:
        targets = statement.targets if isinstance(statement, ast.Assign) else (
            [statement.target] if isinstance(statement, ast.AnnAssign) and statement.value is not None else [])
        for target in targets:
            if isinstance(target, ast.Name):
                symbols.append(target.id)
                value = statement.value
                if isinstance(value, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)) or (
                        isinstance(value, ast.Call) and dotted(value.func) in MUTABLE_FACTORIES):
                    globals_mutable.add(target.id)
                    add(statement, "mutable-global", target.id, "module")
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbols.append(statement.name)

    def visit(node, scope):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for decorator in node.decorator_list:
                if scope == "module":
                    add(decorator, "decorator", dotted(decorator.func if isinstance(decorator, ast.Call)
                                                       else decorator) or "<expression>", scope)
                visit(decorator, scope)
            inner = "function" if not isinstance(node, ast.ClassDef) else scope
            if not isinstance(node, ast.ClassDef):
                for default in node.args.defaults + node.args.kw_defaults:
                    if default is not None:
                        visit(default, scope)
            for child in node.body:
                visit(child, inner)
            return
        if isinstance(node, ast.Lambda):
            visit(node.body, "function")
            return
        if isinstance(node, ast.If) and scope == "module" and isinstance(node.test, ast.Compare) and \
                dotted(node.test.left) == "__name__":
            add(node, "main-guard", "__main__", scope)
            return
        if isinstance(node, ast.Global):
            for name in node.names:
                add(node, "global-write", name, scope)
        elif isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) and scope == "function":
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(target, (ast.Subscript, ast.Attribute)) and \
                        isinstance(target.value, ast.Name) and target.value.id in globals_mutable:
                    add(node, "shared-writer", target.value.id, scope)
        elif isinstance(node, ast.Subscript) and dotted(node.value) == "os.environ":
            add(node, "env", "os.environ", scope)
        elif isinstance(node, ast.Call):
            name = dotted(node.func)
            kind = call_kind(name, node.func)
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and \
                    node.func.value.id in globals_mutable and node.func.attr in MUTATING_METHODS and \
                    scope == "function":
                add(node, "shared-writer", node.func.value.id, scope)
            elif kind:
                add(node, kind, name or "<expression>", scope)
                if kind == "dynamic-import":
                    dynamic.append(dict(line=node.lineno, reason="dynamic import (" + name + ")"))
            elif scope == "module":
                add(node, "call", name or "<expression>", scope)
                for child in ast.iter_child_nodes(node):
                    if child is not node.func:
                        visit(child, scope)
                return
        for child in ast.iter_child_nodes(node):
            visit(child, scope)

    for statement in tree.body:  # recursion follows AST nesting depth, not file length
        visit(statement, "module")
    effects.sort(key=lambda e: (e["line"], e["kind"]))
    return effects, symbols, dynamic


def module_name(rel):
    parts = rel[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def resolve_python(graph):
    root = Path(graph["root"]) if graph.get("root") else None
    files = {n["id"]: n for n in graph["nodes"]}
    modules = {module_name(rel): rel for rel in files}
    tops = {name.split(".")[0] for name in modules if name}
    edges, external, unresolved, effects, symbols, status = {}, [], [], {}, {}, {}

    def link(source, target, kind, names, line):
        key = (source, target, kind)
        if key in edges:
            edges[key]["names"] += [n for n in names if n not in edges[key]["names"]]
        else:
            edges[key] = dict(source=source, target=target, kind=kind, names=list(names), line=line)

    def package_of(rel):
        name = module_name(rel)
        return name if rel.endswith("__init__.py") else name.rpartition(".")[0]

    for rel, node in files.items():
        data, status[rel] = None, "source-unavailable"
        try:
            # Re-read only the hashed bytes the graph recorded; a moved or changed source is reported, not trusted.
            data = fm.read_bounded(root / rel) if root is not None and not fm.is_link(root / rel) else None
            if data is not None and fm.digest(data) != node.get("sha256"):
                status[rel], data = "hash-mismatch", None
        except (OSError, ValueError):
            data = None
        if data is not None:
            try:
                effects[rel], symbols[rel], dynamic = python_effects(ast.parse(data, filename=rel))
                status[rel] = "read"
                for item in dynamic:
                    unresolved.append(dict(source=rel, specifier=None, line=item["line"], reason=item["reason"]))
            except (SyntaxError, ValueError, RecursionError) as exc:
                status[rel] = "unparsed: " + type(exc).__name__
    for edge in graph["edges"]:
        if edge.get("relation") != "import":
            continue
        source, target, line = edge["source"], edge["target"], edge.get("line", 0)
        own = package_of(source)
        level = len(target) - len(target.lstrip("."))
        module = target[level:]
        if level:
            base = own.split(".") if own else []
            if level - 1 > len(base):
                unresolved.append(dict(source=source, specifier=target, line=line,
                                       reason="relative import beyond the graph root"))
                continue
            base = base[:len(base) - (level - 1)]
            absolute = ".".join(base + ([module] if module else []))
        else:
            absolute = module
        names = edge.get("names")
        if absolute not in modules:
            if level or absolute.split(".")[0] in tops:
                unresolved.append(dict(source=source, specifier=target, line=line, reason="internal module not found"))
            else:
                package = absolute.split(".")[0]
                external.append(dict(source=source, package=package, line=line,
                                     stdlib=package in sys.stdlib_module_names))
            continue
        target_rel = modules[absolute]
        inside = own == absolute or own.startswith(absolute + ".")
        if names is None:  # `import a.b`
            if not inside:
                link(source, target_rel, "import", [], line)
        else:
            submodules = [n for n in names if absolute + "." + n in modules]
            attributes = [n for n in names if n not in submodules]
            for n in submodules:
                link(source, modules[absolute + "." + n], "import", [n], line)
            if attributes or not target_rel.endswith("__init__.py"):
                if not (inside and target_rel.endswith("__init__.py") and not attributes):
                    link(source, target_rel, "import", attributes, line)
            elif not inside:
                link(source, target_rel, "package-init", [], line)
        parts = absolute.split(".")
        for k in range(1, len(parts)):
            ancestor = ".".join(parts[:k])
            if ancestor in modules and not (own == ancestor or own.startswith(ancestor + ".")) and \
                    modules[ancestor] != target_rel:
                link(source, modules[ancestor], "package-init", [], line)
    return dict(files=files, edges=sorted(edges.values(), key=lambda e: (e["source"], e["target"], e["kind"])),
                external=external, unresolved=unresolved, assets=[], effects=effects, symbols=symbols,
                source_status=status)


def resolve_js_graph(graph):
    files = {n["id"]: n for n in graph["nodes"]}
    edges, external, unresolved, assets, effects, symbols = [], [], [], [], {}, {}
    for e in graph["edges"]:
        row = dict(source=e["source"], target=e.get("target"), kind=e["kind"], names=list(e.get("names", [])),
                   line=e.get("line", 0))
        if e["resolution"] == "resolved" and e.get("target") in files:
            edges.append(row)
        elif e["resolution"] == "external-package":
            package = e["target"]
            bare = package[5:] if package.startswith("node:") else package
            external.append(dict(source=e["source"], package=package, line=row["line"],
                                 stdlib=package.startswith("node:") or bare in NODE_BUILTINS))
        elif e["resolution"] == "asset":
            assets.append(row)
        else:
            unresolved.append(dict(source=e["source"], specifier=e.get("glob") or e.get("specifier"),
                                   line=row["line"], reason=e.get("reason", "unresolved")))
    for rel, node in files.items():
        found = [dict(line=line, kind="top-level-statement", name="statement", scope="module")
                 for line in node.get("top_level_effects", [])]
        found += [dict(line=m["line"], kind="mutable-global", name=m["name"], scope="module")
                  for m in node.get("mutable_state", [])]
        found += [dict(h) for h in node.get("effect_hints", [])]
        effects[rel] = sorted(found, key=lambda x: (x["line"], x["kind"]))
        symbols[rel] = list(node.get("symbols", []))
    return dict(files=files, edges=edges, external=external, unresolved=unresolved, assets=assets, effects=effects,
                symbols=symbols, source_status={rel: "graph" for rel in files})


def resolve_graph(graph):
    """Normalise a static graph to internal file edges, external packages, assets and unresolved edges."""
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list) or \
            not isinstance(graph.get("edges"), list):
        raise ValueError("not a Frankenmine static graph: nodes and edges lists are required")
    if graph.get("adapter") == "python-ast":
        return resolve_python(graph)
    return resolve_js_graph(graph)


# ---- seam-report ---------------------------------------------------------------------------------------------------

TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|__mocks__)/|(^|/)test_[^/]*\.py$|_test\.py$|"
                       r"\.(test|spec)\.[cm]?[jt]sx?$")
PARETO_METRICS = ("closure_files", "closure_loc", "external_packages", "ce", "unresolved_closure_edges",
                  "side_effects", "mutable_globals", "shared_writers", "scc_size")
HARD_BLOCKERS = ["rights", "unknown material behavior", "unknown state owner", "untestable requirement"]
REPORT_LIMITS = [
    "Raw labelled counts per unit, never one combined number: compare the vectors only after the hard blockers "
    "(rights, unknown material behavior, unknown state owner, untestable requirement), which this helper cannot "
    "judge.",
    "Static graph only: unresolved and dynamic edges make every closure and reachability a lower bound.",
    "The Pareto view compares raw counts for units of equal capability; capability coverage is the author's call.",
    "Effects are syntax-level flags (Python by AST, JS/TS by top-level statements and a few identifiers), not a "
    "behavior or state-ownership analysis."]


def strongly_connected(nodes, adjacency):
    """Iterative Tarjan: no recursion, so graph depth never meets the interpreter's recursion limit."""
    index, low, on_stack, stack, components, counter = {}, {}, set(), [], {}, 0
    for start in nodes:
        if start in index:
            continue
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        work = [(start, iter(adjacency.get(start, ())))]
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(adjacency.get(child, ()))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                members = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    members.append(member)
                    if member == node:
                        break
                component = sorted(members)
                for member in component:
                    components[member] = component
    return components


def reach(starts, adjacency):
    seen, queue = set(starts), collections.deque(sorted(starts))
    while queue:
        node = queue.popleft()
        for child in adjacency.get(node, ()):
            if child not in seen:
                seen.add(child)
                queue.append(child)
    return seen


def shortest_chain(starts, goals, adjacency):
    """Breadth-first shortest import chain from any start file to any goal file, or None."""
    parent = {s: None for s in sorted(starts)}
    queue = collections.deque(sorted(starts))
    while queue:
        node = queue.popleft()
        if node in goals:
            chain = []
            while node is not None:
                chain.append(node)
                node = parent[node]
            return list(reversed(chain))
        for child in adjacency.get(node, ()):
            if child not in parent:
                parent[child] = node
                queue.append(child)
    return None


def paths_from(starts, destinations, adjacency):
    """One deterministic breadth-first pass for all requested destination units."""
    pending = collections.defaultdict(list)
    for unit, members in destinations.items():
        for path in members:
            pending[path].append(unit)
    results = dict.fromkeys(destinations)
    remaining = len(results)
    parent = {s: None for s in sorted(starts)}
    queue = collections.deque(parent)
    while queue and remaining:
        node = queue.popleft()
        for unit in pending.get(node, ()):
            if results[unit] is not None:
                continue
            chain, step = [], node
            while step is not None:
                chain.append(step)
                step = parent[step]
            results[unit] = chain[::-1]
            remaining -= 1
        for other in adjacency.get(node, ()):
            if other not in parent:
                parent[other] = node
                queue.append(other)
    return results


def unit_files(unit, files):
    if unit not in files:
        unit = unit.replace("\\", "/")
    if unit in files:
        return [unit]
    prefix = unit.rstrip("/") + "/"
    found = sorted(f for f in files if f.startswith(prefix))
    if not found:
        raise ValueError("unit is neither a file nor a folder of the graph: " + unit)
    return found


def seam_report(graph, units, entries=(), graph_path=None, graph_sha256=None, *, resolved=None,
                comparisons=None):
    if resolved is None:
        resolved = resolve_graph(graph)
    files = resolved["files"]
    if not units:
        raise ValueError("name at least one --unit")
    for entry in entries:
        if entry not in files:
            raise ValueError("entry is not a file of the graph: " + entry)
    forward, backward = collections.defaultdict(list), collections.defaultdict(list)
    for e in resolved["edges"]:
        forward[e["source"]].append(e["target"])
        backward[e["target"]].append(e["source"])
    for table in (forward, backward):
        for key in table:
            table[key] = sorted(set(table[key]))
    components = strongly_connected(sorted(files), forward)
    tests = {f for f in files if TEST_PATH.search(f)}
    # Keep original edge order even for a directory containing several files.
    inbound, outbound = collections.defaultdict(list), collections.defaultdict(list)
    for pos, edge in enumerate(resolved["edges"]):
        inbound[edge["target"]].append(pos)
        outbound[edge["source"]].append(pos)

    def crossing(index, members, opposite):
        positions = sorted(i for path in members for i in index[path])
        return [resolved["edges"][i] for i in positions if resolved["edges"][i][opposite] not in members]

    out_external = collections.defaultdict(list)
    for x in resolved["external"]:
        out_external[x["source"]].append(x)
    out_unresolved, out_assets, out_internal = (collections.defaultdict(list), collections.defaultdict(list),
                                                collections.Counter())
    for x in resolved["unresolved"]:
        out_unresolved[x["source"]].append(x)
    for x in resolved["assets"]:
        out_assets[x["source"]].append(x["target"])
    for e in resolved["edges"]:
        out_internal[e["source"]] += 1
    report_units, sets = [], {}
    for unit in units:
        members = unit_files(unit, files)
        member_set = set(members)
        sets[unit] = member_set
        closure = sorted(reach(members, forward))
        incoming = crossing(inbound, member_set, "source")
        outgoing = crossing(outbound, member_set, "target")
        externals = [x for f in members for x in out_external[f]]
        closure_external = {x["package"]: x["stdlib"] for f in closure for x in out_external[f]}
        unresolved_unit = [x for f in members for x in out_unresolved[f]]
        unresolved_closure = [x for f in closure for x in out_unresolved[f]]
        closure_edges = sum(out_internal[f] + len(out_external[f]) + len(out_unresolved[f]) + len(out_assets[f])
                            for f in closure)
        dependents_direct = sorted({e["source"] for e in incoming})
        dependents = sorted(reach(members, backward) - member_set)
        effects = [dict(file=f, **x) for f in members for x in resolved["effects"].get(f, [])]
        effects.sort(key=lambda x: (x["file"], x["line"], x["kind"]))
        scc_members = sorted({m for f in members for m in components.get(f, [f]) if len(components.get(f, [f])) > 1 or
                              f in forward.get(f, [])})
        interface = sorted({n for e in incoming for n in e["names"]})
        ce_internal = len({e["target"] for e in outgoing})
        ce_external = len({x["package"] for x in externals})
        ca = len(dependents_direct)
        ce = ce_internal + ce_external
        orphans = [f for f in members if not forward.get(f) and not backward.get(f) and not out_external[f] and
                   not out_unresolved[f] and not out_assets[f]]
        if not entries:
            reachable = dict(status="not-run", reason="no --entry given")
        else:
            chain = shortest_chain(entries, member_set, forward)
            reachable = dict(status="reachable", chain=chain) if chain else dict(status="unreachable")
        unavailable = sorted(f for f in closure if resolved["source_status"].get(f) not in ("read", "graph"))
        vector = dict(
            closure_files=len(closure),
            closure_symbols=sum(len(resolved["symbols"].get(f, [])) for f in closure),
            closure_loc=sum(files[f].get("lines", 0) for f in closure),
            external_packages=len(closure_external),
            third_party_packages=sum(1 for stdlib in closure_external.values() if not stdlib),
            in_edges=len(incoming), out_edges=len(outgoing), ca=ca, ce=ce, ce_internal=ce_internal,
            ce_external=ce_external, instability=round(ce / (ca + ce), 4) if ca + ce else None,
            unresolved_edges=len(unresolved_unit), unresolved_closure_edges=len(unresolved_closure),
            coverage=round((closure_edges - len(unresolved_closure)) / closure_edges, 4) if closure_edges else None,
            scc_size=max(len(components.get(f, [f])) for f in members),
            interface_names=len(interface),
            mutable_globals=sum(1 for x in effects if x["kind"] == "mutable-global"),
            shared_writers=sum(1 for x in effects if x["kind"] in ("shared-writer", "global-write")),
            persistence=sum(1 for x in effects if x["kind"] == "persistence"),
            side_effects=sum(1 for x in effects if x["kind"] in MODULE_SIDE_EFFECT_KINDS and x["scope"] == "module"),
            init_flags=sum(1 for x in effects if x["kind"] in INIT_KINDS),
            tests_direct=len([f for f in dependents_direct if f in tests]),
            tests_transitive=len([f for f in dependents if f in tests]))
        review = []
        if unresolved_closure:
            review.append("unresolved or dynamic edges in the closure: reachability is a lower bound")
        if scc_members:
            review.append("import cycle: take the whole strongly connected set or introduce a seam to break it")
        if vector["side_effects"] or vector["init_flags"]:
            review.append("module-level effects or init flags: check initialization order and registration")
        if vector["mutable_globals"] or vector["shared_writers"]:
            review.append("module state with writers: name its one owner before stitching")
        if unavailable:
            review.append("source not re-read (moved, changed or unparsed): effects are missing for " +
                          ", ".join(unavailable))
        if not vector["tests_transitive"]:
            review.append("no test imports this unit: freeze independent acceptance tests first")
        report_units.append(dict(
            unit=unit, files=members, vector=vector,
            closure=dict(files=closure, loc=vector["closure_loc"], assets=sorted({a for f in closure
                                                                                 for a in out_assets[f]})),
            external_packages=[dict(name=k, stdlib=v) for k, v in sorted(closure_external.items())],
            dependents=dict(direct=dependents_direct, transitive=dependents),
            boundary=dict(incoming=sorted(incoming, key=lambda e: (e["source"], e["target"])),
                          outgoing=sorted(outgoing, key=lambda e: (e["source"], e["target"])),
                          external=sorted(externals, key=lambda x: (x["source"], x["package"])),
                          unresolved=unresolved_unit),
            interface=interface,
            scc=dict(members=scc_members, in_cycle=bool(scc_members)),
            orphan_files=orphans, reachable_from_entry=reachable, effects=effects,
            tests=dict(direct=[f for f in dependents_direct if f in tests],
                       transitive=[f for f in dependents if f in tests]),
            review=review))
    # Only build paths between units compared together. A union-wide Pareto
    # ranking could hide a candidate that is relevant to one particular need.
    by_unit = {u["unit"]: u for u in report_units}
    requested = collections.defaultdict(dict)
    for group in comparisons if comparisons is not None else [units]:
        for a in group:
            for b in group:
                if a != b:
                    requested[a][b] = sets[b]
    paths = {a: paths_from(sets[a], targets, forward) for a, targets in requested.items()}

    def comparison(group):
        chains = []
        for a in group:
            for b in group:
                if a == b:
                    continue
                chains.append({"from": a, "to": b, "chain": paths[a][b]})
        return _compare_units(graph, resolved, [by_unit[u] for u in group], chains, graph_path, graph_sha256)

    if comparisons is not None:
        return [comparison(group) if group else None for group in comparisons]
    return comparison(units)


def _compare_units(graph, resolved, report_units, chains, graph_path, graph_sha256):
    files = resolved["files"]
    dominated = {}
    for a in report_units:
        for b in report_units:
            va, vb = a["vector"], b["vector"]
            if a is not b and all(vb[m] <= va[m] for m in PARETO_METRICS) and \
                    any(vb[m] < va[m] for m in PARETO_METRICS):
                dominated.setdefault(a["unit"], []).append(b["unit"])
    result = dict(format="frankenmine-seam-report-1", label=graph.get("label", "static"),
                  adapter=graph.get("adapter"), revision=graph.get("revision"), tool_version=platform.python_version(),
                  units=report_units, chains=chains,
                  pareto=dict(metrics=list(PARETO_METRICS), lower_is_better=True,
                              non_dominated=[u["unit"] for u in report_units if u["unit"] not in dominated],
                              dominated_by=dominated),
                  hard_blockers_not_judged=list(HARD_BLOCKERS),
                  coverage=dict(graph_files=len(files), graph_omissions=len(graph.get("omissions", [])),
                                unresolved_edges=len(resolved["unresolved"])),
                  limits=list(REPORT_LIMITS))
    if graph_path is not None:
        result.update(graph=graph_path, graph_sha256=graph_sha256)
    return result


# ---- provenance-lint ---------------------------------------------------------------------------------------------

HEADER_KEYS = ("SPDX-License-Identifier", "SPDX-FileCopyrightText", "Frankenmine-Donor", "Frankenmine-Commit",
               "Frankenmine-Original-Path", "Frankenmine-Modified")
HEADER_LINE = re.compile(r"^\s*(?:#+|//+|/\*+|\*+|--|<!--|;+)?\s*([A-Za-z][A-Za-z-]*):\s*(.*?)\s*(?:\*/|-->)?\s*$")
MANIFEST_FIELDS = (("Frankenmine-Donor", "donor"), ("Frankenmine-Commit", "commit"),
                   ("Frankenmine-Original-Path", "original_path"), ("SPDX-License-Identifier", "license"))


def header_of(data):
    found = {}
    for line in data.decode("utf-8", "replace").splitlines()[:40]:
        match = HEADER_LINE.match(line)
        if match and match.group(1) in HEADER_KEYS and match.group(1) not in found:
            found[match.group(1)] = match.group(2)
    return found


def provenance_lint(folder, manifest_path):
    folder, manifest_path = Path(folder).resolve(), Path(manifest_path).resolve()
    if not folder.is_dir():
        raise ValueError("stitched folder is not a directory: " + str(folder))
    manifest = fm.load_json(manifest_path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("pin manifest needs a files list")
    entries = {row["path"]: row for row in manifest["files"] if isinstance(row, dict) and "path" in row}
    notices = {row["path"]: row for row in manifest.get("notices", []) if isinstance(row, dict) and "path" in row}
    problems, present, checked = [], {}, 0
    for directory, folders, names in os.walk(folder, followlinks=False):
        for name in sorted(list(folders)):
            if fm.is_link(Path(directory) / name):
                problems.append((Path(directory) / name).relative_to(folder).as_posix() + ": link not followed")
                folders.remove(name)
        for name in sorted(names):
            path = Path(directory) / name
            if path.resolve() == manifest_path:
                continue
            rel = path.relative_to(folder).as_posix()
            if fm.is_link(path):
                problems.append(rel + ": link not followed")
                continue
            present[rel] = fm.read_bounded(path)
    for rel in sorted(present):
        data = present[rel]
        if rel in notices or posixpath.basename(rel).upper().startswith(("LICENSE", "NOTICE", "COPYING")):
            continue
        if rel.endswith(".license") and rel[:-len(".license")] in present:
            continue  # a REUSE-style sidecar is checked as its subject's header
        checked += 1
        # A file that cannot hold comments (JSON, images) carries its header in a `<file>.license` sidecar.
        header = header_of(present.get(rel + ".license", data))
        for key in HEADER_KEYS:
            if not header.get(key):
                problems.append(rel + ": missing " + key)
        if header.get("Frankenmine-Commit") and not re.fullmatch(r"[0-9a-f]{40}", header["Frankenmine-Commit"]):
            problems.append(rel + ": Frankenmine-Commit must be a full 40-hex commit")
        entry = entries.get(rel)
        if entry is None:
            problems.append(rel + ": stitched file has no manifest entry")
            continue
        if entry.get("sha256") != fm.digest(data):
            problems.append(rel + ": sha256 does not match the manifest")
        for key, field in MANIFEST_FIELDS:
            if header.get(key) and entry.get(field) != header[key]:
                problems.append(rel + ": " + key + " disagrees with the manifest")
    for rel in sorted(entries):
        if rel not in present:
            problems.append(rel + ": manifest entry has no file")
    for rel, row in sorted(notices.items()):
        if rel not in present:
            problems.append(rel + ": notice listed in the manifest is missing")
        elif row.get("sha256") != fm.digest(present[rel]):
            problems.append(rel + ": notice sha256 does not match the manifest")
    return dict(status="provenance-consistent" if not problems else "provenance-problems", folder=str(folder),
                manifest=str(manifest_path), files_checked=checked, problems=problems,
                scope="Header and hash consistency only; not a licence ruling, authorship proof or clean-room claim")
