"""Compact, snapshot-scoped discovery. Prior batches can prioritize review, never grant proof."""
import json

import fit
import seams
import frankenmine as fm


def fingerprint(value):
    return fm.digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def build(graph, needs, limit, report):
    resolved = seams.resolve_graph(graph)
    results = fit.discover_many(graph, needs, limit, report, resolved=resolved)
    first = results[0]
    common = {key: first[key] for key in ("revision", "mechanisms", "omissions", "unresolved", "scope")}
    boundaries, units, chains, queries = {}, {}, {}, []
    for result in results:
        paths = []
        for row in result["boundaries"]:
            paths.append(row["unit"])
            boundaries[row["unit"]] = row
        item = dict(need=result["need"], requirements=result["requirements"], paths=paths)
        if "report" in result:
            detail = result["report"]
            for row in detail["units"]:
                units[row["unit"]] = row
            for chain in detail["chains"]:
                chains.setdefault(chain["from"], {})[chain["to"]] = chain["chain"]
            item["report"] = {k: v for k, v in detail.items() if k not in ("units", "chains")}
        queries.append(item)
    # A hash of the actual inventory separates otherwise identical labels and revisions.
    snapshot = dict(graph=fingerprint(graph), adapter=graph["adapter"], analyzer=graph.get("tool_version"),
                    root=graph.get("root"), config=graph.get("tsconfig"),
                    files={n["id"]: n["sha256"] for n in graph["nodes"]})
    # Stable questions survive a new revision. The enclosing snapshot identifies
    # which observation raised them. Disappearance never establishes resolution.
    gaps = {}

    def record(kind, detail):
        key = fingerprint([snapshot["root"], snapshot["adapter"], kind, detail])
        gaps[key] = dict(kind=kind, detail=detail)

    for path, status in resolved["source_status"].items():
        if status not in ("read", "graph"):
            record("source", dict(path=path, status=status))
    for edge in resolved["unresolved"]:
        record("unresolved-edge", edge)
    for omission in common["omissions"]:
        record("inventory-omission", omission)
    for query in queries:
        if not query["requirements"]:
            record("unmatched-need", query["need"])
    config = snapshot["config"] or {}
    if config.get("extends_followed") is False or config.get("status", "").startswith("unreadable"):
        record("configuration", config)
    return dict(format="frankenmine-discovery-1", snapshot=snapshot, common=common, limit=limit, gaps=gaps,
                detailed=report, queries=queries, boundaries=boundaries, units=units, chains=chains)


def expand(batch, need):
    """Reconstruct the original single-need output without rerunning graph analysis."""
    query = next((q for q in batch["queries"] if q["need"] == need), None)
    if query is None:
        raise ValueError("need absent from discovery batch")
    paths = query["paths"]
    result = dict(revision=batch["common"]["revision"], need=need, requirements=query["requirements"],
                  mechanisms=batch["common"]["mechanisms"], boundaries=[batch["boundaries"][p] for p in paths])
    result.update({k: batch["common"][k] for k in ("omissions", "unresolved", "scope")})
    if "report" in query:
        chains = [{"from": a, "to": b, "chain": batch["chains"][a][b]} for a in paths for b in paths if a != b]
        result["report"] = dict(query["report"], units=[batch["units"][p] for p in paths], chains=chains)
    return result


