"""Build a deterministic review archive from a verified static import closure."""
from collections import defaultdict
import io
from pathlib import PurePosixPath
import zipfile

import frankenmine as fm
import seams


def extract(root, graph_path, pin, units, output):
    raw = fm.read_bounded(graph_path)
    if fm.digest(raw) != pin:
        raise ValueError("inventory hash mismatch")
    graph = fm.parse_json_bytes(raw)
    if not isinstance(graph, dict) or not isinstance(graph.get("revision"), str) or not graph["revision"].strip():
        raise ValueError("expected a pinned inventory")
    if fm.is_link(root) or not root.is_dir() or (output is not None and output.resolve().is_relative_to(root.resolve())):
        raise ValueError("use a real source directory and a separate output area")
    # Rebuild from the explicit root. Never follow a root or file list supplied by an imported graph.
    adapter = graph.get("adapter")
    if adapter == "python-ast":
        current = fm.inspect_python(root, graph["revision"])
    elif adapter == "js-lexer-lite":
        current = seams.inspect_js(root, graph["revision"])
    else:
        raise ValueError("unsupported graph")
    if graph != current:
        raise ValueError("inventory drift, regenerate and review the graph")
    resolved = seams.resolve_graph(current)
    files, deps = resolved["files"], defaultdict(set)
    for edge in resolved["edges"]:
        deps[edge["source"]].add(edge["target"])
    if adapter == "python-ast":
        for name in files:
            for parent in PurePosixPath(name).parents:
                init = str(parent / "__init__.py")
                if init in files and init != name:
                    deps[name].add(init)
    if not units or len(set(units)) != len(units):
        raise ValueError("supply distinct units")
    starts = {f for unit in units for f in seams.unit_files(unit, files)}
    members = seams.reach(starts, deps)
    if not members or len(members) > 2048:
        raise ValueError("empty or oversized extraction")
    if len({name.casefold() for name in members}) != len(members):
        raise ValueError("case-colliding archive paths")
    issues = [x for x in resolved["unresolved"] + resolved["assets"] if x["source"] in members]
    unavailable = [p for p in members if resolved["source_status"][p] not in ("graph", "read")]
    # A parse failure could mask a local import as an external package.
    omissions = [o for o in graph["omissions"] if not o.endswith(": skipped directory/link")
                 or o.split(": ", 1)[0].split("/")[-1] not in seams.SKIPPED_DIRECTORIES]
    manifest = dict(format="frankenmine-closure-1", revision=graph["revision"], graph_sha256=pin,
                    adapter=adapter, units=units, files=[], unresolved=issues, unavailable=sorted(unavailable),
                    external=[e for e in resolved["external"] if e["source"] in members],
                    callers=sorted({e["source"] for e in resolved["edges"]
                                    if e["target"] in members and e["source"] not in members}),
                    omissions=omissions, excluded=graph["omissions"],
                    scope="Static source review only. Check configuration, runtime dependencies, rights and tests.")
    config = graph.get("tsconfig", {})
    manifest["tsconfig"] = config
    blocked = bool(issues or unavailable or omissions or config.get("extends_followed") is False
                   or config.get("status", "").startswith("unreadable"))
    manifest["status"] = "blocked" if blocked else "reviewable"
    bundle = {}
    total = 0
    for name in sorted(members):
        data = fm.local_bytes(root, name)
        total += len(data)
        if total > 32 * 1024 * 1024:
            raise ValueError("review archive exceeds 32 MiB of source")
        if fm.digest(data) != files[name]["sha256"]:
            raise ValueError("source changed during extraction")
        manifest["files"].append(dict(path=name, sha256=files[name]["sha256"], direct=name in starts,
                                      dependencies=sorted(deps[name]), effects=resolved["effects"].get(name, [])))
        if output is not None and not blocked:
            bundle["source/" + name] = data
    if output is None or blocked:
        return manifest
    if output.suffix != ".zip":
        raise ValueError("select a new .zip output")
    bundle["manifest.json"] = fm.encode(manifest).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, data in sorted(bundle.items()):
            entry = zipfile.ZipInfo(path)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    payload = buffer.getvalue()
    fm.write_new_bytes(output, payload)
    return dict(manifest, archive_sha256=fm.digest(payload))
