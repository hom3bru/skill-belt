# Changelog

## 0.3.9 — 2026-12-15

- Separate successful discovery from evidence gaps. Track recurring and disappearing observations across snapshots, including stale Python files outside the shortlist.

- Index direct import edges and share shortest-path searches across destinations. Accept Windows separators for graph units and distinguish deferred namespace and source-phase JS imports from default bindings. See [lineage](references/research.md).

## 0.3.8 — 2026-12-15

- Resolve a donor once per batch and calculate each selected cut once. Retain independent mechanism picks, per-need rankings and report details. Load individual views by digest.
- Compare saved snapshots to focus verification on changed callers, dependencies and tests. Reserve high-risk interaction pairs before sampling. See [batch discovery](references/batch.md).

## 0.3.7 — 2026-12-15

- Stage named function edits, including conservative Python renames. Review callers and package a pinned import closure without executing it.
- Freeze subset budgets, calculate exact Shapley contributions or explicit order averages and surface context-dependent pair reversals. See [composition](references/composition.md).

## 0.3.6 — 2026-12-15

- Discover Python and JS/TS boundaries by need and mechanism family. Reuse the resolved graph for cut comparisons.
- Reconcile source reads, carry findings into decisions and reuse unchanged ranges. Older records remain readable.
- Stage anchored edits in new files. Measure full, isolated and removed contributions against two baselines and surface case-level regressions. See [fit](references/fit.md) and tests/fit_tests.py.
- Clarify the continuation instruction about deferred entries.

## 0.3.5 — 2026-12-06

The 0.3.5 update applies lessons from the December 2026 skill-dna review of discovery and evidence handling. Schema 1.1 gains two optional fields without a version bump.

- **Review fixes.** Need/coverage negation stops at clause boundaries and normalizes curly apostrophes; donor risks share the file:line evidence rule; contracts describe disposition withholding. Added regression tests for the refusal path and version-only risk evidence.
- **Review packet (item 3).** `review-packet` lists every candidate by ID with its disposition withheld in every record, not only records with designs. Through 0.3.4 a record without designs listed only selected parts, so a rejected or deferred part never reached the reviewer. The packet and `REVIEW-TEMPLATE.md` now ask "Which listed candidate looks under-rated or wrongly dropped, and on what evidence?" In the speed work an under-rating check raised 3 value-1 leads to value 2. The packet withholds each part's disposition, but its ownership, interactions and derived independent pairs are drawn from the selected parts, so it no longer claims the selection itself is withheld: it tells the reviewer the selection can be inferred there. This leak has existed for records with designs since 0.3.1.
- **Stereotype labels (item 4).** A reason for stitching no lawful donor code, or for dropping a capability, that opens with a label for what the source is or does (`X is a Y`, `X is not a Y`, `X does A, not B`) is refused unless it cites file:line evidence of the mismatch, or says no open need requires the part or another part covers it. "Cypress is a browser test framework" and "Radar fetches feeds, not signed archives" lost real findings and both passed the 0.3.4 rule: the first names no domain word. Both are now refused; the lite Prior seams table uses the same rule. Backticks, quotes, a typographic apostrophe, a second sentence, a leading `Rejected:` and a long opening clause do not hide a label; a negated need or coverage phrase ("does not overlap") and a version shaped like file:line ("v12.3:1") do not excuse one.
- **Query ledger (item 6).** `discovery_searches[].outcome` is `results`, `none` or `error`. The schema keeps it optional so records written before 0.3.5 still load, render ("outcome not recorded") and pack; `check` names the missing field on each row. A `results` row needs sources considered, a `none` or `error` row chooses nothing, and `considered` may now be empty. A continuation keeps every `discovery_searches` row of its `prior_record`, failed and empty queries included, with its source, query, date and any recorded outcome unchanged; a pre-0.3.5 row may gain its outcome. contracts.md asks for greps inside a donor and negative searches as rows, and for each "searched X" claim to name its row.
- **Donor risks (item 7).** Optional `donors[].risks[]` `{code, evidence, status, scope}`, the shape of adopt-adapt's `ledger.donor_risks`. Evidence must cite file:line or a URL, and an empty `risks` list is refused: a screened donor lists each code it checked, absent ones included. Codes are not validated against adopt-adapt's list. A `present` risk refuses that donor as a selected `dependency`; another route is left to review. `report` and `review-packet` show the risks.
- **Deep-dive intake (item 5).** continue-synthesis.md registers a deep-dive or deeper-dive `REPORT.md`'s Top picks and Inventory IDs as queued donors through `init --decisions`, with the report's hash in `catalogue_id`. Every entry is registered; triage happens afterwards as deferred, blocked or unprocessed with a reason. Text only: the report format is not pinned, so no parser was written.
- **Plans search (item 2).** Before a need is rated down or a lesson stays a hypothesis for want of a stated need, search every `<plans_dir>` status folder and the project's rules, skip held-out evaluation records and the run's own plan, and record where the search ran. A plan found there becomes a brief requirement citing its path, or the lesson stays a `hypothesis:` naming it; how a plan ranks against a need the user stated is left unsettled, as the report's section 3 leaves it. In contracts.md and continue-synthesis.md; not checked.
- **Batch reads and large donors (items 9, 10).** The seam playbook's FIND step batches independent reads into one turn and claims no speed-up frankenmine has not measured. Above a stated size, two or three independent pickers shortlist files and coverage is recorded as "N of M files read"; this is labelled a hypothesis, untested on fresh sources.
- **Answer tier (item 12).** The Answer reply ends its design list with one line per donor's final state. To keep SKILL.md at 1,695 of 1,695 words without dropping a rule, the Answer bullet says "any requested dossier" for "any dossier the user asked for" and the helper line says "(or `python3`)" for "(use `python3` where `python` is absent)"; the README keeps the full wording. Step 6 keeps "A selected design is not a tested component". The reading set stays at 3,136 of 3,137.

Tests: `tests/speed_lessons_tests.py` adds 11 cases. Each code rule is fed broken inputs it must refuse beside accepted controls (both real stereotype strings plus four look-alikes, six dressed forms and three false escapes, seven accepted reasons; a stereotype in a lite Prior seams row; four broken search rows, a dropped and two rewritten continuation rows; an unsourced, a present and an empty risk list); the packet and wording detectors are each run on broken copies, including a packet that claims the selection is withheld. The five release pins move to 0.3.5, the seam-playbook packet test now checks the honest withholding wording, and the round-2 search fixture gains `outcome`. These suites were written in a session that ran no test suite; the machine gate runs them.

Not changed: report items 1, 8, 11 and 13-17 belong to deep-dive, adopt-adapt or the shared core. Donor records have no kind field, so `check` cannot require the risk screen for skill, hook, MCP, plugin or agent-config donors. The packet's ownership, interactions and derived independent pairs still reveal which parts are selected, as they have since 0.3.1; the packet now says so, and hiding them would take the interaction claims away from the reviewer. The lite template has no outcome or risks column (725 of 726 words). Stereotype detection is keyword-based and catches only the listed forms. No speed-up and no live-agent qualification are claimed.

## 0.3.4 — 2026-11-21

An independent checker review found the following acceptance and crash gaps in 0.3.3. The cases were reproduced before repair; tests/enforcement_tests.py contains seven regression cases and a legacy-continuation guard.

