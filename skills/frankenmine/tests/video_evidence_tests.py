"""Authored record/CLI contract tests. No video decoder, donor execution or agent qualification.

Removing video validation makes the positive CLI case fail. Removing individual checks lets the
corresponding malformed record pass. Expectations below are fixed before implementation.
The clip is an opaque authored identity blob, not a playable video. PNGs are real tiny images.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import traceback
import zlib

from fixture_builder import make_no_fusion, accept_review, fm, PACKAGE

SCRIPT = PACKAGE / "scripts/frankenmine.py"


def png(width, height, rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + bytes(rgb) * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def make_video_run(root):
    run = make_no_fusion(root)
    accept_review(run, root, reviewer="Synthetic video-contract reviewer")
    run["unresolved"] = []
    assets = {"media/clip.bin": b"Authored clip identity fixture. No playable media or runtime claim.\n",
              "media/parent.png": png(4, 3, (20, 30, 40)),
              "media/crop.png": png(2, 2, (20, 30, 40))}
    for rel, data in assets.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    hashed = lambda rel: dict(snapshot=rel, sha256=hashlib.sha256(assets[rel]).hexdigest())
    ev = dict(id="ev-video", type="video-frame", donor="game", revision=run["donors"][0]["revision"],
              path="authored-demo.bin", kind="present", observation="layout",
              scope="Inferred panel layout from the visible crop only",
              limitations="Sparse samples miss fast popups. Pixel content cannot establish runtime behavior.",
              **hashed("media/crop.png"),
              video=dict(clip=hashed("media/clip.bin"),
                         parent_frame=dict(hashed("media/parent.png"), clip_sha256=hashed("media/clip.bin")["sha256"]),
                         timeline=dict(timebase_num=1, timebase_den=1000, origin_pts=0, duration_pts=2000,
                                       start_pts=400, end_pts=900, frame_pts=633, frame_index=17),
                         transform=dict(parent_sha256=hashed("media/parent.png")["sha256"],
                                        crop=dict(x=1, y=1, width=2, height=2), rotation=0, scale=1),
                         extraction="Task-authored PNG samples; no extraction or playable-video claim"))
    run["evidence"].append(ev)
    for clue in run["discoveries"]:
        if clue["donor"] == "game":
            clue["evidence"] = ["ev-video"]
    part = run["candidates"][0]
    part.update(evidence=["ev-video"], unit="authored-demo.bin", source_language="visual")
    run["donors"][0]["languages"].append("visual")
    part["seam"] = dict(evidence=["ev-video"], adaptation="Infer layout only; author product interaction independently")
    # The authored text source remains separate rights evidence, never a relabelled transcript.
    return run


def run_tests(test, scratch, script=SCRIPT, only=None):
    root = scratch / "video-evidence"
    run = make_video_run(root)
    serial = 0

    def cli(record, *args, expected=0, raw=None):
        nonlocal serial
        serial += 1
        path = root / ("case-" + str(serial) + ".json")
        path.write_text(json.dumps(record, allow_nan=True), encoding="utf-8")
        command = [sys.executable, "-B", str(script), args[0], str(path), *map(str, args[1:])]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        receipt = dict(command=command, exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
        (root / ("cli-" + str(serial) + ".json")).write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        assert result.returncode == expected, receipt
        assert "Traceback" not in result.stderr, receipt
        if raw is not None:
            raw.append(receipt)
        return json.loads(result.stdout or result.stderr)

    def register(name, function):
        if only is None or name.startswith(only):
            test("video: " + name, function)

    def normal():
        result = cli(run, "check")
        assert result["status"] == "design-ready", result
        return result
    register("normal check accepts visual discovery candidate and seam", normal)

    def legacy():
        old = make_no_fusion(root / "legacy")
        accept_review(old, root / "legacy", reviewer="Synthetic legacy reviewer")
        old["unresolved"] = []
        assert fm.check(old, root / "legacy") == []
        for name in ("synthetic-run.json", "no-fusion-run.json"):
            record = fm.load_json(PACKAGE / "tests/fixtures/schema-1.0" / name)
            assert fm.record_schema_errors(record) == []
        return "1.1 text readiness and both frozen 1.0 shapes"
    register("legacy records remain valid", legacy)

    def reject(name, mutate):
        def case():
            record = copy.deepcopy(run)
            mutate(record)
            result = cli(record, "check", expected=2)
            assert result.get("errors") or result.get("reason"), result
            return result
        register(name, case)

    for target in ("clip", "parent_frame", "frame"):
        def change_hash(r, target=target):
            e = r["evidence"][-1]
            obj = e if target == "frame" else e["video"][target]
            obj["sha256"] = "0" * 64
        reject(target + " hash mismatch", change_hash)
    reject("donor revision mismatch", lambda r: r["evidence"][-1].update(revision="f" * 40))
    reject("wrong donor identity", lambda r: r["evidence"][-1].update(donor="missing-donor"))
    reject("parent bound to different clip", lambda r: r["evidence"][-1]["video"]["parent_frame"].update(clip_sha256="0" * 64))
    reject("crop bound to different parent", lambda r: r["evidence"][-1]["video"]["transform"].update(parent_sha256="0" * 64))
    for kind in ("wired", "author-tested", "observed", "OBSERVED", "invented"):
        reject("reject pixel runtime kind " + kind, lambda r, k=kind: r["evidence"][-1].update(kind=k))
    for kind in ("runtime", "click-causality", "", "unknown"):
        reject("bad observation " + repr(kind), lambda r, k=kind: r["evidence"][-1].update(observation=k))
    reject("narration is claimed", lambda r: r["evidence"][-1].update(observation="narration", kind="present"))

    for field, value in (("timebase_num", 0), ("timebase_den", -1), ("duration_pts", 0),
                         ("start_pts", -1), ("start_pts", 901), ("end_pts", 2001),
                         ("frame_pts", 399), ("frame_pts", 901), ("frame_index", -1),
                         ("frame_pts", 633.5), ("frame_pts", True), ("timebase_den", "1000"),
                         ("end_pts", float("nan")), ("end_pts", float("inf")),
                         ("end_pts", -float("inf")), ("end_pts", 1e309)):
        reject("invalid timestamp " + field + "=" + repr(value),
               lambda r, f=field, v=value: r["evidence"][-1]["video"]["timeline"].update({f: v}))
    for field, value in (("x", -1), ("y", 2), ("width", 0), ("width", 4), ("height", 3),
                         ("x", .5), ("x", True), ("y", float("nan")), ("width", float("inf"))):
        reject("invalid crop " + field + "=" + repr(value),
               lambda r, f=field, v=value: r["evidence"][-1]["video"]["transform"]["crop"].update({f: v}))
    for field, value in (("rotation", 45), ("rotation", True), ("scale", 0), ("scale", -1),
                         ("scale", 2), ("scale", float("nan")), ("scale", float("inf"))):
        reject("invalid transform " + field + "=" + repr(value),
               lambda r, f=field, v=value: r["evidence"][-1]["video"]["transform"].update({f: v}))

    for target in ("clip", "parent_frame", "frame"):
        for path in ("../outside", "/absolute", "C:/absolute", "a\\b", "a/../b", "a//b", "media/missing.png"):
            def unsafe(r, t=target, p=path):
                e = r["evidence"][-1]
                (e if t == "frame" else e["video"][t])["snapshot"] = p
            reject(target + " unsafe path " + path, unsafe)
    for field in ("video", "kind", "snapshot", "sha256", "observation", "revision"):
        reject("missing visual field " + field, lambda r, f=field: r["evidence"][-1].pop(f))
    for field in ("clip", "parent_frame", "timeline", "transform", "extraction"):
        reject("missing provenance " + field, lambda r, f=field: r["evidence"][-1]["video"].pop(f))
    reject("malformed video object", lambda r: r["evidence"][-1].update(video=[]))
    reject("mixed image and line metadata", lambda r: r["evidence"][-1].update(start_line=1, end_line=2))
    reject("untyped image cannot replace text", lambda r: r["evidence"][-1].pop("type"))
    reject("screenshot remains supporting only", lambda r: r["supporting_evidence"].append(copy.deepcopy(r["evidence"][-1])))
    reject("pixels cannot clear rights", lambda r: r["candidates"][0]["rights"].update(evidence=["ev-video"]))
    def code_route(r):
        part = r["candidates"][0]
        part.update(route="narrow-port", source_language="Python", closure=["none: No dependencies retained"])
        part["seam"].update({d: "Visual sample supplies no code boundary" for d in fm.SEAM_DIMENSIONS})
        part["rights"].update(route="permission")
    reject("pixels cannot qualify code reuse", code_route)
    reject("disconnected visual crosswalk", lambda r: r["evidence"].pop())
    reject("pixels cannot promote tested state", lambda r: (r.update(mode="implementation"),
           r["candidates"][0].update(implementation="tested")))

    def boundary():
        results = []
        for target in ("parent_frame", "frame"):
            for i, data in enumerate((b'{"width":2,"height":2}', b"plain transcript\n",
                                      png(2, 2, (1, 2, 3))[:-8],
                                      png(2, 2, (1, 2, 3)).replace(b"IDAT", b"JUNK"),
                                      png(3, 2, (1, 2, 3)))):
                record = copy.deepcopy(run)
                rel = "media/bad-" + target + str(i) + ".png"
                (root / rel).write_bytes(data)
                e = record["evidence"][-1]
                obj = e if target == "frame" else e["video"][target]
                obj.update(snapshot=rel, sha256=hashlib.sha256(data).hexdigest())
                if target == "parent_frame":
                    e["video"]["transform"]["parent_sha256"] = obj["sha256"]
                # Parent dimensions 3x2 can still contain the original crop, so force an out-of-bounds crop.
                if target == "parent_frame" and i == 4:
                    e["video"]["transform"]["crop"].update(x=2)
                results.append(cli(record, "check", expected=2))
        return results
    register("image bytes and dimensions are checked beyond metadata", boundary)

    def variants():
        for observation in ("inventory", "layout", "motion", "editorial-cut", "narration"):
            record = copy.deepcopy(run)
            record["evidence"][-1].update(observation=observation,
                                        kind="claimed" if observation == "narration" else "present")
            assert cli(record, "check")["errors"] == []
        record = copy.deepcopy(run)
        record["evidence"][-1]["video"]["timeline"].update(origin_pts=-1000, frame_pts=633)
        record["evidence"][-1]["video"]["transform"].update(rotation=90)
        assert cli(record, "check")["errors"] == []
        return "five scoped observations, nonuniform PTS, negative clip origin and quarter-turn transform"
    register("supported observations and VFR coordinates", variants)

    def helpers():
        report_path = root / "DOSSIER.md"
        cli(run, "report", "--output", report_path)
        text = report_path.read_text(encoding="utf-8").replace("\\", "")
        for expected in ("ev-video", "633", "1000", "400", "900", "parent.png", "crop.png"):
            assert expected in text, (expected, text)
        packet = root / "packet"
        cli(run, "review-packet", "--output", packet)
        for rel in ("media/clip.bin", "media/parent.png", "media/crop.png"):
            assert (packet / "files" / rel).read_bytes() == (root / rel).read_bytes()
        packet_text = (packet / "PACKET.md").read_text(encoding="utf-8")
        assert "633" in packet_text and "1000" in packet_text and "crop.png" in packet_text
        incomplete = copy.deepcopy(run)
        e = incomplete["evidence"][-1]
        for obj in (e, e["video"]["clip"], e["video"]["parent_frame"]):
            obj.pop("sha256")
        stamped = root / "stamped.json"
        cli(incomplete, "stamp", "--output", stamped)
        saved = fm.load_json(stamped)
        assert saved["evidence"] == run["evidence"]
        assert cli(saved, "check")["errors"] == []
        mismatch = copy.deepcopy(run)
        mismatch["evidence"][-1]["video"]["clip"]["sha256"] = "0" * 64
        bad_stamp = root / "bad-stamp.json"
        cli(mismatch, "stamp", "--output", bad_stamp, expected=2)
        assert fm.load_json(bad_stamp)["evidence"][-1]["video"]["clip"]["sha256"] == "0" * 64
        cli(run, "handoff", "--output", root / "HANDOFF.json")
        return "report, review-packet copies, nested stamp hashes and handoff"
    register("normal authoring and report entrypoints retain visual provenance", helpers)


    def nested_sources(record):
        for target in ("clip", "parent_frame"):
            obj = record["evidence"][-1]["video"][target]
            data = (root / obj["snapshot"]).read_bytes()
            rel = "review-source/" + target + "/source" + (".png" if target == "parent_frame" else ".bin")
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data)
            obj["snapshot"] = rel

    for target in ("clip", "parent_frame"):
        for location in ("exact-source", "source-folder"):
            def oracle_separation(target=target, location=location):
                record = copy.deepcopy(run)
                nested_sources(record)
                obj = record["evidence"][-1]["video"][target]
                oracle = obj["snapshot"]
                if location == "source-folder":
                    oracle = "review-source/" + target + "/oracle.py"
                    (root / oracle).write_bytes((root / "oracle.py").read_bytes())
                record["tests"][0].update(oracle=oracle,
                    oracle_sha256=hashlib.sha256((root / oracle).read_bytes()).hexdigest())
                result = cli(record, "check", expected=2)
                assert any("donor file or sits in a donor snapshot folder" in e for e in result["errors"]), result
                return result
            register("review R1 " + target + " oracle " + location, oracle_separation)

    def independent_oracle():
        record = copy.deepcopy(run)
        nested_sources(record)
        rel = "review-product/oracle.py"
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes((root / "oracle.py").read_bytes())
        record["tests"][0].update(oracle=rel)
        result = cli(record, "check")
        assert result["status"] == "design-ready", result
        return result
    register("review R1 distinct product oracle remains accepted", independent_oracle)

    png_cases = (
        ("empty palette after image", 2), ("numeric chunk name", 2), ("reserved chunk bit", 2),
        ("nonconsecutive image chunks", 2), ("empty palette before image", 2),
        ("bad palette length", 2), ("oversized palette", 2), ("duplicate palette", 2),
        ("valid palette after image", 2), ("valid optional palette", 0),
        ("valid consecutive image chunks", 0), ("valid ancillary chunks", 0))
    for variant, expected in png_cases:
        def chunk_structure(variant=variant, expected=expected):
            results = []
            def chunk(name, data):
                return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
            for target, width, height in (("frame", 2, 2), ("parent_frame", 4, 3)):
                header = (b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                stream = zlib.compress((b"\0" + bytes((20, 30, 40)) * width) * height)
                image, end = (b"IDAT", stream), (b"IEND", b"")
                palette = (b"PLTE", bytes((20, 30, 40)))
                first, second = (b"IDAT", stream[:4]), (b"IDAT", stream[4:])
                text = (b"tEXt", b"Comment\0Authored PNG fixture")
                variants = {
                    "empty palette after image": [header, image, (b"PLTE", b""), end],
                    "numeric chunk name": [header, (b"0000", b""), image, end],
                    "reserved chunk bit": [header, (b"text", b""), image, end],
                    "nonconsecutive image chunks": [header, first, text, second, end],
                    "empty palette before image": [header, (b"PLTE", b""), image, end],
                    "bad palette length": [header, (b"PLTE", b"x"), image, end],
                    "oversized palette": [header, (b"PLTE", b"x" * 771), image, end],
                    "duplicate palette": [header, palette, palette, image, end],
                    "valid palette after image": [header, image, palette, end],
                    "valid optional palette": [header, palette, image, end],
                    "valid consecutive image chunks": [header, first, (b"IDAT", b""), second, end],
                    "valid ancillary chunks": [header, text, image, text, end],
                }
                data = b"\x89PNG\r\n\x1a\n" + b"".join(chunk(*item) for item in variants[variant])
                rel = "media/review-" + variant.replace(" ", "-") + "-" + target + ".png"
                (root / rel).write_bytes(data)
                record = copy.deepcopy(run)
                ev = record["evidence"][-1]
                obj = ev if target == "frame" else ev["video"][target]
                obj.update(snapshot=rel, sha256=hashlib.sha256(data).hexdigest())
                if target == "parent_frame":
                    ev["video"]["transform"]["parent_sha256"] = obj["sha256"]
                result = cli(record, "check", expected=expected)
                if expected == 2:
                    assert any("PNG" in e for e in result["errors"]), result
                else:
                    assert result["status"] == "design-ready", result
                results.append(result)
            return results
        register("review R2 PNG " + variant, chunk_structure)

    for category in ("motion", "editorial-cut", "narration"):
        def observation_output(category=category):
            record = copy.deepcopy(run)
            record["evidence"][-1].update(observation=category,
                                         kind="claimed" if category == "narration" else "present")
            dossier = root / (category + "-report.md")
            packet = root / (category + "-packet")
            cli(record, "report", "--output", dossier)
            cli(record, "review-packet", "--output", packet)
            for path in (dossier, packet / "PACKET.md"):
                text = path.read_text(encoding="utf-8").replace("\\", "")
                line = next(line for line in text.splitlines() if line.startswith("- ev-video ["))
                assert "observation " + category in line, (path, line)
                assert ("[claimed]" if category == "narration" else "[present]") in line, line
            return dict(category=category, dossier=str(dossier), packet=str(packet / "PACKET.md"))
        register("review R3 observation output " + category, observation_output)

    for basis in ("idea", "code"):
        def reimplementation_route(basis=basis):
            record = copy.deepcopy(run)
            part = record["candidates"][0]
            part.update(route="reimplementation", basis=basis,
                        closure=["none: Independently authored implementation retains no donor dependencies"])
            part["seam"].update({dimension: "n/a: Independently authored product owns this boundary; source supplies layout"
                                 for dimension in fm.SEAM_DIMENSIONS})
            part["deltas"] = [dict(dimension=dimension, status="not-applicable",
                                  reason="n/a: Visual source supplies layout and transfers no language-level semantics")
                              for dimension in fm.SEMANTIC_DIMENSIONS]
            record["decision"].update(choice="fusion", rationale="Retain independently reimplemented visible behavior")
            if basis == "code":
                part["rights"]["route"] = "permission"
            result = cli(record, "check", expected=0 if basis == "idea" else 2)
            if basis == "idea":
                assert result["status"] == "design-ready", result
            else:
                assert len(result["errors"]) == 1 and "video pixels cannot qualify donor code reuse" in result["errors"][0], result
            return result
        register("review route reimplementation basis " + basis, reimplementation_route)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--script", type=Path, default=SCRIPT)
    parser.add_argument("--only")
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Tests require assertions")
    args.output.mkdir(parents=True, exist_ok=False)
    temp = args.output.resolve() / "tmp"
    temp.mkdir()
    os.environ["TMP"] = os.environ["TEMP"] = str(temp)
    tempfile.tempdir = str(temp)
    if args.freeze:
        record = make_video_run(args.output / "fixture")
        (args.output / "fixture/run.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        (args.output / "video_evidence_tests.py").write_bytes(Path(__file__).read_bytes())
        hashes = {p.relative_to(args.output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted(args.output.rglob("*")) if p.is_file()}
        (args.output / "SHA256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
        print(json.dumps(dict(status="frozen", files=len(hashes))))
        return 0
    records = []
    def test(name, function):
        try:
            records.append(dict(name=name, status="pass", detail=function()))
        except Exception:
            records.append(dict(name=name, status="fail", raw=traceback.format_exc()))
    run_tests(test, args.output, script=args.script, only=args.only)
    result = dict(total=len(records), passed=sum(r["status"] == "pass" for r in records),
                  failed=sum(r["status"] == "fail" for r in records), tests=records)
    (args.output / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 1 if result["failed"] or not result["total"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
