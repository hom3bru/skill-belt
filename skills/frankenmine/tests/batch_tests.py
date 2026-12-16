"""Regression controls for sharing static work without sharing conclusions."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import discovery_batch as batch
import fit
import frankenmine as fm
import interactions
import seams
from composition_tests import observations
from fit_tests import refuses


def run_tests(test, scratch):
    root = scratch / "batch-038"
    donor = root / "source"
    donor.mkdir(parents=True)
    files = {"api.py": "from parser import parse\n", "parser.py": "import kernel\ndef parse(x): return x\n",
             "kernel.py": "def compute(x): return x\n", "hidden.py": "def rollback(): pass\n",
             "test_entry.py": "import api\n", "other.py": "def separate(): pass\n"}
    for name, text in files.items():
        (donor / name).write_text(text, encoding="utf-8")
    needs = ["parse", "compute", "noMatchAnywhere", "separate"]

    def snapshot(pin="baseline"):
        return fm.inspect_python(donor, pin)

    def shared():
        graph = snapshot()
        expected = [fit.discover(graph, q, 3, True) for q in needs]
        with patch.object(seams, "resolve_graph", wraps=seams.resolve_graph) as resolve, \
                patch.object(seams, "unit_files", wraps=seams.unit_files) as unit, \
                patch.object(seams, "paths_from", wraps=seams.paths_from) as path:
            data = batch.build(graph, needs, 3, True)
            assert resolve.call_count == 1
            assert unit.call_count == len(data["units"])
            assert path.call_count == len(data["chains"])
            assert sum(map(len, data["chains"].values())) > path.call_count
        restored = [batch.expand(json.loads(json.dumps(data)), q) for q in needs]
        assert restored == expected
        summary = batch.summary(data)
        assert summary["selections"] > summary["unique_units"]
        assert not summary["queries"][2]["matched"]
        assert "hidden.py" in summary["queries"][2]["selected"]
        assert any("independent mechanism" in reason for reason in summary["priority"]["hidden.py"])
        return "one resolution and one calculation per cut or directed path with exact round trip"

    test("batch keeps separate rankings, counterexamples and per-need paths without recomputing cuts", shared)

    def light():
        graph = snapshot()
        with patch.object(seams, "seam_report", side_effect=AssertionError("unrequested cut")):
            data = batch.build(graph, needs, 2, False)
            assert data["units"] == {} and data["chains"] == {}
            assert batch.expand(data, needs[0]) == fit.discover(graph, needs[0], 2)
        refuses(lambda: batch.summary(data, data))
        for invalid in [[], ["same", "same"], [" "], [str(i) for i in range(33)]]:
            refuses(lambda: batch.build(graph, invalid, 2, True))
        empty = root / "empty"
        empty.mkdir()
        (empty / "x.py").write_text("def do_work(): pass", encoding="utf-8")
        blank = batch.build(fm.inspect_python(empty, "empty"), ["unmatched"], 2, True)
        assert not blank["units"] and not batch.expand(blank, "unmatched")["boundaries"]
        return "light path skips cuts and empty selection stays empty"

    test("summary-only discovery skips expensive work and enforces batch size", light)

    def views():
        graph = root / "graph.json"
        graph.write_text(fm.encode(snapshot()), encoding="utf-8")
        output = root / "results.json"
        args = SimpleNamespace(command="discover-batch", graph=graph, need=needs, report=True, limit=3,
                               output=output, previous=None, previous_sha256=None)
        info = batch.command(args)
        refuses(lambda: batch.command(args))
        show = SimpleNamespace(command="show-discovery", batch=output, sha256=info["sha256"], unit=None, need="parse")
        assert batch.command(show) == fit.discover(snapshot(), "parse", 3, True)
        show.unit = "parser.py"
        assert batch.command(show)["detail"]["closure"]["files"] == ["kernel.py", "parser.py"]
        show.unit = "nonexistent"
        refuses(lambda: batch.command(show))
        show.unit = None
        output.write_bytes(output.read_bytes() + b" ")
        refuses(lambda: batch.command(show))
        return "unit and need views reuse the same immutable result and refuse drift"

    test("saved batch requires the original digest and refuses overwrite", views)

    def changes():
        old = batch.build(snapshot(), needs, 3, True)
        same = batch.build(snapshot("new"), needs, 3, True)
        assert not batch.differences(old, same)["revisit"]
        for name in ["kernel.py", "test_entry.py", "api.py"]:
            target = donor / name
            target.write_text(files[name] + "# changed\n", encoding="utf-8")
            try:
                new = batch.build(snapshot("changed"), needs, 3, True)
                diff = batch.summary(new, old)["changes"]
                assert name in diff["revisit"]["parser.py"] and "other.py" not in diff["revisit"], diff
            finally:
                target.write_text(files[name], encoding="utf-8")
        same["common"]["unresolved"] = 1
        assert set(batch.differences(old, same)["revisit"]) == set(same["units"])
        dropped = batch.build(snapshot(), ["separate"], 1, True)
        assert "kernel.py" in batch.differences(old, dropped)["dropped"]
        assert "compute" in batch.differences(old, dropped)["changed_needs"]
        return "both sides of the boundary and transitive tests invalidate, unrelated cuts stay independent"

    test("incremental review notices dependencies, callers, tests, omissions and dropped leads", changes)

    def javascript():
        js = root / "typescript"
        js.mkdir()
        (js / "read.ts").write_text("import {decode} from './codec';\nexport function read() {return decode()}", encoding="utf-8")
        (js / "codec.ts").write_text("export function decode() {return 7}", encoding="utf-8")
        graph = seams.inspect_js(js, "ts-pin")
        queries = ["read", "decode", "no-such-need"]
        data = batch.build(graph, queries, 3, True)
        assert all(batch.expand(data, q) == fit.discover(graph, q, 3, True) for q in queries)
        changed = json.loads(json.dumps(data))
        changed["snapshot"]["config"] = {"status": "changed"}
        assert batch.differences(data, changed)["broad_review"]
        return "TS closure and scope preserved"

    test("JS and TS batch preserves graph semantics and reopens changed config", javascript)

    def prioritize():
        parts = list("ABCDEF")
        requested = [["A", "B"]]
        plan = interactions.plan(parts, 16, 37, requested)
        assert len(plan["subsets"]) == 16 and ["A", "B"] in plan["subsets"]
        assert ["C", "D", "E", "F"] in plan["subsets"]
        data = observations(plan, lambda s: (1 if "C" not in s else -1) * int({"A", "B"} <= s))
        result = fit.impact(data)["metrics"]["score"]["attribution"]
        ab = next(pair for pair in result["pairs"] if pair["parts"] == ["A", "B"])
        assert ab["reversals"] == ["normal"] and ab["contexts"] == 2 and ab["possible"] == 16
        assert result["method"] == "incomplete" and "contributions" not in result
        for bad in [[["A", "Z"]], [["A", "A"]], [["A", "B"], ["B", "A"]]]:
            refuses(lambda: interactions.plan(parts, 24, 1, bad))
        refuses(lambda: interactions.plan(parts, 15, 37, requested))
        assert interactions.plan(parts, 64, 37, requested)["mode"] == "exact"
        return "targeted pair exposes a hidden reversal without claiming exhaustive attribution"

    test("priority pairs reserve both backgrounds without dropping required baselines", prioritize)

    def paths():
        import random
        rng = random.Random(39)
        checked = 0
        for size in (2, 7, 34):
            nodes = list(range(size))
            for _ in range(20):
                adjacency = {v: sorted(x for x in nodes if rng.random() < 0.16) for v in nodes}
                goals = {i: {i, (i+1) % size} for i in nodes}
                starts = {rng.choice(nodes), rng.choice(nodes)}
                actual = seams.paths_from(starts, goals, adjacency)
                for i, goal in goals.items():
                    assert actual[i] == seams.shortest_chain(starts, goal, adjacency)
                    checked += 1
        assert seams.unit_files(r"src\lib", {"src/lib/a.py": {}, "src/other.py": {}}) == ["src/lib/a.py"]
        return checked

    test("shared traversal preserves ties, cycles, overlapping goals and unreachable paths", paths)

    def phases():
        source = ("import defer/* gap */* as later from './a';\n"
                  "import source/* gap */moduleData from './b';\n"
                  "import source from './c';\nimport defer from './d';\n")
        edges = seams.find_imports(seams.Lexer(source).run(), [])
        assert [(e["kind"], e["names"]) for e in edges] == [
            ("defer-import", ["*"]), ("source-import", ["default"]),
            ("import", ["default"]), ("import", ["default"])], edges
        return "deferred namespaces, source imports and ordinary default bindings"

    test("phase syntax adjacent to comments preserves exporter names", phases)

    def evidence_status():
        graph = snapshot("same")
        path = donor / "other.py"
        path.write_text("changed = True", encoding="utf-8")
        try:
            before = batch.build(graph, ["parse"], 1, True)
            info = batch.summary(before)
            assert "other.py" not in before["units"]
            assert info["analysis_status"] == "completed" and info["evidence_status"] == "gaps"
            key, = info["gaps"]
            assert info["gaps"][key]["detail"] == dict(path="other.py", status="hash-mismatch")
            again = batch.build(dict(graph, revision="next"), ["parse"], 1, True)
            assert batch.differences(before, again)["recurring"] == [key]
        finally:
            path.write_text(files["other.py"], encoding="utf-8")
        after = batch.build(graph, ["parse"], 1, True)
        delta = batch.differences(before, after)
        assert delta["no_longer_observed"] == before["gaps"] and delta["broad_review"]
        assert "resolved" not in delta
        assert batch.summary(after)["evidence_status"] == "no-detected-gaps"
        before.pop("gaps")
        assert not batch.differences(before, after)["prior_gap_tracking"]
        return "a successful scan can include stale unselected sources, with no automatic closure"

    test("REA status and gap history distinguish execution, observation and resolution", evidence_status)