def differences(old, new):
    """Prioritize callers, tests, and dependencies in both revisions, including deleted edges."""
    previous, current = old["snapshot"], new["snapshot"]
    before, after = previous["files"], current["files"]
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    wide = (not old["detailed"] or not new["detailed"] or
            any(previous[k] != current[k] for k in ("root", "adapter", "analyzer", "config")) or
            any(b["common"]["unresolved"] or b["common"]["omissions"] for b in (old, new)))
    wide = wide or any("gaps" not in b or any(g["kind"] in ("source", "configuration")
                                             for g in b["gaps"].values()) for b in (old, new))
    revisit = {}
    for path, unit in new["units"].items():
        prior = old["units"].get(path)
        if not prior:
            revisit[path] = ["new selection"]
            continue
        related = set()
        for u in (prior, unit):
            related.update(u["closure"]["files"])
            related.update(u["dependents"]["transitive"])
        touched = sorted(related & changed)
        if wide or prior != unit or touched:
            revisit[path] = touched or ["scope, unresolved edges or boundary changed"]
    old_queries = {q["need"]: q for q in old["queries"]}
    new_queries = {q["need"]: q for q in new["queries"]}
    prior = old.get("gaps", {})
    current = new.get("gaps", {})
    return dict(changed_files=sorted(changed), broad_review=wide, revisit=revisit,
                prior_gap_tracking="gaps" in old,
                recurring=sorted(prior.keys() & current.keys()),
                no_longer_observed={k: prior[k] for k in sorted(prior.keys() - current.keys())},
                changed_needs=sorted(k for k in old_queries.keys() | new_queries.keys()
                                     if old_queries.get(k) != new_queries.get(k)),
                dropped=sorted(old["boundaries"].keys() - new["boundaries"].keys()),
                scope="Static review routing only. Reassess changed requirements, runtime and rights separately.")


def summary(batch, previous=None):
    shared = batch["common"]
    priority = {}
    for path, row in batch["boundaries"].items():
        reasons = list(batch["units"].get(path, {}).get("review", []))
        if row["effects"]:
            reasons.append("inspect state and effects")
        if reasons:
            priority[path] = reasons
    # Preserve donor-only leads that every need-led pass would have missed.
    matched = {item["unit"] for q in batch["queries"] for item in q["requirements"]}
    for item in shared["mechanisms"]:
        if item["unit"] not in matched:
            priority.setdefault(item["unit"], []).append("challenge dismissal of independent mechanism")
    queries = [dict(need=q["need"], selected=q["paths"], matched=bool(q["requirements"]))
               for q in batch["queries"]]
    result = dict(revision=shared["revision"], graph=batch["snapshot"]["graph"], detailed=batch["detailed"],
                  analysis_status="completed", evidence_status="gaps" if batch["gaps"] else "no-detected-gaps",
                  gaps=batch["gaps"],
                  queries=queries, independent=batch["common"]["mechanisms"], priority=priority,
                  omissions=shared["omissions"], unresolved=shared["unresolved"],
                  unique_units=len(batch["boundaries"]), selections=sum(len(q["paths"]) for q in batch["queries"]),
                  scope="Review unmatched needs and counterevidence. Absence of a warning does not qualify a seam.")
    if previous is not None:
        if not batch["detailed"] or not previous["detailed"]:
            raise ValueError("incremental review requires two detailed batches")
        result["changes"] = differences(previous, batch)
    return result


def load(path, sha256):
    raw = fm.read_bounded(path)
    if not isinstance(sha256, str) or fm.digest(raw) != sha256:
        raise ValueError("batch digest mismatch")
    data = fm.parse_json_bytes(raw)
    if not isinstance(data, dict) or data.get("format") != "frankenmine-discovery-1":
        raise ValueError("expected a discovery batch")
    return data


def command(args):
    if args.command == "show-discovery":
        batch = load(args.batch, args.sha256)
        if args.unit:
            if args.unit not in batch["units"]:
                raise ValueError("unit absent or no detailed report")
            return dict(revision=batch["common"]["revision"], graph=batch["snapshot"]["graph"],
                        boundary=batch["boundaries"][args.unit], detail=batch["units"][args.unit],
                        batch_gaps=batch.get("gaps"),
                        omissions=batch["common"]["omissions"], unresolved=batch["common"]["unresolved"])
        return expand(batch, args.need)
    if bool(args.previous) != bool(args.previous_sha256):
        raise ValueError("supply previous batch and digest together")
    prior = load(args.previous, args.previous_sha256) if args.previous else None
    batch = build(fm.load_json(args.graph), args.need, args.limit, args.report)
    result = summary(batch, prior)
    if args.output:
        payload = json.dumps(batch, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        if len(payload) > fm.LIMIT:
            raise ValueError("batch exceeds 8 MiB, split the needs or request fewer detailed units")
        fm.write_new_bytes(args.output, payload)
        result["sha256"] = fm.digest(payload)
    return result
