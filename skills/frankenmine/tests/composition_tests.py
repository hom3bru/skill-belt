"""0.3.7 offline controls. All executed code below is authored here."""
import copy
import json
import math
import zipfile

import extraction
import fit
import frankenmine as fm
import interactions
import seams
import symbols
from fit_tests import refuses


def observations(plan, fn, direction="higher"):
    parts = plan["parts"]
    def measure(group):
        return {"normal": fn(set(group)), "control": 0}

    metric = dict(direction=direction, additive=True, empty=measure([]), full=measure(parts),
                  existing=measure([]), fresh=measure([]), alone={p: measure([p]) for p in parts},
                  without={p: measure(set(parts)-{p}) for p in parts},
                  coalitions=[dict(parts=group, values=measure(group)) for group in plan["subsets"]
                              if 1 < len(group) < len(parts)-1])
    return dict(parts=parts, cases=["normal", "control"], orders=plan["orders"], metrics={"score": metric})


def run_tests(test, scratch):
    root = scratch / "composition"
    root.mkdir()

    def stage(name, data, **kwargs):
        source = root / name
        source.write_bytes(data.encode())
        spec = dict(symbol="adapt", contract="normalize at the public entry", sha256=fm.digest(data.encode()))
        result = root / ("edited-" + name)
        receipt = symbols.stage(source, spec | kwargs, result)
        assert source.read_bytes() == data.encode()
        assert fm.digest(result.read_bytes()) == receipt["staged"]
        return result.read_bytes().decode(), receipt

    def rename():
        text = ("# adapt stays in comments\r\ndef adapt(x): return adapt(x-1) if x else 5\r\n"
                "def shadow(adapt): return adapt(3)\r\ndef front(): return 'é', adapt(4)\r\n")
        edited, report = stage("names.py", text, rename="convert")
        assert "# adapt stays" in edited and "shadow(adapt): return adapt(3)" in edited
        assert edited.count("\r\n") == 4 and report["changed_starts"] == [2, 2, 4]
        namespace = {}
        exec(compile(edited, "<authored>", "exec"), namespace)
        assert namespace["front"]() == ("é", 5) and namespace["shadow"](str) == "3"
        return "recursion, shadowed parameter, comment, non-ASCII column, CRLF and caller"

    test("Python rename preserves local bindings and updates real references", rename)

    def guarded():
        source = "def adapt(x): return x\n"
        for tail in ("adapt = 3", "from other import *", "def adapt(y): pass", "other.adapt(1)",
                     "def inner(): return lambda: adapt(3)", "print(globals())", "def taken(x): pass",
                     "__all__ = ['adapt']"):
            refuses(lambda: stage("bad.py", source + tail, rename="taken"))
        for change in ("def adapt(x,y): pass", "def adapt(x): pass\nside_effect()", "def adapt(x): ?", source):
            refuses(lambda: stage("bad.py", source, replacement=change))
        refuses(lambda: stage("bad.py", source, rename="converted", sha256="b"*64))
        assert not (root / "edited-bad.py").exists()
        return "no output on ambiguous, stale or incompatible edits"

    test("ambiguous declarations, dynamic references and signature changes refuse staging", guarded)

    def replace():
        for ext, original, replacement in [
                ("py", "def adapt(x): return x", "def adapt(x): return x.strip()"),
                ("js", "function adapt(x) {return x;}", "function adapt(x) {return x.trim();}"),
                ("ts", "export function adapt(x: string): string {return x;}",
                 "export function adapt(x: string): string {return x.trim();}")]:
            text = original + "\n" + ("# untouched\n" if ext == "py" else "const a = adapt(' a ');\n")
            edited, receipt = stage("valid." + ext, text, replacement=replacement)
            assert edited == text.replace(original, replacement)
            assert receipt["syntax"] == ("compiled" if ext == "py" else "heuristic only")
        for change in ("function adapt(y) { return y; }", "function adapt(x) {}\nsideEffect();",
                       "function adapt(x) {", "function adapt(x) { return (x]; }", "export function adapt(x) {}"):
            refuses(lambda: stage("bad.ts", "function adapt(x) {}", replacement=change))
        return "three languages, named function only"

    test("named replacements preserve surrounding declarations and observable signature", replace)

    def closure():
        folder = root / "python"
        pkg = folder / "pkg"
        pkg.mkdir(parents=True)
        for file, text in {"__init__.py": "import math", "entry.py": "from .core import parse",
                           "core.py": "from . import state\ndef parse(): pass", "state.py": "from . import core",
                           "unrelated.py": "raise RuntimeError('never execute')",
                           "caller.py": "from . import entry"}.items():
            (pkg / file).write_text(text, encoding="utf-8")
        graph = root / "graph.json"
        graph.write_text(fm.encode(fm.inspect_python(folder, "fixture")), encoding="utf-8")
        args = (folder, graph, fm.digest(graph.read_bytes()), ["pkg/entry.py"])
        preview = extraction.extract(*args, None)
        assert preview["status"] == "reviewable", preview
        assert "pkg/caller.py" in preview["callers"], preview
        archive = root / "a.zip"
        report = extraction.extract(*args, archive)
        again = extraction.extract(*args, root / "b.zip")
        assert report["archive_sha256"] == again["archive_sha256"]
        expected = {"pkg/" + f for f in ("entry.py", "state.py", "__init__.py", "core.py")}
        with zipfile.ZipFile(archive) as z:
            assert set(z.namelist()) == {"source/" + f for f in expected} | {"manifest.json"}
            assert json.loads(z.read("manifest.json")) == preview
            for item in report["files"]:
                assert fm.digest(z.read("source/" + item["path"])) == item["sha256"]
        refuses(lambda: extraction.extract(*args, archive))
        refuses(lambda: extraction.extract(*args, pkg / "bad.zip"))
        (pkg / "state.py").write_text("changed=1", encoding="utf-8")
        refuses(lambda: extraction.extract(*args, root / "stale.zip"))
        assert not (root / "stale.zip").exists()
        return sorted(expected)

    test("verified closure includes initializers and cycles once, omits unrelated files and detects drift", closure)

    def js():
        folder = root / "ts"
        folder.mkdir()
        entry = folder / "entry.ts"
        graph = root / "ts.json"
        for i, text in enumerate(["export {f} from './helper';", "import './missing';", "import(name);"]):
            entry.write_text(text, encoding="utf-8")
            (folder / "helper.ts").write_text("export function f() {}", encoding="utf-8")
            graph.write_text(fm.encode(seams.inspect_js(folder, "js-pin")), encoding="utf-8")
            output = root / f"ts-{i}.zip"
            report = extraction.extract(folder, graph, fm.digest(graph.read_bytes()), ["entry.ts"], output)
            if not i:
                assert output.exists() and len(report["files"]) == 2, report
            else:
                assert report["status"] == "blocked" and not output.exists(), report
        entry.write_text("export {f} from './helper';", encoding="utf-8")
        (folder / "tsconfig.json").write_text('{"extends":"./base.json"}', encoding="utf-8")
        graph.write_text(fm.encode(seams.inspect_js(folder, "js-pin")), encoding="utf-8")
        output = root / "unresolved-config.zip"
        report = extraction.extract(folder, graph, fm.digest(graph.read_bytes()), ["entry.ts"], output)
        assert report["status"] == "blocked" and not output.exists()
        return "re-export followed and missing, dynamic or inherited configuration blocked"

    test("TS extraction follows re-exports and leaves no archive for unresolved dependencies", js)

    def attribution():
        plan = interactions.plan(list("ABC"), 8, 1)

        def value(s):
            a, b, c = (int(p in s) for p in "ABC")
            return a + 2*b - c + 6*a*b - 12*a*b*c

        for direction, sign in [("higher", 1), ("lower", -1)]:
            record = observations(plan, value, direction)
            metric = fit.impact(record)["metrics"]["score"]
            analysis = metric["attribution"]
            assert analysis["method"] == "exact"
            for part, expected in zip("ABC", [0, 1, -5]):
                assert math.isclose(analysis["contributions"][part]["mean"], sign*expected/2, abs_tol=1e-12)
            assert math.isclose(sum(d["mean"] for d in analysis["contributions"].values()),
                                metric["vs"]["empty"]["mean"])
            pair = analysis["pairs"][0]
            assert pair["reversals"] == ["normal"] and pair["contexts"] == 2
            assert pair["weakest"]["delta"] == -3 and pair["strongest"]["delta"] == 3
            assert pair["delta"]["mean"] == 0
        return "A and B switch from +6 to -6 with C, zero average, exact allocation sums to full gain"

    test("context reversal survives cancellation, lower-is-better reverses contribution signs", attribution)

    def samples():
        plan = interactions.plan(list("ABCDE"), 18, 15)
        assert plan == interactions.plan(list("ABCDE"), 18, 15) and len(plan["subsets"]) <= 18
        assert len(plan["orders"]) == 3
        record = observations(plan, len)
        analysis = fit.impact(record)["metrics"]["score"]["attribution"]
        assert analysis["method"] == "order-average"
        assert all(x["mean"] == 0.5 for x in analysis["contributions"].values())
        broken = copy.deepcopy(record)
        broken["metrics"]["score"]["coalitions"] = []
        refuses(lambda: fit.impact(broken))
        broken["orders"] = []
        incomplete = fit.impact(broken)["metrics"]["score"]["attribution"]
        assert incomplete["method"] == "incomplete" and "contributions" not in incomplete
        refuses(lambda: interactions.plan(list("ABCDE"), 10, 0))
        refuses(lambda: fit.impact(record | dict(orders=[list("AAAAB")])))
        record["metrics"]["score"]["coalitions"] *= 2
        refuses(lambda: fit.impact(record))
        return "bounded complete paths, explicit partial coverage, no missing value imputation"

    test("sampling honors budget, rejects malformed subsets and avoids false exactness", samples)

    def four():
        plan = interactions.plan(list("ABCD"), 16, 0)
        assert plan["mode"] == "exact" and len(plan["subsets"]) == 16
        record = observations(plan, lambda s: int(bool({"A", "B"} & s)) - int("C" in s))
        res = fit.impact(record)["metrics"]["score"]["attribution"]
        assert res["contributions"]["A"]["mean"] == res["contributions"]["B"]["mean"] == 0.25
        assert res["contributions"]["C"]["mean"] == -0.5 and res["contributions"]["D"]["mean"] == 0
        assert res["pairs"][0]["delta"]["mean"] == -0.5
        record["metrics"]["score"]["additive"] = False
        assert not fit.impact(record)["metrics"]["score"]["attribution"]["pairs"]
        return "two redundant parts, one harmful, one neutral"

    test("complete four-part comparison separates redundancy, harm and no contribution", four)
