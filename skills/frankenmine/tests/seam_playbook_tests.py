"""0.3.1 authored controls for the seam playbook and standard-library helpers.

Only authored fixtures and this package helper run; writes stay under the caller results directory.
Written red first against bc160a5 (0.3.0).
"""
import collections
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import traceback
import zipfile

from fixture_builder import PACKAGE, fm, make_run, accept_review

SCRIPT = PACKAGE / "scripts" / "frankenmine.py"
FIXTURES = PACKAGE / "tests" / "fixtures" / "seams"
sys.path.insert(0, str(PACKAGE / "scripts"))

# Hand-labelled import edges of the JS/TS fixture: (source, specifier or glob, kind, target or None).
JS_EDGES = [
    ("src/index.ts", "./parser.js", "import", "src/parser.ts"),
    ("src/index.ts", "./types", "type-import", "src/types.ts"),
    ("src/index.ts", "./polyfill", "side-effect", "src/polyfill.js"),
    ("src/index.ts", "./barrel", "import", "src/barrel/index.ts"),
    ("src/index.ts", "./component", "import", "src/component.tsx"),
    ("src/index.ts", "./cycle/a", "import", "src/cycle/a.ts"),
    ("src/index.ts", "./dynamic.mjs", "import", "src/dynamic.mjs"),
    ("src/index.ts", "./legacy.cjs", "require", "src/legacy.cjs"),
    ("src/index.ts", "node:fs", "import", "node:fs"),
    ("src/index.ts", "@scope/pkg/sub", "import", "@scope/pkg"),
    ("src/index.ts", "./does-not-exist", "import", None),
    ("src/index.ts", "#internal/thing", "import", None),
    ("src/index.ts", "@/lib/alias", "import", None),
    ("src/index.ts", "./regex.js", "import", "src/regex.js"),
    ("src/index.ts", "./shadow", "import", "src/shadow.ts"),
    ("src/index.ts", "./decorated", "import", "src/decorated.ts"),
    ("src/parser.ts", "./lexer", "import", "src/lexer.ts"),
    ("src/parser.ts", "./types", "type-import", "src/types.ts"),
    ("src/lexer.ts", "./types", "type-import", "src/types.ts"),
    ("src/barrel/index.ts", "./a", "reexport", "src/barrel/a.ts"),
    ("src/barrel/index.ts", "./b", "reexport", "src/barrel/b.ts"),
    ("src/barrel/index.ts", "./c", "type-reexport", "src/barrel/c.ts"),
    ("src/barrel/index.ts", "./d", "reexport", "src/barrel/d.ts"),
    ("src/component.tsx", "react", "import", "react"),
    ("src/component.tsx", "./component.module.css", "import", "src/component.module.css"),
    ("src/component.tsx", "../assets/logo.svg", "import", "assets/logo.svg"),
    ("src/cycle/a.ts", "./b", "import", "src/cycle/b.ts"),
    ("src/cycle/b.ts", "./a", "import", "src/cycle/a.ts"),
    ("src/dynamic.mjs", "./lazy.mjs", "dynamic", "src/lazy.mjs"),
    ("src/dynamic.mjs", "./inside-template.mjs", "dynamic", "src/inside-template.mjs"),
    ("src/dynamic.mjs", "./locales/*.json", "dynamic-template", None),
    ("src/dynamic.mjs", "./plain-template.mjs", "dynamic", "src/plain-template.mjs"),
    ("src/dynamic.mjs", None, "dynamic-computed", None),
    ("src/legacy.cjs", "path", "require", "path"),
    ("src/legacy.cjs", "./helper.cjs", "require", "src/helper.cjs"),
    ("src/legacy.cjs", None, "require-computed", None),
    ("src/regex.js", "./helper.cjs", "require", "src/helper.cjs"),
    ("src/shadow.ts", "./money", "import", "src/money.ts"),
    ("src/__tests__/parser.test.ts", "../parser", "import", "src/parser.ts"),
    ("src/__tests__/parser.test.ts", "node:assert", "import", "node:assert"),
    ("src/decorated.ts", "./registry", "import", "src/registry.ts"),
]
# Text that looks like an import but sits in a comment, string, template body or regex, or is not a module load.
JS_DECOYS = ("comment-only", "block-comment", "also-a-comment", "string-only", "not-an-import", "also-not",
             "template-text-only", "nope", "x", "y", "react twice")
JS_REASONS = {"./does-not-exist": "relative target not found",
              "#internal/thing": "package imports map (package.json imports not read)",
              "@/lib/alias": "path alias (tsconfig paths not read)",
              "./locales/*.json": "dynamic template specifier; glob only"}
PATHS_EDGES = [("src/main.ts", "@/lib/x", "import", "src/lib/x.ts"),
               ("src/main.ts", "@lib", "import", "src/lib/index.ts"),
               ("src/main.ts", "@/missing/y", "import", None),
               ("src/main.ts", "zod", "import", "zod")]
# Hand-labelled internal module edges of the Python fixture after resolution: (source, target, kind).
PY_EDGES = [("shop/__init__.py", "shop/registry.py", "import"),
            ("shop/cart.py", "shop/pricing.py", "import"),
            ("shop/cart.py", "shop/models.py", "import"),
            ("shop/pricing.py", "shop/cart.py", "import"),
            ("main.py", "shop/cart.py", "import"),
            ("main.py", "shop/__init__.py", "package-init"),
            ("tests/test_cart.py", "shop/cart.py", "import"),
            ("tests/test_cart.py", "shop/__init__.py", "package-init")]
PY_EXTERNAL = {("shop/registry.py", "os"), ("shop/cart.py", "json"), ("shop/pricing.py", "decimal"),
               ("shop/pricing.py", "requests"), ("shop/models.py", "dataclasses"), ("dyn.py", "importlib")}
