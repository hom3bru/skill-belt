"""Video-intake instruction and example checks, without runtime-capability claims.

Failing scenario: a UI demo with an editorial cut becomes a claimed interactive
flow, while its frame citations omit clip/time/crop identity. The scoped reference
must be reachable from intake and output, and preserve explicit uncertainty.
Broken-copy controls remove that connection or a required provenance field.
"""
import copy
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "video-evidence.md"


def read_reference(root):
    """Follow the actual intake and output links, not a supplied reference body."""
    for page in ("source-intake.md", "output-template.md"):
        text = (root / "references" / page).read_text(encoding="utf-8")
        if not re.search(r"\[[^\]]+\]\(video-evidence\.md\)", text):
            raise ValueError(f"video evidence disconnected from {page}")
    return (root / "references" / REFERENCE).read_text(encoding="utf-8")


def example(text):
    return json.loads(re.search(r"```json\n(.*?)\n```", text, re.S).group(1))


def missing_provenance(value):
    clip, frame = value.get("clip", {}), value.get("frame", {})
    required = {
        "clip.sha256": clip.get("sha256"),
        "clip.rights": clip.get("rights"),
        "frame.sha256": frame.get("sha256"),
        "frame.index": frame.get("index"),
        "frame.pts": frame.get("pts"),
        "frame.timebase": frame.get("timebase"),
        "frame.crop": frame.get("crop"),
        "frame.transforms": frame.get("transforms"),
        "frame.parent_sha256": frame.get("parent_sha256"),
    }
    return [key for key, field in required.items() if field is None]


def unbound_observations(value):
    frames = {frame["id"]: frame for frame in value.get("frames", [])}
    problems = []
    for observation in value["visible_sequence"]:
        frame = frames.get(observation.get("frame_id"))
        if frame is None or (frame["pts"] * frame["timebase"][0] /
                             frame["timebase"][1]) != observation["time_s"]:
            problems.append(observation)
    return problems


class VideoEvidenceTests(unittest.TestCase):
    def test_reference_is_reachable_from_both_normal_guidance_paths(self):
        self.assertIn("# Video evidence", read_reference(ROOT))

    def test_example_preserves_temporal_and_crop_provenance(self):
        value = example(read_reference(ROOT))
        self.assertRegex(value["clip"]["sha256"], r"^[0-9a-f]{64}$")
        for frame in value["frames"]:
            self.assertEqual(missing_provenance({"clip": value["clip"], "frame": frame}), [])
            self.assertRegex(frame["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(frame["crop"], [0, 0, 640, 360])
            self.assertEqual(frame["parent_sha256"], value["clip"]["sha256"])
        self.assertEqual(value["example_status"], "synthetic illustration; hashes are placeholders, no capture receipt")

    def test_each_observation_resolves_to_its_own_timestamped_frame(self):
        self.assertEqual(unbound_observations(example(read_reference(ROOT))), [])

    def test_example_separates_visible_sequence_from_inferred_flow(self):
        value = example(read_reference(ROOT))
        self.assertEqual(value["visible_sequence"][1]["transition"], "editorial cut")
        self.assertEqual(value["inferred_flow"][0]["status"], "unconfirmed")
        self.assertIn("runtime check", value["inferred_flow"][0]["falsifier"])
        self.assertIn("occluded", value["unknowns"])
        self.assertIn("hidden application behavior", value["unknowns"])

    def test_rights_and_shared_ladder_are_explicit(self):
        text = read_reference(ROOT)
        self.assertIn("[shared evidence vocabulary](evidence-vocabulary.md)", text)
        self.assertIn("[legal gate](legal.md)", text)
        self.assertIn("Withhold unlicensed distinctive-design reproduction", text)
        self.assertIn("PRESENT", text)
        self.assertIn("CLAIMED", text)
        self.assertIn("OBSERVED", text)

    def test_optional_tools_and_capture_limits_remain_explicit(self):
        text = read_reference(ROOT)
        for phrase in ("variable-frame-rate", "sampling gaps", "image access is unavailable",
                       "existing host image input", "authorization", "instruction-bearing"):
            self.assertIn(phrase, text)


class BrokenCopyControls(unittest.TestCase):
    def test_disconnecting_intake_or_output_fails_the_reachability_check(self):
        # An in-memory filesystem keeps the control within the test's read path.
        from unittest.mock import patch
        original = Path.read_text
        for page in ("source-intake.md", "output-template.md"):
            with self.subTest(page=page):
                def broken(path, *args, **kwargs):
                    text = original(path, *args, **kwargs)
                    return text.replace("(video-evidence.md)", "(disconnected.md)") if path.name == page else text
                with patch.object(Path, "read_text", broken):
                    with self.assertRaisesRegex(ValueError, "disconnected"):
                        read_reference(ROOT)

    def test_missing_crop_or_timestamp_fails_the_example_contract(self):
        value = example(read_reference(ROOT))
        for field in ("crop", "pts", "parent_sha256", "sha256"):
            with self.subTest(field=field):
                broken = copy.deepcopy(value)
                del broken["frames"][0][field]
                self.assertIn("frame." + field, missing_provenance({"clip": broken["clip"], "frame": broken["frames"][0]}))

    def test_unbound_or_mistimed_observation_fails(self):
        value = example(read_reference(ROOT))
        for field, replacement in (("frame_id", "missing"), ("time_s", 9.0)):
            with self.subTest(field=field):
                broken = copy.deepcopy(value)
                broken["visible_sequence"][1][field] = replacement
                self.assertEqual(unbound_observations(broken), [broken["visible_sequence"][1]])


if __name__ == "__main__":
    unittest.main()
