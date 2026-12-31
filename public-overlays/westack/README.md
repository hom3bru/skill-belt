# westack 0.3.1 — experimental portable skill

westack is the engineering skill in the Westack Skills collection: one workflow for investigating, planning, building, repairing, reviewing and verifying a change. It has one discoverable [SKILL.md](SKILL.md), nine selectively loaded modules and a shared task/evidence/review contract. It uses the host's tools and permissions. It installs no runtime, hooks, model routing, telemetry or donor packs.

Maturity: phase 1 skill with a small phase 2 consistency validator and deterministic local fixtures. Live model evaluations, independent human rubrics and actual host qualification are not-run. No comparative efficacy or multi-host behavior claim.

0.3.1 is the 0.3.0 build of westack (then called estack), renamed with no behaviour change (see [lineage](provenance/lineage.json)).

## Install

Copy this whole folder into your host's skill location and keep its files together. [Host notes](hosts/README.md) give the location for Codex, Claude Code and Cursor, and what has and has not been tested there. Check for an existing `westack` folder first and do not overwrite unrelated work. If your host does not discover the skill, ask it to read `westack/SKILL.md` and follow the relevant references; that is manual loading, not a native installation. To uninstall, remove only the copied folder.

## Use

Examples: “Use westack to fix this one failing arithmetic test”; “westack investigate: find the cause without editing”; “westack review this patch against the supplied acceptance criteria.” Clear tiny work takes the short path. Missing independent reviewers or sandbox boundaries remain explicit limitations.

For a persistent build, [start a canonical task](examples/start-task.md) with `validate.py init`; it records context without granting permissions or inventing completed work. To check a persistent task, use the command in [SKILL.md](SKILL.md): `validate.py task` with `--repo` recomputes patch and revision from disk, and you supply the scope label and an authorized evidence root. Scripts execute no recorded task commands. An exit of zero means consistency-only, not semantic proof. The [contract](contracts/README.md) explains how records bind to the observed repository.

## Check this package

The instruction skill can be read without Python or Node. The validator needs Python 3.10+; the test suite also requires an already installed Node with node:test support. No dependencies are installed. From this folder run:

```text
python scripts/validate.py package .
python tests/run.py
```

[Acceptance results](tests/acceptance-results.json) map the 20 pilot cases to deterministic fixtures, as recorded for 0.3.0. Full independent pilot qualification remains 19 not-run, with the host denied-path case blocked/unsupported. [Evaluation](tests/EVALUATION.md) states what the tests do and do not show.

## Sources

[Source decisions](provenance/decisions.json) credit the design influences, [continuation findings](provenance/continuation.md) record the source study, and [rights](provenance/RIGHTS.md) state what may be reused. The [changelog](CHANGELOG.md) lists each release.

This edition omits four kinds of record that the changelog mentions: the 0.2.0 package manifest, the build inputs, the artifact review and all test receipts except `tests/results/usage-trials.json`. They describe earlier releases and inputs that are not published here.