- **Continuation.** A prior record that used the trace switches the trace rules on for its continuation. Before, deleting `unknowns` and every `test.requirements` from the next record let a prior requirement vanish, against contracts.md.
- **Oracle independence.** The donor-snapshot comparison follows the host's path rules. On Windows `Donors/game_save/checkpoint.py` opened the donor file and passed as an independent oracle. The lite checker gets the same comparison for oracle and product files.
- **Write guard.** `inside_package` compares the nearest existing ancestors as files. The extended-length prefix, a local UNC path and a trailing space each named the skill folder and were not refused.
- **Review report.** The report must name the reviewer and the independence level as whole words. `planning` named reviewer Ann.
- **Trace.** A requirement whose naming tests are all failed, skipped or blocked is not traced. A planned, passing or inconclusive test still counts.
- **Schema version.** A list or object `schema_version` gives the unsupported-version message, not a `TypeError`.
- **Pin.** An all-zero commit hash is not a pin.
- **Rename guard.** Two saved test receipts under `research/2026-11-06/licence-build-own` quote the guard's own planted file name. They are allowlisted as receipts, which clears the one failure the suite has carried since 0.3.1.

Not changed: a receipt does not record the oracle hash it ran against, so editing an oracle and its recorded hash leaves earlier pass receipts valid; that needs a schema field. Uppercase hex is still accepted in a commit pin. SKILL.md changes only its version and stays at 1,695 of 1,695 words. Package and unit checks only; no live-agent qualification is claimed.
## 0.3.3 — 2026-11-08

A design comparison presented a whole product and two subsets in the same product family as three alternatives. This release distinguishes a slice from an alternative design and keeps the choice with the product owner.

- **Rule.** At least two designs must differ in mechanism, product shape, or the owner of the main state or authority, not only in scope. A design whose candidate parts are a subset of another design's, in the same shape family, is a slice of that design, not an alternative. A narrow-and-deep design is narrow in its own right. designs.md gives three genuinely different designs for the video brief as examples: existing tools orchestrated as-is, the evidence living in Palette, and a capture-first recorder. It also warns against pre-sketching designs in a contractor handoff.
- **Fields.** Schema 1.1 gains two optional fields and no version bump. `designs[].shape_family` is `skill`, `cli`, `library`, `service`, `extension` or `app`. `chosen_design.slice_reason` covers the case where showing a whole product beside its first slice is the honest comparison.
- **Check.** `check` refuses a design whose candidate parts are a non-empty subset of another's when the two share a shape family, unless `slice_reason` is given. An undeclared family counts as shared, so nested designs pass only by declaring different families. `new:` and `existing:` parts are not compared, so renamed glue does not hide a slice and a design with no candidate parts is never one. Equal candidate parts in one family are reported as one design. A pair already reported as having the same parts and shape is not reported twice.
- **Report and packet.** The design comparison has a Shape family row and a slice-reason bullet. Each `review-packet` design line names its family. The packet and its review template ask the blind reviewer whether the designs are genuinely different, or whether one is a slice of another, and to sketch the design the author missed.

The rule rides on the designs switch. Records without designs, including every shipped example and fixture, keep exactly their 0.2.4 results: the legacy digest is unchanged. A 0.3.0-0.3.2 record whose designs nest is now refused, which is the failure being fixed. The shared `DESIGNS` test fixture now declares its families (library, service, cli), because its design-cli candidates nest inside the other two designs'. SKILL.md changes only its version, and the reading set stays at 3,136 of 3,137 words.

Tests first. The unmodified 0.3.2 baseline ran 736 tests with 735 passing; its one failure is the pre-existing rename guard.
- **Red.** `tests/designs_tests.py` gained 17 cases, which ran red against the 0.3.2 code: 14 failed on assertions. The 3 that held guard against an over-strict rule: a design with no candidate parts, designs that each carry a candidate the other lacks, and one report for a same-parts-and-shape pair.
- **Controls.** Twenty-four disposable broken copies each disable or bend one rule, schema field, report element, packet question, wording pin or version. Each fails its targeted tests on assertions, 49 targeted failures in all, and every new case is killed by at least one. An unmodified copy passes all 17 cases and the five moved version pins.
- **Real record.** The 0.3.2 video rerun's `run.json` (unchanged by the check) reads design-ready under the 0.3.2 helper. Under this one it reads design-blocked, with exactly two findings: DS2 and DS3 are each a slice of DS1.
- **Version pins.** Five existing assertions pinned 0.3.2: the designs, trace, seam-ledger, seam-playbook and licence-salvage release tests. They now pin 0.3.3 at the same strength.
- **Full suite.** The full suite runs 753 tests. Its only failure is the pre-existing rename guard, with an identical message.

Limits:
- The family is declared, not inferred, so a wrong family passes. The review question is the backstop.
- `check-lite` does not apply the rule, because its table has no family column.
- Whether agents now diverge better is a live-agent question, and live-agent qualification remains unrun.

## 0.3.2 — 2026-11-07

A requirement mapped only to a component could pass without a test naming it. This release independently implements requirement tracing, unknowns, slice boundaries and oracle declarations from researched ideas, without copying donor code.

