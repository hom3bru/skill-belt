# What verification establishes

The collection verifier runs the root rejection controls and all seven bundled toolkit suites. It checks published-byte manifests and local references before and after those tests. The package fixtures are authored local cases; no model service, donor runtime, credentials or external product is needed.

| Layer | Evidence | Limit |
| --- | --- | --- |
| Collection checks | Snapshot hashes, local links, privacy-pattern controls, evidence-vocabulary copies (required where a skill links to one, and always byte-identical to `shared/evidence-vocabulary.md`), a rename guard and nonempty test counts | A bounded scan is not proof that every possible sensitive value was identified. |
| Helper and contract tests | Valid and invalid records, stale evidence, rights/provenance relationships, task startup and recovery | Consistency cannot authenticate a reviewer, receipt or permission. |
| Authored product fixtures | Executed positive/broken examples | Small cases do not establish general task quality or benefit. |
| Agent and host evaluation | Protocols retained with each skill | General effectiveness, native host enforcement and comparative model results remain unqualified. |

The rename guard fails on the retired skill name, or on a doubled `w` prefix on westack, in any published file text or path. The allowlist in `scripts/verify.py` names each kept occurrence with the keep rule that allows it: a receipt or log, an older changelog entry, a hash-pinned input, a wire identifier, the other project that owns the old name, a real path outside this repository, or one "then called" statement of history per file.

Each check has 900 seconds by default; `--timeout SECONDS` changes it. The adopt-adapt suite alone takes about three minutes on an idle Windows machine, so a timeout on a busy machine means "rerun", not "failed". The summary records each check's duration, and a timed-out check keeps its partial output.

The one Windows exception is `test_research.ResearchTests.test_linked_source_entry_is_rejected` with reason `symlink creation unavailable`. It is reported visibly, cannot count as passed, and is not allowed on Linux. All-skipped suites and every other skip are rejected. The verifier never changes host permissions to force that test to run.

## Updating a snapshot

Make the change in the canonical source, or in `public-build.json` and `public-overlays/`, and preserve the skill's existing scope and tests. Then regenerate the edition with `scripts/build_public.py` (see [provenance](provenance.md)); do not edit anything under `skills/` by hand. Where the canonical source is private or not available, write the overlay, its `public-build.json` entry and the same bytes under `skills/`, so the next build gives the same result. The build regenerates adopt-adapt's `release.json` and Jobscura's `package-files.json`; after a change made without a build, regenerate the affected file yourself. Then refresh the collection's published-byte identities and verify:

```sh
python -B scripts/generate_manifest.py
python -B scripts/verify.py
```

Changing a source note with a pinned expected digest also requires an explicit provenance update in that skill; do not change a hash merely to hide an unexpected difference. A regenerated manifest identifies the chosen bytes, not their truth or historical fidelity.

Jobscura adds context/schema/version validation, no-reference-read and no-value-log
controls, private-file and corrupted-package rejection, deterministic archive checks
and the existing packet-helper regression suite. XLSX uses an already-installed
optional dependency; without it, the suite verifies the explicit unsupported-input
error. Passing instruction/link checks do not prove future reminder delivery.

## Local-profile checks

`user_profile.check_files` reads the local profile at verification and staged-build time. It rejects configured identifiers, personal paths in plain or JSON-escaped forms, and a real profile file in the publication. Diagnostics omit matched values. The owner's full name is allowed once in the root `NOTICE.md` copyright line and once in the root `README.md` "Built by" line; the same name anywhere else is rejected. Synthetic broken-copy controls cover case, path separators, Unicode escapes, malformed profiles and filename leakage. A missing local profile leaves the generic privacy checks active and is recorded as unconfigured.

Deep-dive runs its retained suite with `DEEP_DIVE_CP_VALIDATOR` set explicitly to this collection's retained Carrier Pigeon validator. Missing validators and empty, failing or skipped suites fail verification. These are schema, instruction and link checks.
