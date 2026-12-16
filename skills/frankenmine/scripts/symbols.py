"""Stage a single named function or rename a Python module function in a fresh file."""
import ast
import difflib
import io
import keyword
import re
import symtable
import tokenize

import frankenmine as fm
import seams


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def parse_python(text):
    try:
        compile(text, "<staged>", "exec", dont_inherit=True)
        return ast.parse(text)
    except (SyntaxError, OverflowError) as exc:
        raise ValueError("invalid Python: " + str(exc)) from exc


def python_unit(text, name):
    tree = parse_python(text)
    functions = [x for x in tree.body if isinstance(x, FUNCTIONS) and x.name == name]
    if len(functions) != 1:
        raise ValueError("expected one top-level Python function")
    target = functions[0]
    if any(isinstance(node, ast.Global) and name in node.names for node in ast.walk(tree)):
        raise ValueError("explicit global binding requires review")
    if target.decorator_list:
        raise ValueError("decorated bindings require explicit review")
    for stmt in tree.body:
        if stmt is target:
            continue
        # The symbol table covers compound assignments, imports, pattern captures and exception targets.
        snippet = ast.unparse(stmt)
        if snippet and name in snippet:
            try:
                table = symtable.symtable(snippet, "<statement>", "exec")
            except SyntaxError as exc:
                raise ValueError("cannot isolate binding") from exc
            if name in table.get_identifiers():
                symbol = table.lookup(name)
                if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace():
                    raise ValueError("ambiguous module binding")
    if any(isinstance(x, ast.ImportFrom) and any(a.name == "*" for a in x.names) for x in ast.walk(tree)):
        raise ValueError("star imports obscure bindings")
    signature = (type(target), ast.dump(target.args), ast.dump(target.returns) if target.returns else None,
                 tuple(ast.dump(p) for p in getattr(target, "type_params", ())))
    return target.lineno, target.end_lineno, signature


def rename_python(text, name, new, first):
    if not isinstance(new, str) or not new.isidentifier() or keyword.iskeyword(new) or not new.isascii():
        raise ValueError("invalid replacement identifier")
    tree = parse_python(text)
    lines = text.split("\n")
    spans = []
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.NAME and token.string == new:
            raise ValueError("replacement name already in use")
    tables = symtable.symtable(text, "<module>", "exec")
    children = {(t.get_lineno(), t.get_name()): t for t in tables.get_children()}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Global, ast.Nonlocal)) and name in node.names:
            raise ValueError("explicit global or nonlocal binding")
        if isinstance(node, ast.Name) and node.id in {"globals", "locals", "eval", "exec", "vars", "getattr"}:
            raise ValueError("dynamic lookup requires review")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.search(r"\b"+re.escape(name)+r"\b", node.value):
            raise ValueError("possible string reference requires review")
        if isinstance(node, ast.Attribute) and node.attr == name:
            raise ValueError("qualified reference requires review")
    # AST columns count UTF-8 bytes. Apply right-to-left so earlier offsets remain valid.
    def visit(node, table=None):
        if isinstance(node, FUNCTIONS) and table is None:
            if getattr(node, "type_params", []):
                raise ValueError("generic function needs type-aware review")
            local = children.get((node.lineno, node.name))
            if local is None:
                raise ValueError("unknown function scope")
            body = set(node.body)
            for child in ast.iter_child_nodes(node):
                visit(child, local if child in body else None)
            return
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp,
                             ast.GeneratorExp)):
            if any(isinstance(x, ast.Name) and x.id == name for x in ast.walk(node)):
                raise ValueError("nested reference requires review")
            return
        if isinstance(node, ast.Name) and node.id == name:
            if table is not None and not table.lookup(name).is_global():
                return
            if not isinstance(node.ctx, ast.Load):
                raise ValueError("module name rebound")
            spans.append((node.lineno, node.col_offset))
        for child in ast.iter_child_nodes(node):
            visit(child, table)

    visit(tree)
    match = re.match(r"(?:async\s+)?def\s+([A-Za-z_]\w*)\b", lines[first-1])
    if not match or match[1] != name:
        raise ValueError("unsupported function header")
    spans.append((first, match.start(1)))
    for line, col in sorted(spans, reverse=True):
        raw = lines[line-1].encode()
        if raw[col:col+len(name.encode())] != name.encode():
            raise ValueError("ambiguous Unicode identifier")
        lines[line-1] = (raw[:col] + new.encode() + raw[col+len(name.encode()):]).decode()
    return "\n".join(lines), sorted(line for line, _ in spans)