PY_EFFECTS = {
    "shop/models.py": [(3, "io", "print", "module"), (6, "decorator", "dataclass", "module")],
    "shop/registry.py": [(3, "mutable-global", "HANDLERS", "module"), (4, "env", "os.environ.get", "module"),
                         (9, "shared-writer", "HANDLERS", "function"), (15, "global-write", "DEBUG", "function"),
                         (17, "shared-writer", "HANDLERS", "function")],
    "shop/__init__.py": [(4, "call", "register", "module")],
    "shop/pricing.py": [(13, "network", "requests.get", "function")],
    "main.py": [(8, "main-guard", "__main__", "module")],
    "dyn.py": [(5, "dynamic-import", "importlib.import_module", "function")],
    "shop/cart.py": [], "orphan.py": []}
VECTOR_KEYS = ("closure_files", "closure_symbols", "closure_loc", "external_packages", "third_party_packages",
               "in_edges", "out_edges", "ca", "ce", "ce_internal", "ce_external", "instability",
               "unresolved_edges", "unresolved_closure_edges", "coverage", "scc_size", "interface_names",
               "mutable_globals", "shared_writers", "persistence", "side_effects", "init_flags",
               "tests_direct", "tests_transitive")


def flat(text):
    return " ".join(text.split()).casefold()


