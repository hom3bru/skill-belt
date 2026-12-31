# Public editions

Westack Skills publishes author-owned public editions of seven skills. This page records where each edition comes from, what was left out and what was changed for publication. The [current editions](#current-editions) come first; [earlier editions](#earlier-editions) are kept as history.

## Current editions

| Skill | Edition | Source |
| --- | --- | --- |
| westack | 0.3.1 | Canonical commit `37feb98` |
| adopt-adapt | 3.0.0-grok-draft.r38 | Local source snapshot, identified by its manifest hash [below](#adopt-adapt-r38) |
| Frankenmine | 0.3.9 | Canonical commit `eb57b99` |
| Carrier Pigeon | 0.15.1 | This repository, commit `7935abe` |
| Jobscura | 0.5.0 | This repository, commit `45a7b9c` plus one later fix, `fb914d1` |
| Rule Or Reason | 0.2.0 | Local source snapshot; no released source commit is claimed |
| deep-dive | 0.1.0 | Canonical commit `afd76b6` |

[public-build.json](../public-build.json) lists every omitted file and every changed file, with the reason for each change. All other published files are copied from the source unchanged, except the package manifests and Jobscura's copy of the [shared profile guide](../shared/user-profile.md), which the build writes.

Per-skill manifests identify the published bytes rather than claiming equality with the canonical sources. Skill snapshots and overlays preserve byte fidelity across Git checkout platforms. New validation results should be generated from the current checkout; private historical logs are not bundled as release evidence.

The helpers and synthetic fixtures were independently authored. Source references credit the research lineage and do not imply that third-party implementations are bundled, endorsed or comprehensively qualified. See the skills' research and provenance notes and the root [ownership notice](../NOTICE.md).

Full agent effectiveness, repeated comparative model trials, native host behavior and hostile-filesystem security remain outside the scope of a passing collection check.

## How an edition is built

```sh
python -B scripts/build_public.py [--adopt-adapt DIR] [--frankenmine DIR] [--westack DIR] [--carrier-pigeon DIR] [--jobscura DIR] [--rule-or-reason DIR] [--deep-dive DIR] [--check]
python -B scripts/generate_manifest.py
python -B scripts/verify.py
```

Each `DIR` is a source copy of the skill directory, extracted outside this repository. Most canonical sources are private, so only the maintainer can run those rebuilds; anyone can run the other two commands. For a source with a release commit, read it with `git archive <commit>` and use its `skills/<name>` directory; `git archive <commit>:<subdir>` drops the repository's `.gitattributes` and changes line endings.

The build copies the canonical skill into a staging directory inside this repository and drops the `exclude` globs listed in [public-build.json](../public-build.json). It then applies that skill's overlays: public replacement files under `public-overlays/<skill>/`, each pinned to the SHA-256 of the canonical file it was derived from. An optional `description` override replaces only the SKILL.md description line, pinned the same way. If a pinned canonical file has changed, the build fails until the overlay is re-derived. adopt-adapt's `release.json` is not copied: the build regenerates it with the skill's own `scripts/package.py` after the excludes, so it hashes exactly the published files.

The staged copy must also:

- contain no links or junctions;
- pass the leak-pattern scan and the local-link check;
- carry `references/evidence-vocabulary.md` byte-identical to `shared/evidence-vocabulary.md`, when the skill links to it.

Only when every named skill passes is `skills/<name>` replaced. `--check` stages and checks without replacing anything. The report gives source and edition tree hashes, so a rebuild can be compared byte for byte. Canonical sources are only read. A private identifier that is useless to readers is removed in the canonical source rather than overlaid.

Policy: omit private build and session identifiers, machine-specific transcripts and local audit logs; keep contracts, runnable tests, source URLs and inspection limits.

## Details of the current editions

### westack 0.3.1

This edition omits records of earlier releases and private inputs: the 0.2.0 package manifest, the build inputs, the artifact review and every test receipt except `usage-trials.json`, which the acceptance results cite. Seven files are overlaid: the README, one line of the changelog, `provenance/RIGHTS.md`, `provenance/lineage.json`, `references/evidence-vocabulary.md` (the shared v4 copy), `tests/acceptance-results.json` and the skill's rename guard, which no longer lists the omitted files. Every other published file is byte-identical to the source commit, and nothing is generated. Development after 0.3.1 has not been published here.

westack (then called estack) 0.3.0 passed a blind not-worse check; 0.3.1 is the same content under the new name. The check does not establish superiority, general effectiveness or host qualification.

### Adopt-adapt r38

The r38 draft comes from the local source snapshot with release manifest SHA-256 09f9b7e8874f9f1a8a458691a7568881986a6cb248553b8573fd2bb632e10efa. The public build excludes eight private resources, keeps the neutral routing and test overlays, and publishes a separate changelog. Further overlays correct instructions that did not match the shipped helpers. The build regenerates the package manifest from the public files. The optional completion hook ships as source. Host settings, trust grants and local research records stay outside the package. The skill keeps its DRAFT status, and formal multi-host qualification remains incomplete; see [verification](adopt-adapt-verification.md).

### Frankenmine 0.3.9

The source snapshot is `eb57b992b4d7953836b8f56b992b63ccca108903`. This edition includes changes from 0.3.5 through 0.3.9. The [contributor notes](../skills/frankenmine/references/research.md#contributor-refresh-through-039) map changes from five upstream contributors to local implementations. The package adds no runtime dependency on those repositories.

The public build retains the previous historical evidence exclusions and synthetic fixture. Overlays remove local session references and personal attribution from release prose and test introductions, and correct instructions that did not match the helpers. Package checks validate the distributed files and synthetic behavior. Live-agent qualification remains separate. Two known limits remain: implementation receipts do not record the oracle hash they ran against, and uppercase hexadecimal commit pins are accepted.

### Carrier Pigeon 0.15.1

Carrier Pigeon 0.15.1 adds configurable human identity and version-aware legacy
signature/approval handling. Public examples use anonymous identities. Existing
mailbox data and Windows Hello keys are not migrated or modified automatically.
The earlier 0.15.0 live-qualification records remain historical evidence; the
0.15.1 identity work is checked through isolated regression fixtures. Overlays
correct instructions that described older delivery and listener behavior. The
[identity proposal](carrier-pigeon-identity-proposal.md) records what is not built yet.

### Jobscura 0.5.0

Jobscura 0.5.0 was edited directly in this repository on top of the published
0.4.1 snapshot (see its [changelog](../skills/jobscura/CHANGELOG.md)). A later fix to
`scripts/board_feed.py` and `tests/test_audit_board.py` was also made here, in `fb914d1`.
The overlays are pinned to 0.5.0 files, so a build from an older source fails instead of
replacing this edition. The two files from `fb914d1` are not pinned: a build from
`45a7b9c` alone passes and reverts that fix, so copy both files into the source first.

Jobscura 0.4.1 derives from the Application Assistant
0.3.0 workflow source, including the November 2 tracking update. Its package
identifier and six original workflow names remain compatible. The sanitized edition adds a suite router,
loadable user-context schema/example/validator, privacy controls and deterministic
packaging. Private contact metadata, user settings, historical audit material and
the binary tracker fixture are excluded. The fictional XLSX case is generated at
test runtime. No personal
tracker or application records are imported. The collection ownership notice
applies; publication does not grant an open-source license. The private audit
archive is not a public build input and must never be copied wholesale into the repository.

### Rule Or Reason 0.2.0

This edition comes from the local non-Git canonical snapshot, which is byte-identical to isolated build commit `2dc74ab` (its baseline commit `c1d7689` is the exact 0.1.1 snapshot). It adds a separate schema-v2 study helper: obligation-map checks, selective cascade accounting, a frozen threshold/policy seal, per-case provenance exclusions, custodian-held blind packets, Wilson/exact McNemar/Newcombe bounds and four scoped verdicts. It also adds discovery and lifetime templates and 39 tests. The v1 helper and its 20 tests are unchanged. The private project profile stays excluded. Hash-pinned overlays omit private project names, the owner's name and one machine path. Two of them, `references/lifetime.md` and `scripts/controls.py`, cover source defects that the next source version should remove; the public `scripts/controls.py` accepts a different output folder from the source. Later overlays correct statements that still described 0.1.x. Evidence is synthetic and unit-tested only. No qualification pilot, real workload or comparative effectiveness result is claimed, and no released source commit is claimed.

### Deep-dive 0.1.0

Deep-dive 0.1.0 is built from canonical commit `afd76b6`, including deeper-dive and check-work. The private development changelog is excluded. The source record outside the skill directory is not part of the build, so it is not included here. The retained test suite explicitly uses the collection's existing Carrier Pigeon validator. The collection ownership notice continues to govern distribution. Overlays say that the Palette library is a separate, optional tool.

## Owner attribution

The root `NOTICE.md` and `README.md` credit the owner by name. Skill files and
owner profile references use a neutral label, so no name becomes another user's
default. Copyright, proprietary status, reuse limits and third-party
attribution are preserved. Existing public Git history is not rewritten.
Profile deny-list values stay in the local profile outside Git. Only an example with placeholders ships.

## Earlier editions

These records describe editions that have since been replaced. They are not evidence about the current ones.

### Early November 2026

| Skill | Edition | Omitted | Changed or overlaid |
| --- | --- | --- | --- |
| Frankenmine | 0.2.0, generated | `evidence/` except `evidence/synthetic-run/` (14 files): receipts, logs and review records that carry machine paths and private project names are excluded rather than rewritten | Nine overlays, each with its reason in `public-build.json`: one research note is a redacted public copy, with its expected published hash in `scripts/package.py` and its entry in `research/SOURCE_PROVENANCE.json` updated explicitly; one eval case names a generic recipient; four documents (README, BUILD_REPORT, the live-agent protocol and the research lineage note) are updated for the omitted `evidence/` files and the redacted note; and the skill's rename guard (`tests/westack_rename_tests.py`) drops its allowlist rows for the omitted receipts and plants its receipt control in `BUILD_REPORT.md`. That last overlay is an edition adaptation to the omitted receipts, not a change of the guard: the guard requires every receipt on its allowlist to exist, and the receipts are omitted here because they carry machine paths and private project names. The overlay is still needed in 0.3.9. Every other published file is byte-identical to the 0.2.0 release commit (cae8888). |
| adopt-adapt | 3.0.0-grok-draft.r18, generated scoped draft | The eight private files that the skill's own `package.py` declares: project profiles and their rules, aliases and machine-root hints, the historical archive and the tests that need them | Two overlays: a public changelog and the unchanged neutral routing evals. The canonical SKILL.md description was already recipient-neutral and needed no override. `release.json` was regenerated by the skill's own manifest. Apart from inherited owner anonymization in SKILL.md and the SELF profile, and the two anonymous-ownership privacy tests from the current base, every other published file is byte-identical to canonical commit `4d3322dd52e6ff2057ac53e22b0267ac6f0a736e`. The proprietary terms are unchanged; the owner label remains user. See [thesis and research](adopt-adapt-thesis.md) and [scoped verification](adopt-adapt-verification.md). |
| Rule Or Reason | 0.1.1, initial source-derived skill | Private project navigation profile; machine/session research records are not included | Two hash-pinned overlays generalize the comprehensive spec and retain a path-free skill-use log; the canonical entrypoint is already project-neutral. Helper, 20 tests, Unicode fixtures and portable mechanisms remain. No released source commit, donor runtime or comparative effectiveness result is claimed. |

Frankenmine 0.2.0 and adopt-adapt r16 each passed a pre-registered blind before/after comparison against the version they replace: not worse at 8 pairs each, with no new hard failure. That is the whole claim; it does not establish superiority, general effectiveness or host qualification. The editions carry the versions the skills were released under. They replace the earlier hand-made editions (Frankenmine 0.1.2-portfolio.2, adopt-adapt r13-portfolio.1), and no portfolio suffix is applied because adopt-adapt's own tests pin its version string.

The r18 edition included r17's open mechanism discovery thesis and r18's captured local legal citations. The r17 comparison tied at 6/6 cases and 53/54 points; discovery superiority was not established. Native checks are reported by exact surface and condition in the [scoped verification note](adopt-adapt-verification.md). Raw local research and host-session transcripts are not redistributed.

The r18 adopt-adapt edition was regenerated from an isolated r18 release copy with only the owner label changed in its skill metadata and SELF profile.

### November 6, 2026 release

The release branch retained westack and Carrier Pigeon byte-for-byte from the default-branch base. Their canonical trees were outside that update. Jobscura stayed at 0.4.1 from commit `3a5fae8`, with hash-pinned overlays removing own-account URLs and linking the shared local profile. Its schema annotation used a neutral URN. Schema fields, loader behavior and plugin identity were unchanged. The build added the shared profile reference and regenerated `package-files.json` from the reviewed edition bytes. No personal application context or unreleased 0.6 workflow was imported.

Frankenmine 0.2.1 was built from canonical commit `6c971f7`, retaining its speed-round fixes, Palette logging and shared-profile pointer. Existing evidence exclusions and hash-pinned edition adaptations were kept. The edition design-spec and package-pin changes were explicit, with original received-source hashes retained separately from the public-edition digest.

Adopt-adapt r24.2 derived from canonical `7769cdc`, following the six-file r24.1 salvage commit `c39f21d` and Palette branch `584fc22`. Its approved word ceilings were unchanged. The Palette entrypoint pointer moved to the review record to make room for the profile reference. The eight private resources stayed excluded, trigger evals kept their neutral overlay and release.json was regenerated after staging. Canonical gates collected 503 tests with 502 passed and the documented Windows symlink skip. These package and helper checks left formal behavioral and multi-host qualification incomplete.

### December 1, 2026: adopt-adapt r24.7 and Frankenmine 0.3.4

This update read full repository archives at adopt-adapt commit `406d2142b39983bb251587ce6000c103b0849202` and Frankenmine commit `5d6c51ffd0275c0763e4fd2bfb43b5acb52bf9ed`. The skill subdirectories were the build inputs. Other skill snapshots stayed exactly as in the collection base at the time.

Adopt-adapt retains eight private-resource exclusions and the unchanged, hash-pinned neutral trigger-eval overlay. Its public changelog is re-derived for r24.3 through r24.7, omitting private thread identifiers, development paths and local review records. The skill adds optional video evidence and independent build-own guidance, checker enforcement and explicit activation/mechanism proof at ALREADY-COVERED. The source-approved word ceilings are retained. Its release manifest is regenerated from the selected public bytes. Wording controls and local helper checks do not establish native activation, model compliance or formal multi-host qualification.

Frankenmine retains the fourteen historical evidence exclusions and the authored synthetic-run fixture. README, package and rename-guard overlays are re-derived against 0.3.4; new required resources, release checks and repository receipt allowances remain. Additional overlays replace private conversation, owner attribution and real-library run metadata with neutral descriptions. The seam-playbook sources omit private research hash prefixes; its wording test pins two public provenance phrases instead. All public donor pins, helper behavior assertions and negative controls remain. A frozen-tree test pins the exact 22-file public projection after the canonical 36-file digest is checked separately. The historical design-spec redaction, its package hash and source-provenance distinction remain explicit. The collection rename allowance covers the same two historical mentions in the new changelog overlay as in its published copy.

The new design comparison, continuation seam ledger, standard-library JS/TS seam inventory and cut-vector helpers, video evidence and requirement-to-test trace retain their declared limitations. In particular, implementation receipts do not bind the oracle hash they ran against, and uppercase hexadecimal commit pins remain accepted. This edition does not fix those source limitations or claim live-agent qualification.

Private profiles, local receipts and review transcripts are not runtime requirements of either edition. Public code still supports explicitly supplied private profiles and evidence at runtime. Palette guidance describes the optional public command interface and missing-tool fallback; no library records or local configuration are bundled. Existing ownership and proprietary terms are unchanged.

For this update only, local preparation ran the collection manifest/structure checks and these two skills' suites, and full collection verification was deferred to CI before publication.
