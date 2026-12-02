"""Run frozen focused tests against disposable broken package copies; never edit the source package."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

PACKAGE = Path(__file__).resolve().parents[1]
MUTANTS = (
    ("full-gate-removed", "scripts/frankenmine.py",
     'if c["phase"] in ("rejected", "deferred"):', 'if False:  # broken-copy control'),
    ("british-spelling-only", "scripts/frankenmine.py", 'licen[cs]', 'licenc'),
    ("structured-rights-ignored", "scripts/frankenmine.py",
     'rights.get("status") in ("restricted", "unknown")', 'False'),
    ("selected-rights-gate-removed", "scripts/frankenmine.py",
     'if rights["status"] != "reviewed" or rights["route"] == "unresolved":', 'if False:'),
    ("pattern-lesson-only", "scripts/frankenmine.py",
     'if not plan or text_issue(plan) or _NA_FORM.match(plan) or _NONE_FORM.match(plan):', 'if False:'),
    ("test-links-ignored", "scripts/frankenmine.py",
     'return problems\n\n\ndef licence_exclusion',
     'return [p for p in problems if "test" not in p and "negative" not in p]\n\n\ndef licence_exclusion'),
    ("lite-exclusion-gate-removed", "scripts/lite_check.py",
     'if status in ("blocked", "rejected", "deferred") and ident not in accounted:', 'if False:'),
    ("lite-plan-validation-removed", "scripts/lite_check.py",
     'fm.salvage_errors(salvage, tests_by_id)', '[]'),
    ("copy-restriction-removed", "references/seams-and-bridges.md",
     'no copied code, text, weights or assets', 'copy whatever is useful'),
    ("exposure-limit-removed", "references/seams-and-bridges.md",
     'Reading code is not clean-room', 'Reading code establishes clean-room'),
)
TARGETS = {
    "full-gate-removed": "cannot disappear",
    "british-spelling-only": "prose-only license",
    "structured-rights-ignored": "overrides misleading",
    "selected-rights-gate-removed": "never clears selected restricted reuse",
    "pattern-lesson-only": "not-applicable independent plan",
    "test-links-ignored": "unknown build test reference",
    "lite-exclusion-gate-removed": "blocked license donor cannot disappear",
    "lite-plan-validation-removed": "pattern-only lesson alone fails",
    "copy-restriction-removed": "policy preserves",
    "exposure-limit-removed": "policy preserves",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--omit", action="append", default=[], choices=tuple(TARGETS))
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    records = []
    mutants = [m for m in MUTANTS if m[0] not in args.omit]
    for name, rel, old, new in mutants:
        target = out / name / "package"
        shutil.copytree(PACKAGE, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        path = target / rel
        text = path.read_text(encoding="utf-8")
        assert old in text and old != new, (name, old)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(target / "tests/licence_salvage_tests.py"),
                                 "--output", str(out / name / "receipt"), "--only", TARGETS[name]],
                                capture_output=True, text=True, timeout=180)
        receipt_path = out / name / "receipt/results.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.exists() else {}
        failures = [r["name"] for r in receipt.get("tests", []) if r["status"] == "fail"]
        # A crash or syntax error is not a detected semantic mutation.
        detected = result.returncode == 1 and bool(failures)
        records.append(dict(name=name, path=rel, removed=old, replacement=new, detected=detected,
                            returncode=result.returncode, failed_tests=failures, stdout=result.stdout,
                            stderr=result.stderr, test_filter=TARGETS[name],
                            mutated_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        (out / "results.json").write_text(json.dumps(dict(total=len(mutants), executed=len(records),
            detected=sum(r["detected"] for r in records), controls=records), indent=2) + "\n", encoding="utf-8")
        print(name + ": " + ("detected" if detected else "NOT DETECTED"), flush=True)
    return int(not all(r["detected"] for r in records))


if __name__ == "__main__":
    raise SystemExit(main())