def javascript_unit(text, name):
    # Lexer-lite identifies declarations only. Require an isolated, braced, named function.
    tokens = seams.Lexer(text).run()
    stack = []
    for token in tokens:
        if token.kind == "punct" and token.value in "([{":
            stack.append(token.value)
        elif token.kind == "punct" and token.value in ")]}":
            if not stack or stack.pop() != {")": "(", "]": "[", "}": "{"}[token.value]:
                raise ValueError("unbalanced delimiters")
    if stack:
        raise ValueError("unbalanced delimiters")
    statements = seams.statements(tokens)
    matches = [s for s in statements if seams.classify(s)[1] == name]
    if len(matches) != 1:
        raise ValueError("expected a unique JS/TS declaration")
    stmt = matches[0]
    first, last = stmt[0].line, stmt[-1].line
    if any(s is not stmt and s[0].line <= last and s[-1].line >= first for s in statements):
        raise ValueError("shared statement lines")
    if not re.match(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+" + re.escape(name) +
                    r"\s*\(", text.split("\n")[first-1]):
        raise ValueError("expected an isolated named JS/TS function")
    braces = [i for i, t in enumerate(stmt) if not t.depth and seams.is_punct(t, "{")]
    if len(braces) != 1 or not seams.is_punct(stmt[-1], "}") or stmt[-1].depth:
        raise ValueError("ambiguous function body")
    return first, last, [(t.kind, t.value) for t in stmt[:braces[0]]]


def stage(source, spec, output):
    raw = fm.read_bounded(source)
    if not isinstance(spec, dict) or fm.digest(raw) != spec.get("sha256") or source.suffix != output.suffix:
        raise ValueError("stale base or wrong output language")
    name, contract = spec.get("symbol"), spec.get("contract")
    if not isinstance(name, str) or not name.isidentifier() or not isinstance(contract, str) or fm.text_issue(contract):
        raise ValueError("expected a symbol and concrete contract")
    if source.suffix != ".py" and source.suffix not in seams.JS_EXTENSIONS:
        raise ValueError("unsupported source language")
    py = source.suffix == ".py"
    resolve = python_unit if py else javascript_unit
    text = raw.decode("utf-8")
    if "\r" in text.replace("\r\n", "") or "\x00" in text:
        raise ValueError("unsupported source line endings or NUL")
    first, last, signature = resolve(text, name)
    lines = text.split("\n")
    if "rename" in spec and "replacement" not in spec and py:
        result, changed = rename_python(text, name, spec["rename"], first)
        after = resolve(result, spec["rename"])
    elif "rename" not in spec and isinstance(spec.get("replacement"), str):
        replacement = spec["replacement"].replace("\r\n", "\n").removesuffix("\n")
        if "\r" in replacement:
            raise ValueError("unsupported replacement line endings")
        start, end, _ = resolve(replacement, name)
        if start != 1 or end != len(replacement.split("\n")):
            raise ValueError("replacement must contain just the named declaration")
        eol = "\r\n" if lines[first-1].endswith("\r") else "\n"
        chunk = replacement.replace("\n", eol) + ("\r" if lines[last-1].endswith("\r") else "")
        result = "\n".join(lines[:first-1] + [chunk] + lines[last:])
        changed = [first]
        after = resolve(result, name)
    else:
        raise ValueError("choose one replacement or a Python rename")
    if after[2] != signature or after[0] != first:
        raise ValueError("public signature changed")
    data = result.encode("utf-8")
    if data == raw or len(data) > fm.LIMIT:
        raise ValueError("unchanged or oversized edit")
    fm.write_new_bytes(output, data)
    return dict(symbol=name, lines=[first, last], changed_starts=changed, contract=contract,
                base=fm.digest(raw), staged=fm.digest(data), syntax="compiled" if py else "heuristic only",
                scope="One file only. Check external callers, types, effects and behavior separately.",
                diff="".join(difflib.unified_diff(text.splitlines(True), result.splitlines(True),
                                                  str(source), str(output))))