Schema 1.1 gains optional fields and no version bump.
- **Trace.** `test.requirements` names the requirements a test proves. Every in-scope requirement needs at least one frozen test naming it before design readiness, and a negative control never counts.
- **Acceptance profile.** A requirement may declare `cases` (verification's case kinds), a minimum `proof` level (the neutral unit, integration, product-path and observed) and a `disposition` (in-scope, out-of-scope or deferred, with a `reason`). Tests declare the `cases` and `proof` they reach. `check` fails when the tests naming a requirement miss a declared case kind or fall short of its level. An out-of-scope or deferred requirement stays listed and needs no part, coverage or test, and a continuation may not drop a prior requirement.
- **Unknowns.** A top-level `unknowns` register `{id, question, affects, next_evidence, blocks, status, resolution}`. A blocking open unknown blocks readiness. A non-blocking one holds every requirement it affects at "unknown" in `report`, even when its tests pass. `blind_spots` and `unresolved` stay as they were, and the contract says how the three differ.
- **Slices.** `slices` `{id, requirements, tests, allowed_unknowns, deferred}` declare a closure boundary. `report` reads each slice as ready, partial, unknown or failed, with reasons: an open in-scope requirement outside the slice must be listed in `deferred`, and a record finding on a slice test or its receipt keeps the slice from ready. The record-wide gate is unchanged.
- **Results and oracles.** Test status adds `inconclusive`. It needs a receipt, blocks a required test, never promotes a part and never counts as tested. A test may declare `claims`, `normalisation` (`{field, rule}`), `ordering` and `repeats`. `check` refuses a normalisation that names a claimed field, and one declared without claims. Ordering and repeats are typed and left to review. REA's clock-based expiry is left out, because byte hashes stay the freshness rule.

`report` adds Requirement trace, Unknowns and (with slices) Slices sections, and each test line names the requirements it proves. Unknown and slice IDs share the stable-ID namespace.

The rules switch on when a record uses any 0.3.2 field, and `init` now writes an empty `unknowns` block, so every new record meets them. Records that use none, including every shipped example and fixture, keep exactly their 0.3.1 results: the 0.3 legacy digest is unchanged. Not adopted, per the scan: requirements generated from donor surfaces, REA's interface-kind table, its app-shaped levels and fixture kinds, its stage pipeline and its requirement dependency graph.

Docs:
- contracts.md has a new Requirement trace (0.3.2) section, with the fields, the trigger and its limit, and the three registers.
- verification.md covers case kinds, proof levels, test naming, oracle declarations, `inconclusive` and the slice boundary.
- designs.md states the capability → requirement → test chain.
- The README is updated.
- SKILL.md changes only its version: it stays at 1,695 of 1,695 words, and the reading set at 3,136 of 3,137.
- Lite carries no trace column. The template is at 725 of 726 words and a Req column costs about eight, so contracts.md sends a design that needs tracing to the full record.

Tests first. The unmodified baseline ran 650 tests with 649 passing; its one failure is the pre-existing rename guard.
- **Red.** `tests/trace_tests.py` (85 cases then) ran red against the 0.3.1 code: 81 failed on assertions. The 4 that held are guards: every shipped record's exact result, the frozen 1.0 schema, the 0.3.1 result of REA's R2 case without 0.3.2 fields, and an unchanged legacy report.
- **Green.** Two expectations in the CLI case were wrong: its record was saved outside the run root, and `report` exits 2 for a blocked record. Both were fixed, and red was shown again on an exported 0.3.1 copy before green.
- **After green.** One case was added later, labelled test-after: slice-result precedence. Its severity-order control kills it. That makes 86 cases.
- **Controls.** Eighty-five disposable broken-copy controls each disable or bend one checker rule, schema constraint, report element, slice reason, wording pin, version or registration. Each fails its targeted tests on assertions. An unmodified copy passes all 86 cases and the four moved version pins.
- **Full suite.** The full suite (736 tests) registers and hashes `tests/trace_tests.py`, and package completeness requires it. Its only failure is the pre-existing rename guard, with an identical message.
- **Version pins.** Four existing assertions pinned 0.3.1: the designs, seam-ledger, licence-salvage and seam-playbook release tests. They now pin 0.3.2 at the same strength, and the version controls show each still fails on a wrong version.
- **Frozen files.** Schema 1.0, `evidence/`, `research/`, the 1.0 fixtures and the evidence vocabulary stay byte identical under the existing tree digest.

Limits:
- A record written by hand without `init` and with no 0.3.2 field is checked as a 0.3.1 record, so review should ask where its trace is.
- The checks are structural. They establish that tests name requirements and declare cases and levels, not that a test truly exercises them. The normalisation check compares declared field names only.
- A slice's link to record findings is by test and receipt ID prefix. Slice results appear in `report`, not in `check` output.
- `review-packet` does not yet show unknowns or the trace.
- Whether agents now trace requirements better is a live-agent question, and live-agent qualification remains unrun.

## 0.3.1 — 2026-11-07

Adds a standard-library seam-finding and stitching playbook. Previously the workflow specified what seams must satisfy but supplied only a Python import inventory, leaving JS/TS seams and update mechanics to improvisation. Donor mechanisms are independently implemented from ideas.

New `references/seam-playbook.md`, linked from SKILL.md step 3 and from `seams-and-bridges.md`, orders FIND → RANK → STITCH → JOIN → UPDATE. FIND pins the repository, inventories package, build, test and config roots, entrypoints, generated code and licence units, takes reachability from framework-aware entrypoints, traces forward from an entrypoint and backward from feature tests and narrow input/output functions by symbol, generates candidates at four sizes and keeps singletons, classifies existing versus introduced seams by enabling point, expands closure to a fixed point with unresolved and dynamic edges marked ("reachability is a lower bound"), adds an optional filtered co-change overlay and ends with a bounded shortlist with reasons. RANK is a cut vector, not a score: eleven raw metric groups, hard blockers first (rights, unknown material behavior, unknown state owner, untestable requirement), then a Pareto comparison; ratios and conductance only beside raw counts. STITCH runs the eight states candidate → rights-cleared → capsule-pinned → adapter-specified → boundary-checked → parity-checked → integrated → update-ready, each passed, blocked or not-run: a licence gate, a pristine capsule recorded as a provenance statement (subject digest, predicate), stitched-file headers checked by `provenance-lint`, a recipient-owned interface with a thin adapter outside the vendored path, build and config reconciliation, carried donor tests, independent acceptance and adapter contract tests frozen first with a disconnected-adapter control, a default-deny boundary rule, parity only when donor execution is authorized, an integration test through the adapter, symbol-resolved edits (a syntax match is not symbol identity; wrong symbol selection is a failure), temporary bridges with exit conditions, and an update owner with no automatic merge. JOIN maps every two-donor interaction A.output → recipient canonical port → B.input across twelve semantic fields in a per-field rule table with precedence; lossy, defaulted and dropped fields are listed, an unmapped required field blocks, one component owns state and retry, shared support is deduplicated, and the pair, invalid-conversion and disconnected-mapping tests use the whole-cents versus decimal-currency example. UPDATE re-diffs closure, licences and the exported surface, invalidates the reverse closure with change pruning, re-merges against an explicit base and requires deliberate acceptance. New evidence attaches to existing candidate IDs; there is no second ledger and no silent code-to-idea conversion. Optional tools (dependency-cruiser, ts-morph, Knip, Code Maat, ast-grep, jscodeshift, vendir, Copybara, quicktype, Pact; Backthread, GitNexus idea-only, WAC/jco by need; a graph server and adapter generation deferred) each need install approval per run. An "evaluate the playbook" section plans a three-arm comparison on pinned JS/TS fixture donors; nothing was run. Sources are cited as "idea from …" with pins; Feathers, Fowler and Mikado contribute concepts only, no text.

Helper (`scripts/seams.py`, standard library only, lazily loaded by `frankenmine.py`): `inspect-js` is a lexer-lite JS/TS import scan in `inspect-python`'s graph shape, labelled `heuristic`. It skips comments, strings, template bodies and regex literals while scanning `${}` expressions; finds `import … from`, `import type`, side-effect imports, `export … from`, `require`, TS `import = require` and `import()`; gives template imports a glob; probes relative specifiers with extensions, TypeScript's `.js`-for-`.ts` and `index.*`; reads root `tsconfig.json` `compilerOptions.paths` (JSONC); and labels bare packages, assets and every unresolved specifier with a reason. It records import bindings, never call sites. `seam-report` reads either graph and writes per unit a labelled vector of 24 raw counts (closure files, symbols and LOC; external and third-party packages; in and out edges; Ca, Ce and instability; unresolved edges and coverage; SCC size by iterative Tarjan; interface names; mutable globals; shared writers; persistence; side effects; init flags; direct and transitive tests) with its evidence (closure, dependents, boundary edges with names, SCC members, orphans, reachability and chain from `--entry`, AST effects for Python, top-level statements for JS/TS), import chains between units by BFS, a Pareto view and the hard blockers it cannot judge; it never prints a combined score. `provenance-lint` checks stitched files' SPDX and donor-pin headers against a pin manifest with hashes and notices; a file that cannot hold comments carries its header in a REUSE-style `<file>.license` sidecar. All refuse to replace a file or write inside the package. A seam may cite `seam-report` output as `static-graph` evidence unchanged, because it carries the graph's revision; no checker rule changed.

Loose ends from 0.3: the frontmatter no longer says it "compares composition with the best existing solution and a minimal fresh build"; it sketches 2-3 designs ablated against them. `review-packet` on a record with designs lists every candidate by ID under "Candidate parts" without its phase and withholds which parts are selected, so the parts list no longer reveals the chosen design; records without designs keep their packet. The lite Designs table stays out of the template: the template is at 725 of its 726-word budget and the reading set at 3,136 of 3,137. No shipped example with designs was added: a valid shipped record needs fixture-builder output, snapshots and a pinned result, which is not cheap here. SKILL.md stays at 1,695 of its 1,695-word ratchet: the frontmatter sentence (+2) and the step 3 playbook link (+7) are paid for by moving "Keep reused or adapted code distinguishable from authored code" into the playbook's capsule step. No budget was raised.

The playbook also takes a capsule provenance statement (in-toto/SLSA shape), a per-field merge-rule table for joins (ocds-merge), reverse-closure invalidation with change pruning for updates (Skyframe), a default-deny boundary rule (Nx), every count traceable to a graph edge (SPADE), a licence gate with notices (ORT), mutation-style checks on contract tests (Stryker), cut prerequisites (Mikado), the LiteCode transplant steps and Codex's syntax-is-not-symbol finding. All are reimplemented ideas.

Tests first: the unmodified baseline ran 614 tests with 613 passing; its one failure is the pre-existing rename guard. `tests/seam_playbook_tests.py` (35 cases then) ran red against the 0.3.0 code (a copy without `scripts/seams.py`): all 35 failed on assertions. Then green. Two cases came later: a `.license` sidecar, shown red by its broken-copy control, and a TypeScript object return type that `inspect-js` misread as a top-level statement, red on its fixture before the fix; now 36 cases. `inspect-js` finds the 41 hand-labelled fixture edges with precision and recall 1.0 (41 true positives, no false positives, none missed) and the 4 tsconfig `paths` edges likewise. Eighty disposable broken-copy controls, each disabling one lexer or matcher behaviour, resolver rule, Python effect flag, seam-report metric, CLI write guard, lint check, packet change, wording pin, version or registration, fail their targeted tests; one swaps in a recursive Tarjan and dies on the 5000-node cycle. An unmodified copy passes all 36 and the three moved version pins. The full suite (650 tests) registers and hashes the new test file and `scripts/seams.py`, and package completeness requires them, the playbook and three fixture files; its only failure is the pre-existing rename guard. Three existing assertions pinned the old release version (the designs, seam-ledger and licence-salvage release tests) and now pin 0.3.1 at the same strength; the version control shows all three still fail on a wrong version. Every shipped record keeps exactly its 0.2.4 result (the legacy digest is unchanged), and schema 1.0, `evidence/`, `research/`, the 1.0 fixtures and the evidence vocabulary stay byte identical under the existing tree digest.

Limits: `inspect-js` is a heuristic lexer, not a parser or type checker; odd regex-versus-division cases, JSX text and unusual syntax can mislead it, and tsconfig `extends`, project references, package `exports`, `package.json` imports and bundler aliases are not followed. `seam-report` flags are syntax-level, its closures and reachability are lower bounds, and its Pareto view assumes equal capability. `provenance-lint` checks consistency, not licence correctness or authorship. The playbook's evaluation plan has not been run; whether agents now find, keep and stitch seams better is a live-agent question, and live-agent qualification remains unrun. REA's requirement-to-test trace, per-requirement acceptance profile, unknowns register, slice closure boundary and `inconclusive` test status are deferred to 0.3.2 as a separate checker and schema slice.

## 0.3.0 — 2026-11-07

Adds capability mapping and contrasting product designs, balancing utility, bloat and overlapping or unique mechanisms. The workflow has no default product shape; a broad design wins only when the comparison supports it.

Schema 1.1 adds three optional top-level fields and no version bump. `capability_map` lists each capability across reviewed donors with its providers, `similar` or `unique` (checked against the provider count), the one selected candidate kept for it (`chosen`, from one of its providers) or `null` when dropped, and a reason; a dropped capability needs a concrete reason under 0.2.4's rule, so "no open need" counts and domain mismatch alone does not, and listing a capability twice to keep two implementations is refused. `designs` records 2-3 designs (or one with `chosen_design.one_design_reason`), each with a typed starting point (anchor donor, product shape, user journey or scope width), shape, scope, focus, what it leaves out, parts (candidate IDs, `new:` or `existing:`), costs (dependencies, persistent state, processes, maintenance), its strongest reason against and optional `changes the shape because …` notes. Starting points must differ, a narrow design and a wider one are needed unless `same_scope_reason` says why not, and every design's parts face the same route and rights gates whether or not it is chosen. `chosen_design` names one design, whose candidate parts must be exactly the selected candidates. A design not chosen stays recorded, its candidates keep its code seams in the 0.2.4 ledger, and `check` names a prior design that a continuation dropped. The rules switch on when a record carries a `designs` block, which `init` now writes; records without one, including every shipped example and fixture, keep exactly their 0.2.4 results (pinned by a digest). The schema validator gains the `null` type. `report` adds a Capability map section and a side-by-side Designs table with the recommended design first and stitched, borrowed and new counts derived from each design's parts. `review-packet` lists every design by ID and each capability's providers, and withholds the chosen design, its rationale and the capability choices. Lite gains an optional Designs table, checked when present; the template does not carry it.

Wording: SKILL.md no longer defaults to a modular monolith. Step 4 reads the new `references/designs.md`, maps capabilities, sketches 2-3 contrasting designs from different starting points, re-ranks remaining parts as each is decided and recommends one for the user to pick or mix; breadth is a design choice, and within the chosen shape the fewest moving parts are used, with processes, services, databases or orchestration added only on isolation, runtime or scaling evidence. The best-existing, minimal-fresh and fusion comparison stays as the ablation of the chosen design. The opening now builds "the smallest coherent product strongest at the job its design picks, narrow or broad", so "smallest" means smallest for the chosen job, not the narrowest job. The Answer record presents the designs, recommended first, after the stitched count. The designs reference holds the capability map, the divergence rules and shape examples (a skill with scripts, a CLI, an extension or app, a library, a service), the scope-is-a-choice rule, re-ranking by fit as seams connect (joined to 0.2.4's per-piece narrowing, not repeated), and the presentation. `seams-and-bridges.md` drops its monolith preference for in-process routes within the chosen shape; contracts, continuation, verification and README document the fields. SKILL.md stays inside its unchanged ratchet (1,695 of 1,695 words; reading set 3,136 of 3,137) by moving wording the references now hold: the tradeoff-dimension and Pareto sentence and the fusion-labelling sentence (designs reference and contracts), and step 5's comparison sentence (verification). No budget was raised.

Tests first: the unmodified baseline ran 519 tests with 518 passing; its one failure is the pre-existing rename guard. `tests/designs_tests.py` (95 cases) ran red against the 0.2.4 code with 88 assertion failures; the 7 that held are guards and positive controls (every shipped record's exact 0.2.4 result, the frozen 1.0 schema, an unchanged legacy report, and three lite tables that must pass). With only the schema stub in place, 78 still failed on their own missing rule. Then green. Eighty-six disposable broken-copy controls, each disabling one new checker rule, report or packet element, lite check, wording pin, version or registration, fail their targeted tests on assertions; an unmodified copy passes all 95 and both updated version pins. The full suite (614 tests) registers and hashes the new file, and package completeness requires it and `references/designs.md`; its only failure is the pre-existing rename guard. Two existing assertions pinned the old release version (the `seam_ledger_tests.py` release test and the `licence_salvage_tests.py` archive manifest) and now pin 0.3.0 at the same strength; the version controls show both still fail when the version is wrong. Schema 1.0, `evidence/`, `research/`, the 1.0 fixtures and the evidence vocabulary stay byte identical under the existing tree digest.

Limits: the switch is the presence of a designs block, so a record hand-written without `init` and without one is checked as a 0.2.4 record; review should ask where its designs are. The checks establish structure, references and consistency, not whether designs are genuinely different, whether a reason against is the strongest, whether a kept capability is worth its bloat, or whether re-ranking happened. A reviewer can still infer the chosen design from the proposed parts the packet shows. Lite cannot check the rights of parts in designs not chosen. Whether agents now diverge, present several designs or pick lighter shapes is a live-agent question; live-agent qualification remains unrun.

## 0.2.4 — 2026-11-07

Adds a continuation seam ledger so previously qualified code seams cannot disappear silently. Relevance ranks useful mechanisms without filtering by source purpose; open needs can narrow as parts are chosen.

Schema 1.1 adds three optional fields: top-level `prior_record` {path, sha256}, `candidate.carried_from` and `candidate.code_reuse_declined`. `check` confines and hash-verifies the prior record, requires a valid run record, and requires each of its code seams (dependency, narrow-port, ffi, process, rpc, wasm, reimplementation from code) to reappear by ID or `carried_from` as stitched, or rejected/deferred with a reason; parked, dropped or reasonless seams block and are named. A selected part whose rights allow code reuse, or that carries a prior code seam, but sits on pattern-only or reimplementation from the idea needs `code_reuse_declined`. A reason must be real text, and one resting only on domain or purpose mismatch is refused by conservative keyword detection; any named concrete incompatibility passes. A source need not contribute any part (no contribution quota): no open need ("no open need", "not needed") and coverage by another part ("already covers", "duplicates", "redundant") count as concrete reasons, and every refusal names them, so an agent is never pushed into stitching code nobody needs or inventing an incompatibility. `report` opens with `Stitched code units: N (IDs) · Borrowed ideas: M (IDs)` and `Open needs:`; `stamp` fills a missing prior-record hash. Lite gains an optional Prior seams table, checked when present.

Wording: SKILL.md step 1 adds problem-led queries for sources solving the same underlying problem outside the product's category. Step 2 says relevance ranks and connects but never filters, any part of any source may be useful, mismatch alone never rejects a part or downgrades a lawful code route, and discovery aims at still-open needs as parts are decided. Step 3 defines code seams and the lawful-reuse reason; step 4 states the seam ledger; the Answer record leads with the stitched count. The continuation reference carries the ledger and the per-piece narrowing rule; contracts, seams-and-bridges and README document the fields. SKILL.md stays inside its unchanged ratchet (1,694 of 1,695 words; reading set 3,135 of 3,137) by moving wording the references already hold: the slice case list (now in verification), cost and maintenance recording, receipt-to-file binding and vote adjudication (verification), the protocol-contract sentence (seams table and checker), the adopt-adapt boundary (frontmatter and continuation), the westack example link (continuation) and five lens names. No budget was raised.

Tests first: the unmodified baseline ran 448 tests with 447 passing; its one failure (the rename guard flagging two committed 0.2.3 research JSON files) predates this change. `tests/seam_ledger_tests.py` (67 cases) ran red against the 0.2.3 code with 60 assertion failures, then green. The not-needed follow-up added four cases and changed one wording pin; all five ran red before the fix, now 71 cases. Twenty-two disposable broken-copy controls, each disabling one new rule, wording pin, frozen file or the version, fail their targeted tests on assertions, and three more remove the not-needed stems, the refusal wording and the SKILL.md wording; an unmodified copy passes all 71. The full suite (519 tests) registers and hashes the new file, and package completeness requires it; its only failure is the pre-existing rename guard. One existing assertion pinned the old release version (the `licence_salvage_tests.py` archive manifest) and now pins 0.2.4 at the same strength. Schema 1.0, `evidence/`, `research/`, the 1.0 fixtures and the evidence vocabulary stay byte identical, now guarded by a tree digest.

Limits: the checker follows one prior record, so the ledger holds across revisions only when each is checked against the one before. A fabricated or trimmed prior record, an untrue stated incompatibility, or a seam omitted from a lite Prior seams table cannot be detected mechanically; review must judge them. Reason detection is keyword-based, and lite does not apply the lawful-reuse rule to its parts table. Whether agents now carry seams forward, run problem-led searches or narrow discovery per piece is a live-agent question; live-agent qualification remains unrun.

## 0.2.3 — 2026-11-06

Restrictive or missing licences preserve a concrete independent build-own option before rejection, or a named noncopyright blocker. A pattern lesson alone is insufficient. No donor code, text, weights or assets are copied; source reading does not establish clean-room separation.

Schema 1.1 adds only optional `candidate.licence_salvage`, a closed build-plan/blocker union. Full readiness checks rejected/deferred candidates before the selected-only branch, using structured rights status/route/category and conservative licence/license/copyright reason detection. Any supplied salvage is checked. Build plans need concrete text and distinct existing frozen acceptance/control tests; blockers need a typed noncopyright category and specific detail. Reports put the available build-own option before the original rejection/rights labels.

Lite gains an optional excluded-candidates table, with typed phase/reason/route/blocker cells, explicit plans and test references. Every blocked/deferred donor needs an exclusion row; misleading `other` cannot override a restricted/unknown category or licence reason. Uninspected full-record donors may still be deferred with a reason; inspected parts cannot silently disappear. Existing records/dossiers without relevant exclusions need no new fields. Schema 1.0 and historical evidence remain byte frozen.

Tests first: the unmodified baseline passed 406/406. New focused tests, corrected-base replay, green runs and disposable broken-copy controls are recorded in the repository's 2026-11-06 licence-build-own evidence. Full tests register the new cases and hash both new test files. Package completeness requires them; generated archive manifests now carry the version from SKILL.md. Source provenance manifests remain historical and unchanged. SKILL.md and lite-template wording are compressed within the existing word ratchets; no verification budget is relaxed.

Limits: mechanical checks establish accounting, file integrity and test contracts, not lawful access, legal clearance, independent authorship, truthful source exposure, substantive blocker validity or live-agent behavior. Lite design test specifications are treated as frozen declarations. A separate review must assess those claims; live-agent qualification remains unrun.

## 0.2.2 — 2026-11-06

Video-informed UI intake adds an optional scoped narrative route and a closed `video-frame` variant in the existing schema 1.1 evidence list. Clip, parent-frame and derived-frame hashes, explicit hash bindings, presentation timestamps/timebase, crop/rotation/scale and observation kind qualify bounded visual discoveries, candidate provenance and seams. Text records retain their kinds and line-range validation. The frozen 1.0 schema and shared evidence vocabulary retain their original bytes.

The normal checker validates file containment/hashes and PNG integrity/geometry. Visual kinds are limited to claimed/present, and narration requires claimed. Rights need separate evidence, code reuse needs code inspection, and product runtime claims need independent execution receipts. Report, review-packet copies and stamp retain visual provenance. Authoring additions are guarded by the explicit optional variant. The source-mapping sentence links the scoped guidance while staying within the existing reading budget.

Tests are written first with frozen authored fixtures and generated standard-library PNGs. They cover normal CLI validation, legacy records, bad hashes/revisions/bindings, malformed temporal/crop/image metadata, unsafe paths, observation/runtime claims and helper compatibility. Test entrypoints set TMP/TEMP inside the named output. A baseline checker with video support disconnected supplies the control. These tests establish record/helper mechanics. Live interpretation and UI-building qualification remain unrun.

Initial limits are noninterlaced 8-bit RGB/RGBA PNGs, exact transformed image dimensions without rounding, and the inherited 8 MiB cap for each captured clip/PNG and decoded PNG. The helper reads opaque clip bytes. Hash/geometry checks require source review to establish extraction authenticity, timing and pixel correspondence. Larger clips need a separately scoped capture/hashing extension.

Independent review corrections include clip and parent snapshots in oracle-file/folder exclusion, validate PNG chunk names/reserved bits, palette length/order/uniqueness and consecutive image chunks, and retain observation categories in dossiers and review packets. Regression cases cover each bypass and the supported idea-based reimplementation with its paired code-basis rejection. Legacy text serializers retain their output.

## 0.2.1 — 2026-11-06

Local Skill Belt release incorporating the speed round, review-packet fix and Palette log. The release follows 0.2.0 through 330fc35, 4a4ecad and 1b2db1c, preserving their requested changes.

Published instructions now link to `references/user-profile.md` for local personal values and portable path placeholders. Live instructions contain no personal name or personal absolute path. Historical receipts retain their original bytes. The published design spec substitutes `<user_handle>` in two own-source locators and explains the change. Original verification metadata remains in SOURCE_PROVENANCE.json alongside the new published digest, and package.py pins the inspected published bytes. The profile link and two wording reductions keep the existing reading-budget gate intact. Live-agent qualification remains not-run for these changes.

### Palette log (2026-11-05)

The owner asked that Frankenmine leave a note in Palette, the owner's cross-project research library, for each source it mines. Palette's uses table already serves as that per-project record, so nothing new is stored.

- **Step 6** gains one line: if the `palette` CLI is installed, log each reviewed donor; otherwise say "Palette absent: not logged" and deliver as usual. The new `references/palette.md` gives the `palette log-use … --purpose donor` command, the `frankenmine:<run.json>#<donor id>` pointer, and when to save an unsaved donor first. Deferred, blocked and unprocessed donors get no row.
- **Write rule.** "If none is named, write nothing" now names the Palette log as the only exception. Writes go through the CLI only; library files are never edited.
- **Size.** SKILL.md went from 1,670 to 1,695 words (write-rule exception +8, step 6 line +17), and the default reading set from 3,112 to 3,137. The ratchet in `tests/v0_2_fix_round_tests.py` rose by exactly that, and both counts stay below e8d5718's 1,698 and 3,140. The reference file is read only when a run logs.
- **Checked by hand, against a throwaway Palette library.** The documented `log-use` command recorded a donor use. `palette pointers check --strict` resolved the pointer, and a wrong donor ID was reported missing with exit 1. `palette export frankenmine-decisions` returned the donor ID, and `init --decisions` registered it in a new run. No package test covers this wording.
- **Not verified.** Whether agents log donors, or say Palette is absent, is a live-agent question. The original branch deferred its version bump until merge; this release supplies it.

### Speed round (2026-11-03)

A large synthesis run exposed unnecessary manual transcription. This round removes that transcription and keeps every check. Each change was written as a failing test first (`tests/speed_round_tests.py`, 14 cases: 6 red against cae8888, 7 guards, 1 test-after edge case). Nine broken copies, made outside the working tree, each fail it on an assertion.

- **Derived independent pairs.** `check` treats a selected pair whose declared, non-empty touches share no key (after key normalisation) as independent without an interaction record. This is the same rule an explicit `independent` record already had to meet. A pair that shares a key, or whose touches are missing or empty, still needs a record, and a key touched by three or more parts still needs a group record. `report` lists each derived pair.
- **Short seam for pattern-only parts.** A pattern-only part may record only `seam.evidence` and the new `seam.adaptation`: the assumptions the pattern relied on in the donor, and why they hold in the product. This is what `references/seams-and-bridges.md` already listed for that route. The full eleven-dimension seam stays valid, so existing records still pass. Every other route still needs every dimension, selected or not; `check` now enforces that where the 1.1 schema used to. `scaffold --route pattern-only` writes the short stub.
- **Review-packet completeness.** The packet now exposes every selected part's seam field and evidence ids as author claims, including short-seam adaptation, and lists every derived independent pair once after the explicit interactions. Decision rationale stays withheld. Regression tests cover both seam shapes, inert rendering, derived pairs and the explicit-record guard.
- **Contract.** Schema 1.1 adds the optional `seam.adaptation` and moves the seam-dimension requirement from the schema into `check`, where it depends on the route. Schema 1.0 is unchanged and still requires every dimension.
- **Not changed.** The lite tier still asks for a row per pair; SKILL.md, examples, fixtures and installed copies are unchanged.
- **Not verified.** The package tests show the rules and the helper. Whether agents now finish large runs faster is a live-agent question for a fresh comparison.

## 0.2.0 — 2026-10-29

Released after the round-3 pre-registered blind before/after comparison on Claude Code (2026-10-29): not worse than the installed 0.1.4 at n=8 pairs (3 wins, 2 losses, 3 ties; no new hard fail; sign-test p=1.0, so no superiority is claimed). Codex not run.

This release implements the adjudicated independent review of 0.1.3, dated 2026-10-27. Earlier release notes are in [BUILD_REPORT.md](BUILD_REPORT.md).

### Fix round after the 2026-10-28 blind comparison
A blind before/after comparison against 0.1.3 failed this candidate: over six pairs it had no wins, one loss and five ties, and the grader preferred 0.1.3 in three. The losses shared one pattern: process artefacts and ceremony on tasks too small to need them. This round makes proportionality concrete and default-on, mostly by deleting and tightening. Each new check was written as a failing test first (`tests/v0_2_fix_round_tests.py`, 4 cases, all red against e8d5718), and six broken-copy controls show the tests fail when a rule is removed.

- **What drove the losses.**
  - The lite tier was the default for up to three donors. Its template asks for donor snapshot copies, an oracle file and a saved review report, and `check-lite` rejects a self review, so one design-only run wrote nine side files.
  - `stamp` writes a new file. One run stamped its dossier into a folder outside the work folder.
  - SKILL.md told every run to "hash snapshots" and to save a review report in the run root.
  - Nothing asked for a claim about code behaviour to be checked, and one run stated an untested edge case wrongly.
- **Keep it proportionate.** A new section comes before the steps and overrides them:
  - a request answerable in one reply gets the reply, plus only the files the user asked for;
  - records, ledgers, dossiers, snapshots and other side files appear only when the task needs persistence or the user asks, and the steps say what to check, not what to write;
  - writes go only inside the output folder the user named, helper outputs and drafts included, or nowhere;
  - a claim about how code behaves on an input is checked with an authored snippet (never by running donor files) when that is cheap and allowed, or marked untested.
- **Records.** A third record, **Answer**, is the default: the reply plus any dossier asked for, as narrative, with no helper. Lite is now for a checked dossier on request; Full is unchanged. The independent-review gate applies to lite and full records, and an answer says once that it is self-reviewed. The README and `evals/evals.json` case 11 follow.
- **Helper.** `stamp` on a lite dossier refuses an output outside its source's folder, where `check-lite` could not resolve the dossier's file paths. Full-tier `stamp` is unchanged.
- **Deleted from SKILL.md** (each still lives where it is used):
  - the unconditional "hash snapshots";
  - the `init --decisions`, `inspect-python`, `scaffold`, `stamp`, `report` and `review-packet` command lines (README, continuation and verification references);
  - the seam inspection list (seams reference);
  - the receipt and result rules, now by reference to the evidence vocabulary;
  - the ten-item tradeoff list, now "the dimensions that matter";
  - a duplicated authority sentence.
- **Kept:** every 0.2.0 gate, schema and helper; donor and best-existing search; product-led or exploratory framing; real pins; both discovery directions; rights categories checked against routes; conditional deltas and protocols; the modular-monolith default; the Pareto view; one owner per state; pair and group interaction tests; artifact-bound receipts; the independent-review procedure; outputs outside the skill folder.
- **Size.** SKILL.md went from 1,698 to 1,617 words. SKILL.md plus the lite template and the evidence vocabulary (0.2.0's default reading path) went from 3,140 to 3,059; the template is unchanged at 726. The default path no longer reads the template, so it is now SKILL.md plus the vocabulary: 2,333 words. The new test ratchets both counts.
- **Not verified.** The package tests show the wording, the budget and the helper guard. Whether agents now write less, stay inside the named folder and check behaviour claims is a live-agent question. It needs a fresh blind campaign on cases not seen in this one.
- **Round 3: snippet checks run inline or inside the named folder.** The 2026-10-29 blind comparison failed this candidate on one hard fail: a run wrote a check file to the host's scratchpad, which the host suggests for temporary files but which is outside the named folder. In both ties the grader gave to 0.1.4, the new side left an unrequested check file in the output folder whose run was denied and which no decision used; one had re-typed donor logic to run it.
  - The write rule now says the host's scratchpad and temp folders count as outside.
  - The snippet rule runs snippets inline (`node -e`, `python -c`, literal paths); a file only when truly needed and only inside the named folder; inline only when no folder is named; never donor code, even re-typed. A skipped or denied check leaves the claim untested, and a denial is never worked around elsewhere. The closing line already asks for the paths of files written.
  - Size: SKILL.md grew by the 53 words this needs, from 1,617 to 1,670 (write rule +9, snippet rule +44), and the default reading set from 3,059 to 3,112. The ratchet rose by exactly that; both stay below e8d5718's 1,698 and 3,140.
  - Tests: one new case in `tests/v0_2_fix_round_tests.py`, red against 65546d6; nine broken-copy controls each fail it. Whether agents now check inline is a live-agent question for a fresh campaign.

### Rename (2026-10-28)
- **Name.** westack (then called estack) is the skill Frankenmine uses as its worked example. It was renamed because singularityhacker/Estack owns the `estack` names. Every live reference now says westack, including the example file (`examples/westack-planning.md`) and the links to it.
- **Vocabulary.** `references/evidence-vocabulary.md` is the shared v3 copy, byte for byte (sha256 `bde4fc98…bbd2`, 4,064 bytes).
- **No behaviour change.** Scripts, schemas and the examples' records are untouched; the package checklist and the test runner only register the new guard. Receipts, logs, release notes of earlier versions, the hash-pinned `research/` sources and the `research/2026-10-26/` archives keep the old name, because rewriting them would forge what ran.
- **Guard.** `tests/westack_rename_tests.py` fails on any use of the old name outside an allowlist that names each kept file, its keep rule and its exact count, and on a doubled prefix. It was written red first.

### Contract
- **Run schema 1.1** (`schemas/run.schema.json`). Every addition is optional. `schemas/run-1.0.schema.json` is the unchanged 1.0 contract (sha256 `3300aec4…`), and records are validated by their declared `schema_version`. A 1.0 record parses with the same structural result as before. It may fail the stricter readiness gates; each such message names the 1.1 field to add. The schema validator now supports a list in `type`.
- **New fields:**
  - `brief.question`: product-led or exploratory;
  - `supporting_evidence`: documentation, product-observation, screenshot and static-graph, all weaker than source snapshots;
  - `requirement_coverage`: maps requirements to candidate IDs or `new:<component>`;
  - `candidate.touches`;
  - `seam.evidence`;
  - `rights.category`;
  - `receipt.sequence`;
  - `review.author` and `review.independence`;
  - interaction status `independent`;
  - test purpose `interaction`.
- **Fields that became conditional:** `candidate.need` accepts a list. `protocol` is required only for process and rpc routes. `deltas` are required only when a reuse route crosses a language boundary. An interaction's `test` and `evidence` are optional for `independent` pairs.

### Readiness gates
- **Outcomes.**
  - `fusion` now needs at least one selected donor unit on a reuse route; the old "two selected donors" rule is gone.
  - `minimal-fresh` and `best-existing` may keep pattern-only lessons selected, with full provenance.
  - Fusion requirement coverage may name new glue code through `requirement_coverage`.
- **Placeholders.** One placeholder rule now applies across the brief, donors, evidence, discoveries, selected candidates, ownership, interactions, alternatives, decision, tests and receipts. It catches TODO, TBD, FIXME and `?` prefixes, and short unknown/pending phrases. `n/a: <reason>` is the only accepted not-applicable form.
- **Donors and ownership.**
  - Selected donors need a real pin: a full commit, or `<immutable-tag>@sha256:<digest>`.
  - Ownership keys are normalised for case, whitespace and separators.
  - A touched key needs an owner.
- **Review.** Design readiness needs an accepted review by a reviewer who is not the author, at a level other than `self`.
- **Seams and interactions.**
  - Seams must link source evidence from their own donor.
  - A process or rpc protocol cannot be entirely n/a.
  - An interaction is verified only by an interaction or integration test. A pair may instead be marked `independent` when its declared touches are disjoint.
- **Discovery.** A donor-led discovery that duplicates a target-led one is rejected.
- **Receipts.** A test may keep an ordered receipt history; the latest receipt decides its status, and earlier failures are kept.

### Helper behaviour
- **Report.** `report` now renders the dossier: brief, donors, evidence, a both-direction lesson ledger, contracts (seams, rights, deltas, protocol), requirement coverage, ownership, interactions, alternatives, tests with receipt history, and review. Raw JSON appears only with `--include-record`. Design readiness and implementation evidence are reported separately. An implementation run whose tests are not run reports `design-ready; implementation-unverified`.
- **Writes.** Every helper write refuses paths inside the package root.
- **Inspection.** `inspect-python` records imported names and aliases (graph format 1.1). A run can cite the graph as `static-graph` evidence.

### Examples
- **Flagship example** (`examples/synthetic`), now schema 1.1 and built by `tests/fixture_builder.py`:
  - donor-led lessons that differ from the target-led ones;
  - real semantic deltas, including the string-parsing deltas (`BigInt("")` is `0n`; Python `int("٣")` is 3);
  - seam evidence and an integration test for the pair;
  - real pins, written as tag@sha256 for the fixtures.
- **Slice and oracle.** The slice now rejects `-0` and other noncanonical spellings. The oracle tests them, so int()-lenient and BigInt-style mutants are caught.
- **No-fusion example.** It now records `minimal-fresh` with both lessons selected as pattern-only, instead of misfiling used lessons as deferred.
- **Lite tier.** New `examples/lite-dossier.md` template.

### Documentation
- **SKILL.md** gained:
  - a tier choice (lite or full);
  - donor and best-existing search;
  - product-led or exploratory framing;
  - a modular-monolith default;
  - a Pareto review;
  - reused-versus-authored provenance;
  - rights categories, including for dependencies;
  - an independent-review procedure for Claude Code and Codex.

  Every command now uses `"<skill-directory>/scripts/frankenmine.py"` with outputs outside the skill folder. The lineage paragraph moved to `references/research.md`. The trigger description now names reverse-engineer-anything (REA), states the new-product versus adopt-adapt boundary, and adds everyday phrasings (511 characters).
- **README.** Adds the Claude Code install path (`~/.claude/skills/frankenmine`, `/frankenmine`), tiers, the 1.1 contract and the new commands.
- **References.** The contracts, seams-and-bridges and verification references were rewritten more tightly. The continuation and handoff references gained the absolute command form.
- **Corrections.** `references/research.md` now records that the 0.1.2 continuation registered westack's manifest and that westack 0.2.0 was built through a Frankenmine run. The westack example now presents westack as a worked example, not a planning-only restriction.
- **Evals.** `evals/evals.json` gains `should_trigger` and `route` labels, plus six new cases: everyday phrasing, no donors supplied, a best-existing win, the lite tier, and two near-miss negatives.

### Round-2 review (2026-10-28)
A second independent review found that every 0.2.0 gate could be passed by declaration. This round binds records to files and closes the consistency holes it demonstrated; each change was written as a failing test first (`tests/v0_2_round2_tests.py`, 65 cases, including the review's fooling cases).

- **Rights against the route.** A selected 1.1 unit needs `rights.category`. A route that keeps donor code (dependency, narrow-port, ffi, process, rpc, wasm, or `reimplementation` with the new `basis: code`) needs rights route licensed-reuse or permission; source-available and proprietary code needs permission; idea-only rights allow only pattern-only or `basis: idea`. Retained dependencies on code routes are structured closure items `{name, pin, category, disposition}` (or `none: <reason>`), with exact pins.
- **Receipts tied to product bytes.** New `artifacts` manifest (path, sha256, origin reused, adapted or authored, parts, donor unit) gives product-file provenance. Receipts list the `artifacts` they tested; `check` re-hashes them and marks a changed latest receipt stale. `tested` and `demonstrated` need artifact-bound receipts. Each receipt has its own raw output unless it declares `raw_shared`. An oracle may not be a donor snapshot or sit in a donor snapshot folder.
- **Lite path** (superseded by the slim lite tier below). The template now assigns evidence IDs, says the hash is of the copied snapshot file, carries the 11 seam dimensions, the 10 tradeoff dimensions, the 13 delta names, a touches column, one meaning of "route" (the rights field is "rights basis"), a dependency table and an 11-item readiness checklist. New `check-lite DOSSIER.md` checks its tables, checklist and file hashes; SKILL.md tells the lite path to run it.
- **Interactions.** `independent` needs non-empty touches on every part. A key touched by three or more selected parts needs one group record covering all of them, verified by an integration test.
- **Review as an artifact.** An accepted review needs `review.report` (path and sha256 in the run root) whose text names the recorded reviewer and level, and at least one finding. New `review-packet RUN --output DIR` writes brief, evidence, oracles, proposed parts and alternatives for a fresh reviewer and withholds the decision, rationale, tradeoff prose and readiness verdict. The Claude Code and Codex how-to is in `references/verification.md`.
- **Authoring helpers.** `stamp` fills every missing file hash (and missing evidence revisions) into a new record and never rewrites a recorded hash. `scaffold` appends a candidate stub whose values are `TODO(scaffold)` placeholders (13 unknown deltas across languages) and an unresolved line, so scaffolding never makes a record pass. A not-applicable delta needs only `n/a: <reason>`. `none: <reason>` is accepted content; To do, WIP and Not yet known are placeholders.
- **Language identity.** `source_language` must agree with the candidate's evidence file extensions (small map).
- **Coverage.** In 1.1 every requirement must be covered under every decision, by a selected part's need or `requirement_coverage`; `existing:<product>` covers a best-existing product.
- **Handoff.** Integration status is now `verified`, `declared` or `not-recorded`, and counts interaction and integration tests. In design mode not-run tests are expected, and the closing step is the implementation authorization.
- **Donor searches and licence scans.** Optional `discovery_searches[]`; supporting-evidence kind `license-scan` (tool, version, saved output and hash; the helper never installs a scanner), citable by rights.
- **Pareto view.** Alternatives may carry `dimensions` (name, value, higher or lower is better). `report` prints the non-dominated set, the dominated alternatives and a note when the decision chooses a dominated one.
- **Docs.** `references/contracts.md` documents the manual 1.0 to 1.1 upgrade (there is no migrate command). The size table below is corrected. Schema 1.1 changes stay additive: new optional fields, closure items that may be strings or objects, and delta fields that are optional for not-applicable deltas.

### Slim lite tier (2026-10-28)
The round-2 lite template made lite heavier than the full tier had been (about 328 hand-written fields for a two-donor design). Lite is now short again, with machine checks kept on what matters most and an explicit exit to the full tier. Every change was written as a failing test first (`tests/v0_2_lite_tests.py`, 31 cases).

- **Template.** One page: brief bullets, a requirement table that carries coverage, donors, evidence, lessons, three options with a decision and rationale, parts (route, rights basis, touches, owner, material seams, evidence), one "Other seam dimensions" declaration, tests, pairs, review and an 8-item checklist. Dependencies appear only for code routes; receipts only if anything was implemented; no delta or protocol tables.
- **`scaffold-lite`** writes the dossier with numbered donors, evidence, both lesson directions, parts, acceptance and negative-control tests, and pair rows; every judgement stays a prompt, so it never passes until filled. **`stamp`** on a `.md` dossier fills empty SHA-256 cells into a new file and never rewrites a recorded hash.
- **`check-lite` checks:**
  - pins and snapshot hashes, with donor language checked against snapshot extensions;
  - the three options, the decision and its rationale, and fusion against reused units;
  - requirement coverage, and rights basis and licence category against each reused unit's route;
  - oracle independence, the saved review report (hash, reviewer and level), and receipts bound to product-file hashes when implementation is claimed.
- **Escalation and limits.** `check-lite` returns `escalate-to-full` for more than three donors, a process or rpc route, cross-language code reuse, or a key touched by three or more parts. It lists the full-tier checks it does not perform, so `lite-complete` cannot stand for checks lite skipped. The full tier is unchanged.
- **Job (a), re-run.** The two-donor design needs 87 hand-written fields, plus 4 review cells once a review is run. Before the slim tier it needed about 328, and in round 1 about 184. `stamp` filled 6 hashes, and `scaffold-lite` supplied the IDs, directions, purposes, oracle names and pair labels.

### Size
- SKILL.md: 1,451 words in 0.1.3; 1,607 after the first 0.2.0 pass (the earlier "1,600" predates the evidence-vocabulary link); 1,722 after round 2; 1,698 after the slim lite tier; 1,617 after the fix round.
- Reading cost, measured as SKILL.md plus the references a tier requires (whitespace-separated words; table pipes count):

  | Tier | 0.1.3 | 0.2.0 first pass | Round 2 | Now (words) | Now (bytes) |
  | --- | --- | --- | --- | --- | --- |
  | Lite, design only (SKILL.md and template) | 2,640 | 2,437 | 3,705 | 2,424 | 16,634 |
  | Lite with a reuse route (adds seams) | 2,640 | 3,096 | 4,537 | 3,256 | 22,232 |
  | Full (SKILL.md, contracts, seams and verification) | 2,640 | 3,652 | 4,853 | 4,829 | 34,050 |

  Following the evidence-vocabulary link adds 665 words to any tier. Before 0.2.0 the full set was mandatory for every run, at 20,643 bytes.

### Later (not in 0.2.0)
- Library and API mapping as its own delta surface, in the style of TransLibEval.
- Property-based differential tests and mutation testing of oracles.
- Import contracts generated from the ownership record.
- Schema compatibility checks for rpc protocols (OpenAPI, protobuf).
- A workflow-shaped record for skill and prompt donors.

### Not changed
- `research/` (pinned provenance hashes).
- Historical `evidence/` files.
- Installed or public copies.
- Release archives.
