"""Static discovery, reversible seam edits and paired product comparisons."""
from collections import defaultdict
import difflib
import math
import re
import statistics

import frankenmine as fm
import seams


def words(text):
    tokens = set(re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()))
    return tokens | {s[:-1] for s in tokens if len(s) > 4 and s.endswith("s") and not s.endswith("ss")}


def discover(graph, need, limit, include_report=False):
    """Two independent shortlists plus one-hop boundary witnesses. No donor imports."""
    return discover_many(graph, [need], limit, include_report)[0]


def discover_many(graph, needs, limit, include_report=False, *, resolved=None):
    """Analyze a bounded set of needs over one resolved donor snapshot."""
    if (not isinstance(needs, list) or not 1 <= len(needs) <= 32 or not 1 <= limit <= 24
            or any(not isinstance(q, str) or not words(q) for q in needs) or len(set(needs)) != len(needs)):
        raise ValueError("supply 1..32 distinct needs and a limit of 1..24")
    if resolved is None:
        resolved = seams.resolve_graph(graph)
    incoming, outgoing, calls = defaultdict(set), defaultdict(set), defaultdict(set)
    for edge in resolved["edges"]:
        incoming[edge["target"]].add(edge["source"])
        outgoing[edge["source"]].add(edge["target"])
    for edge in graph["edges"]:
        if edge.get("relation") == "call":
            calls[edge["source"]].update(words(edge["target"]))
    families = {
        "recovery": "retry backoff recover timeout cancel rollback reset errors exception",
        "state": "cache expire invalidate persist commit transaction save load lock dedupe",
        "boundary": "adapter transport encode decode parse convert resolve validate schema normalize",
        "lifecycle": "start stop close cleanup register shutdown init dispose",
        "policy": "config settings quota budget permissions auth verify limits",
    }
    groups = defaultdict(list)
    vocabulary_sets = {key: words(v) for key, v in families.items()}
    queries = [(words(q), []) for q in needs]
    for path in sorted(resolved["files"]):
        if seams.TEST_PATH.search(path):
            continue
        symbols = words(str(resolved["symbols"].get(path, [])))
        path_words = words(path)
        tokens = path_words | symbols | calls[path]
        for terms, ranked in queries:
            matches = sorted(terms & tokens)
            if matches:
                ranked.append((-len(matches), -len(path_words & terms), path, matches))
        for family, vocabulary in families.items():
            hits = sorted(tokens & vocabulary_sets[family])
            if hits:
                stem = path.split("/")[-1].split(".")[0]
                groups[family].append((stem.startswith("__"), stem not in vocabulary.split(),
                                       -len(words(stem) & set(hits)), -len(hits), path, hits))
    # Cycle through distinct concerns before taking a second unit in a family.
    diverse, used = [], set()
    for group in groups.values():
        group.sort()
    for i in range(max(map(len, groups.values()), default=0)):
        for family in families:
            group = groups[family]
            if len(diverse) >= limit or i >= len(group):
                continue
            *_, path, hits = group[i]
            if path not in used:
                diverse.append(dict(unit=path, family=family, signals=hits))
                used.add(path)
        if len(diverse) >= limit:
            break
    results, selections, boundaries = [], [], {}
    for need, (_, ranked) in zip(needs, queries):
        direct = [dict(unit=p, signals=m) for _, _, p, m in sorted(ranked)[:limit]]
        units = list(dict.fromkeys(x["unit"] for x in direct + diverse))
        selections.append(units)
        for p in units:
            if p not in boundaries:
                boundaries[p] = dict(unit=p, callers=sorted(incoming[p]), dependencies=sorted(outgoing[p]),
                                     tests=sorted(q for q in incoming[p] if seams.TEST_PATH.search(q)),
                                     effects=resolved["effects"].get(p, []))
        results.append(dict(revision=graph["revision"], need=need, requirements=direct, mechanisms=diverse,
                            boundaries=[boundaries[p] for p in units], omissions=graph.get("omissions", []),
                            unresolved=len(resolved["unresolved"]),
                            scope="Static leads only. Inspect callers and failure paths before deciding."))
    if include_report and boundaries:
        reports = seams.seam_report(graph, list(boundaries), resolved=resolved, comparisons=selections)
        for result, report in zip(results, reports):
            if report:
                result["report"] = report
    return results