def section(text, heading_pattern):
    match = re.search(r"^## (" + heading_pattern + r")[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
    return flat(match.group(2)) if match else ""


def helper():
    try:
        import seams
    except ImportError as exc:
        raise AssertionError("scripts/seams.py is missing: " + str(exc))
    return seams


def edge_key(e):
    return (e["source"], e.get("glob") or e.get("specifier"), e["kind"], e.get("target"))


def precision_recall(found, expected):
    got, want = collections.Counter(found), collections.Counter(expected)
    tp = sum((got & want).values())
    result = dict(tp=tp, fp=sum(got.values()) - tp, fn=sum(want.values()) - tp,
                  precision=tp / sum(got.values()) if got else 0.0, recall=tp / sum(want.values()))
    assert result["precision"] == 1.0 and result["recall"] == 1.0, (result, sorted(map(str, got - want)),
                                                                     sorted(map(str, want - got)))
    return result


def run_tests(test, scratch):
    root = scratch / "seam-playbook"
    root.mkdir(parents=True, exist_ok=True)

    def cli(*parts):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, parts)], capture_output=True,
                                text=True, timeout=60)
        try:
            return result.returncode, json.loads(result.stdout or result.stderr)
        except ValueError:
            return result.returncode, {"raw": result.stdout + result.stderr}

    def js_graph(name="js"):
        return helper().inspect_js(FIXTURES / name, "fixture-" + name + "-1")

    def py_graph():
        return fm.inspect_python(FIXTURES / "py", "fixture-py-1")

    # --- AC6a: inspect-js, a lexer-lite JS/TS import scan ------------------------------------------------------------
    def js_edges():
        graph = js_graph()
        return precision_recall([edge_key(e) for e in graph["edges"]], JS_EDGES)
    test("seams: inspect-js finds exactly the hand-labelled fixture edges (precision and recall 1.0)", js_edges)

    def js_decoys():
        graph = js_graph()
        specs = {e.get("specifier") for e in graph["edges"]}
        leaked = [d for d in JS_DECOYS if d in specs]
        assert not leaked, ("comment, string, template-body or regex text counted as an import", leaked)
        names = {n["id"] for n in graph["nodes"]}
        assert "src/dynamic.mjs" in names and "src/regex.js" in names, sorted(names)
        inside = [e for e in graph["edges"] if e.get("specifier") == "./inside-template.mjs"]
        assert inside and inside[0]["kind"] == "dynamic", ("an import inside ${} was hidden", inside)
        after = [e for e in graph["edges"] if e["source"] == "src/regex.js"]
        assert after, "a regex literal holding a backtick swallowed the following require"
        return dict(decoys=len(JS_DECOYS), inside_template=inside[0]["line"])
    test("seams: inspect-js skips comments, strings, template bodies and regexes but not ${} expressions", js_decoys)

    def js_unresolved():
        graph = js_graph()
        reasons = {u.get("glob") or u.get("specifier"): u["reason"] for u in graph["unresolved"]}
        for spec, reason in JS_REASONS.items():
            assert reasons.get(spec) == reason, (spec, reasons)
        template = next(e for e in graph["edges"] if e["kind"] == "dynamic-template")
        assert template["glob"] == "./locales/*.json" and template["resolution"] == "unresolved", template
        computed = [u for u in graph["unresolved"] if u["reason"] == "computed specifier"]
        assert len(computed) == 2, graph["unresolved"]
        external = {e["target"] for e in graph["edges"] if e["resolution"] == "external-package"}
        assert external == {"node:fs", "@scope/pkg", "react", "path", "node:assert"}, external
        assets = {e["target"] for e in graph["edges"] if e["resolution"] == "asset"}
        assert assets == {"src/component.module.css", "assets/logo.svg"}, assets
        return dict(unresolved=len(graph["unresolved"]), external=sorted(external))
    test("seams: inspect-js labels bare packages, assets and every unresolved specifier with a reason", js_unresolved)

    def js_shape():
        graph, python = js_graph(), py_graph()
        assert graph["label"] == "heuristic" and graph["adapter"] == "js-lexer-lite", graph.get("label")
        for key in ("schema_version", "adapter", "tool_version", "revision", "root", "nodes", "edges", "omissions",
                    "limits"):
            assert key in graph and key in python, key
        node = next(n for n in graph["nodes"] if n["id"] == "src/parser.ts")
        for key in ("id", "sha256", "revision", "lines", "top_level_effects"):
            assert key in node, (key, node)
        raw = (FIXTURES / "js/src/parser.ts").read_bytes()
        assert node["sha256"] == fm.digest(raw) and node["revision"] == "fixture-js-1", node
        edge = next(e for e in graph["edges"] if e["source"] == "src/index.ts" and e["specifier"] == "./parser.js")
        assert edge["names"] == ["parse", "Token"] and edge["relation"] == "import" and edge["evidence"] == "static"
        assert next(e for e in graph["edges"] if e["specifier"] == "./b")["names"] == ["b", "default"]
        assert next(e for e in graph["edges"] if e["specifier"] == "./polyfill")["names"] == []
        return sorted(graph)
    test("seams: inspect-js is labelled heuristic and shares inspect-python's graph shape", js_shape)

    def js_effects():
        graph = js_graph()
        by = {n["id"]: n for n in graph["nodes"]}
        assert by["src/polyfill.js"]["top_level_effects"] == [2], by["src/polyfill.js"]
        assert by["src/decorated.ts"]["top_level_effects"] == [3], by["src/decorated.ts"]
        assert by["src/index.ts"]["top_level_effects"] == [25], by["src/index.ts"]
        assert by["src/__tests__/parser.test.ts"]["top_level_effects"] == [3]
        quiet = ("src/dynamic.mjs", "src/legacy.cjs", "src/helper.cjs", "src/regex.js", "src/lexer.ts", "src/types.ts",
                 "src/shape.ts")  # shape.ts: an object return type before the body is not a statement
        assert all(by[q]["top_level_effects"] == [] for q in quiet), {q: by[q]["top_level_effects"] for q in quiet}
        assert by["src/shadow.ts"]["mutable_state"] == [dict(name="count", line=3)], by["src/shadow.ts"]
        assert by["src/registry.ts"]["mutable_state"] == [dict(name="installed", line=2)], by["src/registry.ts"]
        assert by["src/lexer.ts"]["symbols"] == ["SPACE", "QUOTE", "tokenize"], by["src/lexer.ts"]
        return {k: v["top_level_effects"] for k, v in by.items() if v["top_level_effects"]}
    test("seams: inspect-js flags top-level statements other than declarations, imports and exports", js_effects)

    def js_binding_only():
        graph = js_graph()
        assert not [e for e in graph["edges"] if e["relation"] != "import"], "a JS edge claims more than an import"
        edge = next(e for e in graph["edges"] if e["source"] == "src/shadow.ts")
        assert edge["names"] == ["parseAmount"] and "call_sites" not in edge, edge
        assert any("call sites" in line and "symbol identity" in line for line in graph["limits"]), graph["limits"]
        return edge
    test("seams: inspect-js reports an import binding without claiming call-site identity", js_binding_only)

    def ts_paths():
        graph = js_graph("js-paths")
        found = precision_recall([edge_key(e) for e in graph["edges"]], PATHS_EDGES)
        via = {e["specifier"]: e.get("via") for e in graph["edges"]}
        assert via["@/lib/x"] == "tsconfig-paths" and via["@lib"] == "tsconfig-paths", via
        reasons = {u["specifier"]: u["reason"] for u in graph["unresolved"]}
        assert reasons == {"@/missing/y": "path alias target not found"}, reasons
        return found
    test("seams: inspect-js resolves tsconfig compilerOptions.paths from a JSONC tsconfig.json", ts_paths)

    # --- AC6b: seam-report, a raw cut vector per unit -----------------------------------------------------------------
    def py_resolution():
        resolved = helper().resolve_graph(py_graph())
        found = precision_recall([(e["source"], e["target"], e["kind"]) for e in resolved["edges"]], PY_EDGES)
        external = {(x["source"], x["package"]) for x in resolved["external"]}
        assert external == PY_EXTERNAL, external
        stdlib = {x["package"]: x["stdlib"] for x in resolved["external"]}
        assert stdlib["requests"] is False and stdlib["json"] is True, stdlib
        assert [u["reason"] for u in resolved["unresolved"]] == ["dynamic import (importlib.import_module)"], \
            resolved["unresolved"]
        return found
    test("seams: seam-report resolves Python imports, package init and externals exactly", py_resolution)

    py_units = ["shop/cart.py", "shop/models.py", "shop/registry.py", "shop/__init__.py", "shop/pricing.py",
                "main.py", "orphan.py", "dyn.py"]

    def py_report():
        return helper().seam_report(py_graph(), units=py_units, entries=["main.py"])

    def unit(report, ident):
        return next(u for u in report["units"] if u["unit"] == ident)

    def py_cart():
        report = py_report()
        cart = unit(report, "shop/cart.py")
        graph = py_graph()
        lines = {n["id"]: n["lines"] for n in graph["nodes"]}
        closure = ["shop/cart.py", "shop/models.py", "shop/pricing.py"]
        assert cart["closure"]["files"] == closure, cart["closure"]
        v = cart["vector"]
        assert v["closure_files"] == 3 and v["closure_loc"] == sum(lines[f] for f in closure), v
        assert v["closure_symbols"] == 5, v
        assert [p["name"] for p in cart["external_packages"]] == ["dataclasses", "decimal", "json", "requests"]
        assert v["external_packages"] == 4 and v["third_party_packages"] == 1, v
        assert cart["dependents"]["direct"] == ["main.py", "shop/pricing.py", "tests/test_cart.py"], cart["dependents"]
        incoming = {(e["source"], tuple(e["names"])) for e in cart["boundary"]["incoming"]}
        assert incoming == {("main.py", ("cart",)), ("shop/pricing.py", ("Cart",)),
                            ("tests/test_cart.py", ("Cart",))}, incoming
        outgoing = {(e["target"], tuple(e["names"])) for e in cart["boundary"]["outgoing"]}
        assert outgoing == {("shop/pricing.py", ("pricing",)), ("shop/models.py", ("Item",))}, outgoing
        assert (v["ca"], v["ce_internal"], v["ce_external"], v["ce"], v["instability"]) == (3, 2, 1, 3, 0.5), v
        assert cart["interface"] == ["Cart", "cart"] and v["interface_names"] == 2, cart["interface"]
        assert cart["scc"] == dict(members=["shop/cart.py", "shop/pricing.py"], in_cycle=True), cart["scc"]
        assert v["scc_size"] == 2, v
        assert cart["tests"] == dict(direct=["tests/test_cart.py"], transitive=["tests/test_cart.py"]), cart["tests"]
        assert unit(report, "shop/models.py")["tests"] == dict(direct=[], transitive=["tests/test_cart.py"])
        return v
    test("seams: seam-report gives a Python unit its closure, dependents, boundary names, Ca/Ce and SCC", py_cart)

    def py_effects():
        report = py_report()
        found = {u["unit"]: [(e["line"], e["kind"], e["name"], e["scope"]) for e in u["effects"]]
                 for u in report["units"]}
        for ident, expected in PY_EFFECTS.items():
            assert found[ident] == expected, (ident, found[ident])
        registry = unit(report, "shop/registry.py")["vector"]
        assert (registry["mutable_globals"], registry["shared_writers"]) == (1, 3), registry
        models = unit(report, "shop/models.py")["vector"]
        assert (models["side_effects"], models["init_flags"]) == (1, 1), models
        assert unit(report, "dyn.py")["vector"]["unresolved_edges"] == 1
        return found
    test("seams: seam-report flags Python module-level calls, I/O, env, globals and shared writers by AST", py_effects)

    def py_reach():
        report = py_report()
        orphan, cart = unit(report, "orphan.py"), unit(report, "shop/cart.py")
        assert orphan["orphan_files"] == ["orphan.py"] and cart["orphan_files"] == [], (orphan, cart["orphan_files"])
        assert orphan["reachable_from_entry"]["status"] == "unreachable", orphan["reachable_from_entry"]
        assert cart["reachable_from_entry"] == dict(status="reachable", chain=["main.py", "shop/cart.py"])
        assert unit(report, "shop/models.py")["reachable_from_entry"]["chain"] == ["main.py", "shop/cart.py",
                                                                                    "shop/models.py"]
        chains = {(c["from"], c["to"]): c["chain"] for c in report["chains"]}
        assert chains[("main.py", "shop/models.py")] == ["main.py", "shop/cart.py", "shop/models.py"], chains
        assert chains[("orphan.py", "shop/cart.py")] is None
        none = helper().seam_report(py_graph(), units=["orphan.py"], entries=[])
        assert none["units"][0]["reachable_from_entry"]["status"] == "not-run", none["units"][0]
        return {a + " -> " + b: v for (a, b), v in chains.items() if v}
    test("seams: seam-report marks orphans, reachability from entries and the shortest import chain", py_reach)

    def js_report():
        report = helper().seam_report(js_graph(), units=["src/parser.ts", "src/barrel", "src/cycle/a.ts",
                                                         "src/orphan.ts", "src/polyfill.js", "src/index.ts"],
                                      entries=["src/index.ts"])
        assert report["label"] == "heuristic" and report["revision"] == "fixture-js-1", report.get("label")
        parser = unit(report, "src/parser.ts")
        assert parser["closure"]["files"] == ["src/lexer.ts", "src/parser.ts", "src/types.ts"], parser["closure"]
        assert parser["vector"]["closure_symbols"] == 6, parser["vector"]
        assert parser["tests"]["direct"] == ["src/__tests__/parser.test.ts"], parser["tests"]
        barrel = unit(report, "src/barrel")
        assert barrel["files"] == ["src/barrel/a.ts", "src/barrel/b.ts", "src/barrel/c.ts", "src/barrel/d.ts",
                                   "src/barrel/index.ts"], barrel["files"]
        assert (barrel["vector"]["ca"], barrel["vector"]["ce"], barrel["vector"]["instability"]) == (1, 0, 0.0)
        assert unit(report, "src/cycle/a.ts")["scc"]["members"] == ["src/cycle/a.ts", "src/cycle/b.ts"]
        orphan = unit(report, "src/orphan.ts")
        assert orphan["orphan_files"] == ["src/orphan.ts"] and orphan["reachable_from_entry"]["status"] == "unreachable"
        poly = unit(report, "src/polyfill.js")
        assert [(e["line"], e["kind"]) for e in poly["effects"]] == [(2, "top-level-statement")], poly["effects"]
        index = unit(report, "src/index.ts")
        assert (index["vector"]["unresolved_edges"], index["vector"]["unresolved_closure_edges"]) == (3, 6), \
            index["vector"]
        assert index["closure"]["assets"] == ["assets/logo.svg", "src/component.module.css"], index["closure"]
        assert 0 < index["vector"]["coverage"] < 1, index["vector"]
        return {u["unit"]: u["vector"]["closure_files"] for u in report["units"]}
    test("seams: seam-report reads an inspect-js graph, including a directory unit and a cycle", js_report)

    def deep_cycle():
        size = 5000
        nodes = [dict(id="n%d.js" % i, sha256="0" * 64, revision="deep", lines=1, top_level_effects=[])
                 for i in range(size)]
        edges = [dict(source="n%d.js" % i, target="n%d.js" % ((i + 1) % size), specifier="./n%d.js" % ((i + 1) % size),
                      line=1, relation="import", kind="import", evidence="static", resolution="resolved", names=["x"])
                 for i in range(size)]
        graph = dict(schema_version="1.1", adapter="js-lexer-lite", label="heuristic", tool_version="test",
                     revision="deep", root=str(root), nodes=nodes, edges=edges, omissions=[], limits=[], unresolved=[])
        limit = sys.getrecursionlimit()
        assert limit < size, limit
        report = helper().seam_report(graph, units=["n0.js"], entries=["n4999.js"])
        assert report["units"][0]["vector"]["scc_size"] == size and report["units"][0]["vector"]["closure_files"] == size
        return dict(nodes=size, recursion_limit=limit)
    test("seams: SCC membership uses an iterative Tarjan that survives a 5000-node cycle", deep_cycle)

    def no_score():
        report = py_report()
        keys = []

        def walk(value):
            if isinstance(value, dict):
                keys.extend(value)
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
        walk(report)
        assert not [k for k in keys if re.search(r"score|rank|grade|total_cost", k, re.I)], sorted(set(keys))
        for u in report["units"]:
            assert tuple(u["vector"]) == VECTOR_KEYS, tuple(u["vector"])
        pareto = report["pareto"]
        assert pareto["metrics"] and isinstance(pareto["non_dominated"], list), pareto
        assert "orphan.py" in pareto["non_dominated"] and "shop/cart.py" in pareto["dominated_by"], pareto
        assert any("hard blockers" in line for line in report["limits"]), report["limits"]
        assert set(report["hard_blockers_not_judged"]) == {"rights", "unknown material behavior",
                                                           "unknown state owner", "untestable requirement"}
        return pareto
    test("seams: seam-report prints a labelled vector and a Pareto view, never a single combined score", no_score)

    def report_cli():
        out = root / "cli"
        graph_path, report_path = out / "graph.json", out / "report.json"
        code, data = cli("inspect-js", FIXTURES / "js", "--revision", "fixture-js-1", "--output", graph_path)
        assert code == 0 and data["status"] == "static-inventory" and data["label"] == "heuristic", data
        assert data["nodes"] == len(fm.load_json(graph_path)["nodes"]) and data["qualified"] is False, data
        again, _ = cli("inspect-js", FIXTURES / "js", "--revision", "fixture-js-1", "--output", graph_path)
        assert again == 2, "inspect-js replaced an existing output"
        inside = PACKAGE / "seam-graph-should-not-exist.json"
        refused, _ = cli("inspect-js", FIXTURES / "js", "--revision", "x", "--output", inside)
        assert refused == 2 and not inside.exists(), "inspect-js wrote inside the package"
        code, data = cli("seam-report", graph_path, "--unit", "src/parser.ts", "--unit", "src/barrel", "--entry",
                         "src/index.ts", "--output", report_path)
        assert code == 0 and data["status"] == "seam-report" and data["units"] == 2, data
        assert Path(data["path"]).is_absolute(), data
        saved = fm.load_json(report_path)
        assert saved["revision"] == "fixture-js-1" and saved["graph_sha256"] == fm.digest(graph_path.read_bytes())
        again, _ = cli("seam-report", graph_path, "--unit", "src/parser.ts", "--output", report_path)
        assert again == 2, "seam-report replaced an existing output"
        bad, data = cli("seam-report", graph_path, "--unit", "src/nowhere.ts", "--output", out / "bad.json")
        assert bad == 2 and "src/nowhere.ts" in json.dumps(data) and not (out / "bad.json").exists(), data
        inside = PACKAGE / "seam-report-should-not-exist.json"
        refused, _ = cli("seam-report", graph_path, "--unit", "src/parser.ts", "--output", inside)
        assert refused == 2 and not inside.exists(), "seam-report wrote inside the package"
        return "inspect-js and seam-report write new files only, outside the package"
    test("seams: inspect-js and seam-report CLIs never replace a file or write inside the package", report_cli)

    # --- AC6c: provenance-lint ---------------------------------------------------------------------------------------
    commit = "ed090a8fdce55992578ebb6056c595277df4d809"
    header = ("// SPDX-License-Identifier: MIT\n// SPDX-FileCopyrightText: 2026 Example Donor Authors\n"
              "// Frankenmine-Donor: https://github.com/example/donor\n// Frankenmine-Commit: " + commit + "\n"
              "// Frankenmine-Original-Path: src/parse.ts\n"
              "// Frankenmine-Modified: renamed the export; behavior unchanged\n")

    def capsule(name, text=header + "export const parse = (s: string) => s.trim();\n", entry=None, extra=None,
                notice=True):
        folder = root / "lint" / name / "stitched"
        folder.mkdir(parents=True)
        (folder / "parse.ts").write_bytes(text.encode())
        if notice:
            (folder / "LICENSE-donor").write_bytes(b"MIT License (authored test notice)\n")
        row = dict(path="parse.ts", sha256=fm.digest(text.encode()), donor="https://github.com/example/donor",
                   commit=commit, original_path="src/parse.ts", license="MIT")
        row.update(entry or {})
        manifest = dict(format="frankenmine-pins-1", files=[row],
                        notices=[dict(path="LICENSE-donor", sha256=fm.digest(b"MIT License (authored test notice)\n"))])
        if extra:
            extra(folder, manifest)
        pins = root / "lint" / name / "pins.json"
        pins.write_text(json.dumps(manifest), encoding="utf-8")
        return cli("provenance-lint", folder, "--manifest", pins)

    def lint_clean():
        code, data = capsule("clean")
        assert code == 0 and data["status"] == "provenance-consistent" and data["problems"] == [], data
        assert data["files_checked"] == 1, data
        return data
    test("seams: provenance-lint passes a stitched file with SPDX header, donor pin and manifest hash", lint_clean)

    def lint_sidecar():
        schema = b'{"type": "object"}\n'

        def add(folder, manifest, sidecar=True):
            (folder / "schema.json").write_bytes(schema)
            if sidecar:
                (folder / "schema.json.license").write_text(header.replace("src/parse.ts", "schemas/order.json"),
                                                            encoding="utf-8")
            manifest["files"].append(dict(manifest["files"][0], path="schema.json", sha256=fm.digest(schema),
                                          original_path="schemas/order.json"))
        code, data = capsule("sidecar", extra=add)
        assert code == 0 and data["files_checked"] == 2, data
        code, data = capsule("no-sidecar", extra=lambda f, m: add(f, m, sidecar=False))
        assert code == 2 and "schema.json: missing SPDX-License-Identifier" in data["problems"], data
        return "a JSON file passes with a REUSE-style .license sidecar and fails without one"
    test("seams: provenance-lint reads a .license sidecar for a file that cannot hold comments", lint_sidecar)

    lint_cases = [
        ("no SPDX", dict(text=header.replace("// SPDX-License-Identifier: MIT\n", "") + "x\n"),
         "parse.ts: missing SPDX-License-Identifier"),
        ("no donor", dict(text=header.replace("// Frankenmine-Donor: https://github.com/example/donor\n", "") + "x\n"),
         "parse.ts: missing Frankenmine-Donor"),
        ("no note", dict(text=header.replace("// Frankenmine-Modified: renamed the export; behavior unchanged\n", "")
                         + "x\n"), "parse.ts: missing Frankenmine-Modified"),
        ("short commit", dict(text=header.replace(commit, commit[:7]) + "x\n", entry=dict(commit=commit[:7])),
         "parse.ts: Frankenmine-Commit must be a full 40-hex commit"),
        ("hash", dict(entry=dict(sha256="0" * 64)), "parse.ts: sha256 does not match the manifest"),
        ("header disagrees", dict(entry=dict(original_path="src/other.ts")),
         "parse.ts: Frankenmine-Original-Path disagrees with the manifest"),
        ("unlisted", dict(extra=lambda folder, m: (folder / "extra.ts").write_text("export {};\n")),
         "extra.ts: stitched file has no manifest entry"),
        ("ghost", dict(extra=lambda folder, m: m["files"].append(dict(m["files"][0], path="gone.ts"))),
         "gone.ts: manifest entry has no file"),
        ("notice", dict(notice=False), "LICENSE-donor: notice listed in the manifest is missing"),
    ]
    for name, kwargs, needle in lint_cases:
        def case(name=name, kwargs=kwargs, needle=needle):
            code, data = capsule(name.replace(" ", "-"), **kwargs)
            assert code == 2 and any(needle in p for p in data.get("problems", [])), (needle, data)
            return data["problems"]
        test("seams: provenance-lint refuses " + name, case)

    # --- AC7: a seam may cite seam-report output as static-graph evidence ---------------------------------------------
    def citation():
        run_root = root / "cite"
        run = make_run(run_root)
        accept_review(run, run_root, reviewer="Synthetic positive-control reviewer")
        run["unresolved"] = []
        donor = next(d for d in run["donors"] if d["id"] == "game")
        graph = fm.inspect_python(run_root / "donors/game_save", donor["revision"])
        report = helper().seam_report(graph, units=["checkpoint.py"], entries=[])
        (run_root / "graphs").mkdir()
        data = fm.encode(report).encode()
        (run_root / "graphs/seam-report.json").write_bytes(data)
        run.setdefault("supporting_evidence", []).append(dict(
            id="graph-game", kind="static-graph", donor="game", revision=donor["revision"],
            snapshot="graphs/seam-report.json", sha256=fm.digest(data), scope="seam-report cut vector for checkpoint.py",
            limitations="Static, syntax-level vector; reachability is a lower bound"))
        component = next(c for c in run["candidates"] if c["id"] == "component-game")
        component["seam"]["evidence"].append("graph-game")
        errors = fm.check(run, run_root)
        assert errors == [], errors
        wrong = copy.deepcopy(run)
        wrong["supporting_evidence"][-1]["revision"] = "other-revision"
        errors = fm.check(wrong, run_root)
        assert any("static-graph revision field must equal the donor revision" in e for e in errors), errors
        return "seam-report output cited as static-graph evidence on an existing candidate"
    test("seams: a seam cites seam-report output as static-graph evidence for an existing candidate", citation)

    # --- AC8: the review packet no longer reveals the chosen design through its parts list ---------------------------
    def packet():
        import designs_tests as dt
        run_root = root / "packet"
        base = make_run(run_root)
        accept_review(base, run_root, reviewer="Synthetic positive-control reviewer")
        base["unresolved"] = []
        port = copy.deepcopy(base["candidates"][0])
        port.update(id="game-port", phase="rejected", route="narrow-port", closure=["none: imports nothing"],
                    code_reuse_declined="Belongs to design-service, which was not chosen")
        base["candidates"].append(port)
        base.update(capability_map=copy.deepcopy(dt.CAPABILITIES), designs=copy.deepcopy(dt.DESIGNS),
                    chosen_design=copy.deepcopy(dt.CHOSEN))
        source = run_root / "packet-run.json"
        source.write_text(fm.encode(base), encoding="utf-8")
        code, data = cli("review-packet", source, "--output", run_root / "out")
        assert code == 0, data
        text = (run_root / "out" / "PACKET.md").read_text(encoding="utf-8")
        assert "\n## Proposed parts\n" not in text, "the parts list still names only the selected parts"
        body = text.split("\n## Candidate parts\n", 1)[1].split("\n## ", 1)[0]
        listed = re.findall(r"^- ([\w-]+): donor", body, re.M)
        assert listed == sorted(c["id"] for c in base["candidates"]), listed
        heads = "\n".join(line for line in body.splitlines() if line.startswith("- "))
        assert not re.search(r"\b(selected|rejected|deferred|design-reviewed|phase)\b", heads, re.I), heads
        # 0.3.5 review: ownership and interactions reveal the selection, so the packet withholds each part's
        # disposition and says where the selection shows, rather than claiming the selection itself is withheld.
        preamble = text.split("\n## Brief", 1)[0]
        assert "each part's disposition" in preamble and "selection can be inferred" in preamble, text[:900]
        assert "which parts are selected" not in preamble, text[:900]
        legacy = make_run(root / "packet-legacy")
        legacy_source = root / "packet-legacy" / "run.json"
        legacy_source.write_text(fm.encode(legacy), encoding="utf-8")
        code, _ = cli("review-packet", legacy_source, "--output", root / "packet-legacy" / "out")
        legacy_text = (root / "packet-legacy" / "out" / "PACKET.md").read_text(encoding="utf-8")
        # 0.3.5 (skill-dna report section 2 item 3): a record without designs also lists every candidate by ID; through
        # 0.3.4 it listed only the selected parts under "Proposed parts". This fixture has no rejected candidate, so
        # only the heading and the listed IDs are checked here; speed_lessons_tests covers a rejected one.
        assert code == 0 and "\n## Proposed parts\n" not in legacy_text, "a record without designs uses the 0.3.4 heading"
        legacy_body = legacy_text.split("\n## Candidate parts\n", 1)[1].split("\n## ", 1)[0]
        assert re.findall(r"^- ([\w-]+): donor", legacy_body, re.M) == sorted(c["id"] for c in legacy["candidates"])
        return listed
    test("packet: with designs, every candidate is listed by ID and the selection is withheld", packet)

    # --- Text acceptance: AC1-AC5, AC10, AC8a ---------------------------------------------------------------------------
    playbook_path = PACKAGE / "references/seam-playbook.md"
    playbook_raw = playbook_path.read_text(encoding="utf-8") if playbook_path.is_file() else ""
    playbook = flat(playbook_raw)
    skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")

    def need(text, phrases, where):
        missing = [p for p in phrases if p not in text]
        assert not missing, (where, missing)

    def text_ac1():
        assert playbook_raw, "references/seam-playbook.md is missing"
        heads = [re.search(r"^## " + h + r"\b", playbook_raw, re.M) for h in
                 (r"1\. FIND", r"2\. RANK", r"3\. STITCH", r"4\. JOIN", r"5\. UPDATE")]
        assert all(heads), [bool(h) for h in heads]
        assert [h.start() for h in heads] == sorted(h.start() for h in heads), "steps out of order"
        need(section(skill, r"3\."), ["[seam playbook](references/seam-playbook.md)"], "SKILL.md step 3")
        seams = (PACKAGE / "references/seams-and-bridges.md").read_text(encoding="utf-8")
        assert "](seam-playbook.md)" in seams, "seams-and-bridges does not link the playbook"
        sources = section(playbook_raw, r"Sources")
        assert sources.count("idea from") >= 8, sources.count("idea from")
        need(sources, ["dependency-cruiser v18.7.2 (f51bc48", "grimp v3.19 (b0d6ff4", "es-module-lexer 3.0.4 (1c17334",
                       "featuregraft ed090a8fdce55992578ebb6056c595277df4d809", "public source pins are listed below", "private research fingerprints omitted",
                       "feathers", "fowler", "mikado", "no text taken"], "playbook sources")
        return "five ordered steps, linked from SKILL.md step 3 and seams-and-bridges, sources pinned"
    test("text: the seam playbook orders FIND, RANK, STITCH, JOIN and UPDATE and is linked", text_ac1)

    def text_ac2():
        need(section(playbook_raw, r"1\. FIND"), [
            "pin the repository", "package, build, test and config roots", "runtime entrypoints", "generated code",
            "licence units", "framework-aware entrypoints", "trace forward from an entrypoint",
            "backward from existing feature tests", "narrow input/output functions", "follow symbol references",
            "a parser or codec", "a data model plus its validation", "a deterministic transform", "a cohesive module",
            "keep singleton functions", "imports, initialization, config and resources, registration, and state and "
            "effects", "unresolved or dynamic", "reachability is a lower bound", "co-change overlay",
            "bounded shortlist", "with reasons", "never execute donor code without its own authorization",
            "inspect-js", "seam-report"], "FIND")
        return "FIND covers roots, entrypoints, both trace directions, sizes, closure and the shortlist"
    test("text: FIND pins, inventories, traces both ways, sizes candidates and expands closure", text_ac2)

    def text_ac3():
        need(section(playbook_raw, r"2\. RANK"), [
            "a cut vector, not a score", "closure files, symbols and loc", "external packages",
            "incoming and outgoing edges", "unresolved edges and coverage", "scc", "ca, ce and instability",
            "interface surface", "mutable globals and shared writers", "persistence participants",
            "side effects and initialization flags", "tests that import the unit", "hard blockers first",
            "rights", "unknown material behavior", "unknown state owner", "untestable requirement",
            "pareto comparison", "never print a single number alone"], "RANK")
        return "RANK is a labelled vector with blockers first and a Pareto comparison"
    test("text: RANK is a cut vector with hard blockers first and a Pareto comparison", text_ac3)

    def text_ac4():
        body = section(playbook_raw, r"3\. STITCH")
        states = ["candidate", "rights-cleared", "capsule-pinned", "adapter-specified", "boundary-checked",
                  "parity-checked", "integrated", "update-ready"]
        line = next((x for x in playbook_raw.splitlines() if "rights-cleared" in x and "update-ready" in x), "")
        positions = [line.find(s) for s in states]
        assert -1 not in positions and positions == sorted(positions), (line, positions)
        need(body, [
            "blocked or not-run at every gate", "pristine donor capsule", "url", "full commit", "unit paths and hashes",
            "retained closure", "license and notice files", "exclusions", "recipient-owned interface",
            "thin adapter outside the vendored path", "conversions, errors and effects", "reconcile build and config",
            "carry tests", "acceptance tests and adapter contract tests", "frozen first", "disconnected-adapter control",
            "donor parity only if donor execution is authorized", "not-run", "integration test through the adapter",
            "a syntax match is not symbol identity", "symbol-resolved", "verified by hand", "wrong symbol selection",
            "clean up temporary bridges", "exit condition", "update owner and mechanism", "no automatic merge",
            "not for hand edits", "provenance-lint"], "STITCH")
        return line.strip()
    test("text: STITCH runs the eight-state lifecycle with a capsule, a thin adapter and controls", text_ac4)

    def text_ac5():
        need(section(playbook_raw, r"4\. JOIN"), [
            "a.output → recipient canonical port → b.input", "field path", "type and range", "units",
            "null versus absent", "encoding", "enum meaning", "ordering", "id scope", "time zone",
            "error, retry and cancel", "ownership", "side effects", "lossy, defaulted and dropped fields",
            "an unmapped required field blocks the join", "one owner for state and retry", "shared support",
            "deduplicated", "pair test", "invalid-conversion test", "disconnected-mapping control", "whole cents",
            "decimal currency"], "JOIN")
        need(section(playbook_raw, r"5\. UPDATE"), ["update owner", "re-diff the closure and licences",
                                                     "exported surface", "deliberate acceptance",
                                                     "no automatic merge"], "UPDATE")
        return "JOIN maps every interaction through a recipient port; UPDATE never auto-merges"
    test("text: JOIN maps A to B through a recipient canonical port and blocks unmapped required fields", text_ac5)

    def text_ac10():
        need(playbook, ["attach it to an existing candidate id", "never start a second ledger",
                        "never turn a code seam into an idea silently"], "ledger")
        tools = section(playbook_raw, r"Optional tools")
        need(tools, ["dependency-cruiser", "ts-morph", "knip", "code maat", "ast-grep", "jscodeshift", "vendir",
                     "copybara", "quicktype", "pact", "install approval, per run", "backthread", "gitnexus",
                     "polyform noncommercial", "idea-only", "wac", "jco", "persistent graph server",
                     "automatic adapter generation", "deferred"], "optional tools")
        need(section(playbook_raw, r"Evaluate the playbook"), [
            "a pure parser", "react feature with css and assets", "stateful registry",
            "barrels, path aliases and dynamic loading", "semantically mismatched contract", "upstream change",
            "(a)", "(b)", "(c)", "featuregraft-style lifecycle", "missing support", "wrong symbol selection",
            "state and effect misses", "adapter correctness", "original-tree integrity", "update preservation",
            "outcome", "minutes", "cost", "maintenance", "windows success is required", "plan only"], "evaluate")
        return "Codex fold-ins: ledger attachment, optional tools, evaluation plan"
    test("text: the playbook attaches evidence to existing candidates, names optional tools and plans an evaluation",
         text_ac10)

    def text_matrix():
        seams = flat((PACKAGE / "references/seams-and-bridges.md").read_text(encoding="utf-8"))
        assert "manual; no bundled engine" not in seams, "the capability matrix still calls JS/TS manual"
        need(seams, ["inspect-js", "seam-report", "provenance-lint"], "capability matrix")
        contracts = flat((PACKAGE / "references/contracts.md").read_text(encoding="utf-8"))
        need(contracts, ["`seam-report`"], "contracts static-graph")
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        need(readme, ["frankenmine.py\" inspect-js", "frankenmine.py\" seam-report", "frankenmine.py\" provenance-lint"],
             "README commands")
        front = skill.split("---", 2)[1]
        description = flat(next(x for x in front.splitlines() if x.startswith("description:")))
        assert "compares composition" not in description, description
        need(description, ["2-3", "designs", "best existing solution", "minimal fresh build"], "frontmatter")
        return description
    test("text: matrix, contracts, README and frontmatter describe 0.3.1", text_matrix)

    def release():
        assert re.search(r'^  version: "0\.3\.9"$', skill, re.M), "SKILL.md version"
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# Frankenmine 0.3.9\n"), readme[:40]
        changelog = (PACKAGE / "CHANGELOG.md").read_text(encoding="utf-8")
        assert re.findall(r"^## (\S+)", changelog, re.M)[0] == "0.3.9", "CHANGELOG top entry"
        package_py = (PACKAGE / "scripts/package.py").read_text(encoding="utf-8")
        for rel in ("tests/seam_playbook_tests.py", "references/seam-playbook.md", "scripts/seams.py"):
            assert '"' + rel + '"' in package_py, rel
        runner = (PACKAGE / "tests/run_tests.py").read_text(encoding="utf-8")
        assert 'PACKAGE/"tests/seam_playbook_tests.py"' in runner and 'PACKAGE/"scripts/seams.py"' in runner, \
            "new files are not hashed by run_tests.py"
        assert "from seam_playbook_tests import run_tests" in runner and "seam_playbook_tests(test, scratch)" in runner
        archive_path = root / "frankenmine-0.3.9.skill"
        result = subprocess.run([sys.executable, "-B", str(PACKAGE / "scripts/package.py"), "--output",
                                 str(archive_path)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("frankenmine/MANIFEST.json"))
        assert manifest["version"] == "0.3.9", manifest["version"]
        paths = {row["path"] for row in manifest["files"]}
        assert {"tests/seam_playbook_tests.py", "references/seam-playbook.md", "scripts/seams.py",
                "tests/fixtures/seams/js/src/index.ts", "tests/fixtures/seams/py/shop/cart.py"} <= paths
        return "0.3.9 in SKILL.md, README, CHANGELOG and the archive manifest; playbook tests registered and hashed"
    test("release: version 0.3.1 and the seam playbook tests are registered", release)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--only", action="append", help="run only test names containing this text; repeatable (for "
                                                   "targeted broken-copy controls)")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []

    def test(name, fn):
        if args.only and not any(text in name for text in args.only):
            return
        try:
            records.append(dict(name=name, status="pass", detail=fn()))
        except Exception:
            records.append(dict(name=name, status="fail", raw=traceback.format_exc()))
    run_tests(test, args.output)
    result = dict(total=len(records), passed=sum(x["status"] == "pass" for x in records),
                  failed=sum(x["status"] == "fail" for x in records), tests=records)
    (args.output / "results.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("total", "passed", "failed")}))
    raise SystemExit(bool(result["failed"]) or not result["total"])