def stage(source, spec, output):
    """Transform a pinned authored file only. Never execute or overwrite either file."""
    raw = fm.read_bounded(source)
    if not isinstance(spec, dict) or spec.get("sha256") != fm.digest(raw):
        raise ValueError("stale edit base")
    if source.suffix != output.suffix or not isinstance(spec.get("edits"), list) or not spec["edits"]:
        raise ValueError("keep the source suffix and supply edits")
    text = raw.decode("utf-8")
    changes = []
    for row in spec["edits"]:
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in ("before", "after", "contract")):
            raise ValueError("each edit needs before, after and contract")
        old, new = row["before"], row["after"]
        start = text.find(old)
        if (not old or start == -1 or text.find(old, start + 1) != -1 or old == new
                or fm.text_issue(row["contract"])):
            raise ValueError("require a unique changed anchor and concrete contract")
        changes.append((start, start + len(old), new, row["contract"]))
    changes.sort()
    if any(a[1] > b[0] for a, b in zip(changes, changes[1:])):
        raise ValueError("overlapping edits")
    result = text
    for start, end, new, _ in reversed(changes):
        result = result[:start] + new + result[end:]
    data = result.encode("utf-8")
    if len(data) > fm.LIMIT or data == raw:
        raise ValueError("oversized or unchanged edit")
    if source.suffix == ".py":
        try:
            compile(data, str(output), "exec", dont_inherit=True)
        except SyntaxError as exc:
            raise ValueError("invalid staged Python: " + str(exc)) from exc
    fm.write_new_bytes(output, data)
    return dict(base=spec["sha256"], staged=fm.digest(data), contracts=[c[3] for c in changes],
                syntax="compiled only" if source.suffix == ".py" else "unchecked",
                diff="".join(difflib.unified_diff(text.splitlines(True), result.splitlines(True),
                                                  str(source), str(output))))


def impact(record, expected=None):
    """Paired observations. Deltas are positive for improvements, in original metric units."""
    if not isinstance(record, dict):
        raise ValueError("expected an impact object")
    parts, cases, metrics = (record.get(k) for k in ("parts", "cases", "metrics"))
    for ids in (parts, cases):
        if (not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i.strip() for i in ids)
                or len(ids) != len(set(ids))):
            raise ValueError("expected unique nonempty parts and case IDs")
    if expected is not None and set(parts) != expected:
        raise ValueError("impact parts differ from selected parts")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("missing metrics")
    output = {}
    import interactions
    for name, m in metrics.items():
        if not name.strip() or not isinstance(m, dict) or m.get("direction") not in ("higher", "lower"):
            raise ValueError("metric needs a name and direction")
        sign = 1 if m["direction"] == "higher" else -1

        def values(row):
            if not isinstance(row, dict) or row.keys() != set(cases):
                raise ValueError(name + ": unmatched cases")
            if any(type(v) not in (int, float) or abs(v) > 1e100 or not math.isfinite(v) for v in row.values()):
                raise ValueError("expected finite bounded measurements")
            return [row[c] for c in cases]

        def summary(seq):
            return dict(mean=statistics.mean(seq), worst=min(seq), losses=[c for c, v in zip(cases, seq) if v < 0])

        def gain(a, b):
            return summary([sign * (x-y) for x, y in zip(a, b)])

        full, empty = values(m.get("full")), values(m.get("empty"))
        rows = {frozenset(parts): full, frozenset(): empty}
        for field in ("alone", "without"):
            if not isinstance(m.get(field), dict) or m[field].keys() != set(parts):
                raise ValueError(name + ": incomplete ablations")
            for p in parts:
                key = frozenset([p]) if field == "alone" else frozenset(parts) - {p}
                obs = values(m[field][p])
                if rows.setdefault(key, obs) != obs:
                    raise ValueError(name + ": same combination has conflicting observations")
        deltas = {k: gain(full, values(m.get(k))) for k in ("existing", "fresh", "empty")}
        marginal = {p: gain(full, rows[frozenset(parts)-{p}]) for p in parts}
        standalone = {p: gain(rows[frozenset([p])], empty) for p in parts}
        result = dict(direction=m["direction"], vs=deltas, marginal=marginal, standalone=standalone)
        if type(m.get("additive")) is not bool:
            raise ValueError("declare whether effects are additive")
        if m["additive"]:
            result["interaction"] = summary([sign * (full[i]-base-sum(rows[frozenset([p])][i]-base
                                                                       for p in parts))
                                              for i, base in enumerate(empty)])
        result["attribution"] = interactions.analyze(m, parts, rows, values, sign, summary,
                                                      record.get("orders", []), cases)
        output[name] = result
    return dict(cases=len(cases), metrics=output,
                scope="Recorded paired differences only. Inspect losses, uncertainty and costs before promotion.")
