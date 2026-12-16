# Portable dossier contract 1.1

**Schemas.**
- `schemas/run.schema.json` is the current envelope (1.1). `schemas/run-1.0.schema.json` is the frozen 1.0 contract.
- Each record is validated against the schema its `schema_version` names. A 1.0 record therefore parses exactly as before. A 1.0 record that uses a 1.1 field is rejected, and an unsupported version is named.
- Every 1.1 addition is optional in the schema. A 1.0 record can never become design-ready, because the review gate needs 1.1 fields; see "Upgrading a 1.0 record" below.
- The helper's JSON Schema subset comprises local `$ref`, `oneOf`, `type` (one type or a list, including `null`), `properties`, `required`, `additionalProperties`, `items`, `minItems`, `minLength`, `minimum`, `pattern`, `enum`, `const` and `uniqueItems`. Relationship and readiness checks follow schema validation.

**Evidence.**
- Stable IDs connect every group.
- **Source evidence** cites a pinned donor revision, path, line range, observation kind, scope, digest and limitations. Its snapshot path is relative to the run directory and confined to it; links and escapes are rejected. Copy only lawful, bounded source.
- **Visual evidence** is the optional closed `type: video-frame` variant in `evidence`, described in [video intake](video-to-ui.md). It retains donor identity/revision, path, scope, limitations, snapshot and sha256, and replaces line ranges with typed temporal and image provenance. It qualifies visual discoveries, candidate provenance and visual seams. Its `kind` accepts `claimed` and `present`, with narration requiring `claimed`. Separate rights evidence and product execution receipts remain required. Text evidence retains all existing kinds and line-range semantics.
- **`supporting_evidence`** is weaker than a source snapshot:
  - `documentation` and `product-observation` need a URL and a `retrieved` date;
  - `screenshot` needs a local snapshot (binary allowed), its sha256 and a retrieved date;
  - `static-graph` is a JSON graph or cut vector (from `inspect-python`, `inspect-js` or `seam-report`) whose `revision` matches its donor; cite it on the existing candidate it supports, never as a second ledger;
  - `license-scan` is saved licence-scanner output (ScanCode, ORT, Syft or similar) with `tool`, `tool_version`, snapshot and sha256. The helper reads the output and never installs or runs a scanner.
- Alternatives may cite supporting evidence and donor searches. A seam may cite a static graph of its own donor. Rights may cite a licence scan of their own donor and require evidence independent of video pixels. Discoveries and candidate provenance cite donor text or typed visual evidence, with each claim bounded by its evidence.
- Evidence `kind` is the author's claim. Byte, revision and line checks cannot prove wiring or execution, and an observed claim must cite its authorized trace and be reviewed manually.
- **`discovery_searches`** (optional) record each donor or best-existing search: `source`, optional `query`, `date`, `outcome` (0.3.5), `considered`, `chosen`, `rejected` and `reason`. See the [query ledger](#query-ledger-035).

**Text.** Unfinished text blocks readiness wherever it appears in the record.
- **Placeholders:** TODO, To do, TBD, WIP, Not yet known, FIXME, or a leading `?`. Also a value of three words or fewer, or a word followed by `:`, when it begins with unknown, pending or unclear. A bare `None` is a placeholder.
- **Nothing to record:** write `none: <reason>` where nothing exists (no effects, no dependencies) and `n/a: <reason>` where a field does not apply.
- **Exempt:** blind spots, limitations and unresolved items.
- **Scaffold marks:** any value starting `TODO(scaffold)` blocks readiness wherever it sits, including in unselected candidates.

**States.**
- Design phases: queued, inspected, candidate, qualified, selected, deferred, rejected, design-reviewed.
- Implementation states: not-started, implemented, tested, demonstrated.
- Design decisions never change implementation state.
- In implementation mode, `check` reports `design-ready; implementation-unverified` until every selected part is tested and its required tests pass.
- Skeletons fail readiness on purpose. Never invent evidence to turn a check green.
- `brief.question` is `product-led` or `exploratory`. Only an exploratory brief may start without requirements.
- Before a need is rated down or dropped, search the plans and rules ([search before rating down](#search-before-rating-a-need-down-035)).

**Selected candidates.** A selected candidate needs:
- **Seam.** Every seam dimension, plus `seam.evidence` that includes source evidence from its own donor. A pattern-only part crosses no code boundary, so it may record only `seam.evidence` and `seam.adaptation`: the assumptions the pattern relied on in the donor, and why they hold in the product. Every other route needs every dimension, selected or not.
- **Basics.** Evidence, a need and a falsifier. `need` may be one requirement ID or a list.
- **Reuse.** Closure, a route and rights. A `reimplementation` declares `basis`: `code` (rewritten from the donor's source) or `idea` (rebuilt from the documented behaviour).
- **Placement.** Contract, owner, caller, recovery, update plan, and acceptance and negative-control tests.
- **Donor.** Evidence, rights evidence and discoveries must come from the candidate's own donor. The donor must be reviewed and pinned: a full commit, or `<immutable-tag>@sha256:<digest>`; `unpinned`, branches, `HEAD` and floating tags fail.
- **Rights.** Rights must be reviewed, with a `category` (open-source, source-available, proprietary, public-domain or task-authored); `unknown` blocks. A code route (dependency, narrow-port, ffi, process, rpc, wasm, or reimplementation with basis `code`) needs rights route `licensed-reuse` or `permission`, and source-available or proprietary code needs `permission`. `idea-only` rights allow only pattern-only or reimplementation from the idea.
- **Retained dependencies.** On a dependency, narrow-port, ffi, process, rpc or wasm route, `closure` lists structured items `{name, pin, category, disposition}` (disposition retain, replace, bridge, exclude or unresolved; optional `license`, `obligations`, `evidence`), or reads `none: <reason>`. A retained or bridged item needs an exact pin (commit, tag@sha256 or one exact version); an unknown category or unresolved disposition blocks, and a source-available or proprietary item needs `permission`.
- **Languages.** `source_language` must be one of the donor's languages and must agree with the extensions of the candidate's own evidence files (a small map: `.js` JavaScript, `.ts` TypeScript, `.py` Python, `.rs` Rust, `.go` Go, and so on; unmapped extensions are ignored). `target_language` must equal the brief's; for process/FFI/RPC/WASM routes it is the receiving side.
- **Semantic deltas.** All 13 dimensions, none unknown, are required only when a reuse route moves behaviour across a language boundary. Reuse routes are dependency, narrow-port, ffi, process, rpc, wasm and reimplementation. A not-applicable delta needs only `dimension`, `status` and `reason`; every other delta also needs donor and target semantics, conversion and a test.
- **Protocol.** Process and rpc routes need a protocol that is not entirely `n/a`.

**Ownership and interactions.**
- Ownership keys are unique after normalising case, whitespace and separators.
- A candidate's `owner` must appear in `ownership`. Each key it `touches` needs an ownership entry.
- A selected pair whose declared, non-empty `touches` share no key is independent without a record: `check` derives it and `report` lists it. Every other selected pair needs an interaction record:
  - `independent`: every part declares non-empty `touches`, the touches share no key, and a rationale is given (optional where the pair is derived).
  - `compatible` or `resolved`: evidence, plus a required test whose purpose is `interaction` or `integration`.
  - `conflict` or `unknown`: blocks readiness.
- A key touched by three or more selected parts needs one group record whose `components` include all of them, `compatible` or `resolved`, verified by an `integration` test. Pairwise records do not cover it.
- Higher-order risks also need the global review.

**Decision.**
- Alternatives must include best-existing, minimal-fresh and fusion, with tradeoffs. In a record with designs they are the ablation of the chosen design, not the design step ([Designs](#designs-03)). Each may carry `dimensions` (`name`, numeric `value`, `direction` higher or lower is better); a dimension keeps one direction across alternatives. `report` prints the non-dominated (Pareto) set and the dominated alternatives, and notes when the decision chooses a dominated one; the decision still needs its rationale.
- Every requirement must be covered under every decision: by a selected candidate's `need`, or in `requirement_coverage`, which maps requirements to selected candidate IDs, `new:<component>` for authored code and `existing:<product>` for a best-existing product. Under the [requirement trace](#requirement-trace-032) rules an out-of-scope or deferred requirement needs no coverage, and every in-scope one also needs a frozen test naming it.
- **`fusion`** needs at least one selected donor unit on a reuse route.
- **`minimal-fresh` and `best-existing`** may keep only pattern-only lessons selected.

**Review and blockers.**
- A donor-led discovery that duplicates a target-led one is rejected.
- The review records `author`, `reviewer` and `independence`: `self`, `fresh-context-same-model`, `different-model` or `human`. Readiness needs an accepted disposition, a reviewer who is not the author, a level other than `self`, at least one finding, and `review.report` `{path, sha256}`: the reviewer's saved report inside the run root, which must name the recorded reviewer and level as whole words (0.3.4: `planning` does not name reviewer Ann). The 1.0 `independent` boolean must agree with the level.
- `unresolved` holds design blockers only and must be empty before readiness. Resolve a blocker with evidence or a documented scope reduction, never by deletion alone. Reasoned donor deferrals do not block a bounded design.
- An open `unknowns` entry with `blocks: true` blocks readiness too ([requirement trace](#requirement-trace-032)).

**Tests, receipts and product files.**
- Test status is not-run, pass, fail, inconclusive, skipped or blocked, and executed statuses (pass, fail and inconclusive) need receipts.
- An oracle may not be a source-evidence snapshot or sit in a folder that holds one. From 0.3.4 the comparison follows the host's path rules, so letter case or a `./` segment does not hide a snapshot.
- Several receipts for one test need unique `sequence` numbers. The latest decides the status; earlier failures are kept and reported.
- A passing latest receipt needs positive case counts and hash-verified raw output and oracle. A negative control needs observed detection.
- Each receipt has its own raw output, unless every receipt sharing it declares `raw_shared: <reason>`.
- `artifacts` lists the product files with `path`, `sha256`, `origin` (reused, adapted or authored) and the `candidates` they implement; reused or adapted files name their donor `unit` and need a part on a code route. Receipts list the `artifacts` (path and sha256) they tested; `check` re-hashes them, and a latest receipt whose files changed is stale. A `tested` or `demonstrated` part needs artifacts of its own, listed by the latest receipts of its acceptance test and negative control.

**Authoring helpers.** `stamp RUN --output NEW` fills every missing file hash (evidence, supporting evidence, oracles, raw outputs, artifacts, review report, prior record) and missing evidence revisions into a new record; a recorded hash that disagrees with its file is reported, never rewritten. `scaffold` appends a candidate stub (seam, rights and, across languages, the 13 deltas) whose values are `TODO(scaffold)` placeholders and adds an unresolved line, so the record stays blocked until it is filled; a pattern-only stub gets the short seam (evidence and adaptation).

## Licence salvage (0.2.3)

The [licence salvage rule](seams-and-bridges.md#licence-salvage) applies to inspected candidate parts, including those rejected or deferred. Uninspected donors may still be deferred with a scope and reason; inventing an implementation plan for unread code is not required. Once a part has been inspected, do not silently discard it for licence alone. Full records account through candidates; lite additionally requires an exclusion row for every blocked, rejected or deferred donor, so an uninspected nonlicence deferral uses `Reason: other` and reasoned `n/a:` cells. This difference reflects lite's donor-level status table, not permission to drop inspected full-record parts.

**Full JSON.** Schema 1.1 adds one optional closed `candidate.licence_salvage` object, with two variants:

```json
{
  "route": "reimplementation-idea",
  "implementation_plan": "Build our own membership ledger from independent requirements; copy no donor material",
  "acceptance": "accept-ledger",
  "negative_control": "control-ledger"
}
```

`route` may also be `pattern-only`, but the same concrete independent implementation plan and own tests are mandatory; the label alone is insufficient. A separate companion reimplementation candidate may hold the plan's implementation detail; this object must still account explicitly for the build-own option and link its tests. The tests must exist, be distinct and frozen, and have acceptance and negative-control purposes; failing, skipped or blocked tests do not establish readiness. Oracles retain the existing independence and file-hash checks. A planned option does not become a selected part or supply requirement coverage.

```json
{
  "route": "blocked",
  "blocker": "terms",
  "detail": "Named source unit cannot be accessed under the owner's terms section 4; reopen after permission"
}
```

`blocker` is `patent`, `terms`, `trademark` or `hard-line`. The detail names the specific restriction, affected unit and reopening evidence; copyright/licence alone is not a substitute blocker.

For rejected/deferred candidates, `check` requires the field when rights status is restricted/unknown, rights route is unresolved, category is unknown, or the exclusion's alternative/rights rationale (or blocked/deferred donor reason) mentions `licence`, `license` or copyright. These conservative triggers avoid spelling-dependent bypasses; they do not determine whether a restriction is legally binding or the only reason. Any supplied salvage object is validated, even on selected candidates, and never overrides selected reuse checks. Existing 1.1 records without such exclusions remain valid without the field. Schema 1.0 remains byte frozen; affected 1.0 readiness errors name the 1.1 field to add after manual upgrade.

**Lite dossier.** Add this table only when there are excluded candidates (including each blocked/rejected/deferred donor):

| Excluded candidate | Donor | Phase | Reason | Route | Implementation plan or blocker detail | Acceptance | Negative control | Blocker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X1 | D1 | rejected | licence-only | reimplementation-idea | Build our own membership ledger from independent requirements; copy no donor material | T1 | T2 | n/a: build option |

`Phase` is rejected/deferred; `Reason` is licence-only (also accepts license-only) or other. Routes and blocker categories match the full object. A build option references the dossier's own acceptance and negative-control specifications. Blocked options use reasoned `n/a:` test cells. Nonlicence exclusions may use reasoned `n/a:` route and plan cells. `other` cannot override a licence/copyright mention in donor status or a restrictive/unknown licence category. Existing complete dossiers with no excluded inputs need no new table. Selected parts retain every existing code-route rights check. The table is accounting, not a selected parts list.

`check-lite` checks typed route/blocker choices, concrete plan text, references and test purposes. Lite treats its saved test specifications as design-frozen; it does not prove they were independently authored. Review must assess actual plan substance, source exposure, non-copying, blocker truth and independent tests in both tiers.

## Seam ledger (0.2.4)

A **code seam** is a candidate on a code-keeping route: dependency, narrow-port, ffi, process, rpc, wasm, or reimplementation with basis `code`. Every code seam qualified in any prior revision appears in the current design as stitched (selected on a code route) or rejected/deferred with a reason; a continuation may not drop one.

**Full JSON.** Schema 1.1 adds three optional fields:
- `prior_record` `{path, sha256}`: the previous revision's record, copied inside the run root. `check` confines and hash-verifies it like other evidence (`stamp` fills a missing hash), requires a valid 1.0 or 1.1 record, and collects its code seams.
- `candidate.carried_from`: the prior candidate ID a renamed candidate carries. It must name a candidate in `prior_record`.
- `candidate.code_reuse_declined`: why a candidate stitches no donor code although code was lawful, or qualified before.

Each prior code seam is matched by every current candidate with the same ID or `carried_from`:
- selected on a code route: stitched;
- rejected or deferred: needs `code_reuse_declined`;
- queued, inspected, candidate or qualified: parked, and blocks;
- selected on pattern-only or reimplementation from the idea: a downgrade, which needs `code_reuse_declined`;
- no match: dropped, and blocks with the seam's ID.

Rejected and deferred seams stay in the record, so checking each revision against the one before carries the ledger across every earlier revision. Supply the immediately previous record; the checker follows one hop.

Independently of `prior_record`, a selected candidate whose rights route is `licensed-reuse` or `permission` but whose route is pattern-only or reimplementation from the idea needs `code_reuse_declined`. The reason must be real text, not `n/a:` or `none:`, and must not rest only on domain or purpose mismatch. A reason that mentions domain, purpose, unrelatedness, a use case, a different product or category, or what the donor was built for, and names no concrete incompatibility (semantics, closure, runtime, cost, maintenance, state, performance, rights and similar), no lack of an open need ("no open need", "not needed") and no coverage by another part ("already covers", "duplicates", "redundant"), is refused. From 0.3.5 a reason that opens with a label for what the source is or does is refused too, unless it cites file:line evidence of the mismatch or says no open need requires the part or another part covers it ([stereotype labels](#stereotype-labels-035)). Detection is conservative and keyword-based; review judges whether the stated incompatibility is true.

`report` opens, right after the title, with `Stitched code units: N (IDs) · Borrowed ideas: M (IDs)`, counted over selected candidates by route class, then `Open needs:` for requirements that no selected part or `requirement_coverage` entry covers. Existing records without these fields keep their results unless a selected part already pairs code-reuse rights with an idea route. Schema 1.0 remains byte frozen and rejects the new fields.

**Lite dossier.** A continuation may add this table; `check-lite` checks it when present:

| Prior seam | Prior route | Current disposition | Reason |
| --- | --- | --- | --- |
| S1 | narrow-port | rejected | Donor dedup mutates the caller's set in place; our store validates before mutating, so the state semantics conflict |

`Prior route` must be a code route. `Current disposition` is `stitched: <part>` (a part on a code route), `borrowed: <part>` (a part on pattern-only or reimplementation from idea), `rejected` or `deferred`. Every disposition except stitched needs a concrete reason under the same rule; a stitched row may read `n/a: stitched as <part>`. Lite has no prior-record file, so it cannot see a seam left out of the table: listing every prior code seam is the author's duty, and review checks it. Lite does not apply the lawful-reuse reason rule to its parts table.

## Designs (0.3)

The method is in [designs](designs.md): map capabilities across donors, sketch 2-3 contrasting designs, converge on one, then ablate it against the best existing solution and a minimal fresh build.

**When the rules apply.** Schema 1.1 adds three optional top-level fields: `capability_map`, `designs` and `chosen_design`. The design rules apply when a record carries a `designs` block; `init` writes an empty one (and an empty `capability_map`), so every new record meets them. A supplied `capability_map` is checked with or without designs. A record that carries neither keeps exactly its 0.2.4 result, which is how shipped examples and earlier 1.0 and 1.1 records stay valid. A continuation cannot leave the rules by deleting the block: every design in its `prior_record` must still be listed. This is the smallest honest switch: no version field to keep in step, and no rule that reaches back into records written before the rules existed. Its limit is that a brand-new record written by hand without `init` and without a designs block is checked as a 0.2.4 record; review should ask where its designs are. The 0.3.3 slice rule rides on the same switch. Records without designs keep their 0.2.4 result, and the legacy digest that pins them is unchanged. A 0.3.0-0.3.2 record whose designs nest is now refused, which is the failure it fixes.

**`capability_map`** lists `{id, capability, providers: [{donor, unit}], kind, chosen, reason}`:
- `kind` is `similar` (two or more distinct providers) or `unique` (exactly one), and must match the providers;
- each provider names a known, reviewed donor;
- `chosen` is one selected candidate whose donor is a provider, or `null` when the capability is dropped; a list is refused, and listing the same capability twice (compared without case or spacing) is refused, so a capability keeps at most one implementation;
- `reason` is real text; a dropped capability needs a concrete reason under the code-seam rule ("no open need" and "already covered" count; domain or purpose mismatch alone is refused).

**`designs`** lists `{id, starting_point: {kind, detail, donor?}, shape, shape_family?, scope, focus, leaves_out, parts, costs: {dependencies, persistent_state, processes, maintenance}, reason_against, shape_changes?}`:
- one to three designs; one needs `chosen_design.one_design_reason`, and an empty block blocks readiness;
- `starting_point.kind` is `anchor-donor` (which needs `donor`), `product-shape`, `user-journey` or `scope-width`; two designs may not share a starting point, and two with the same parts and shape are one design;
- `scope` is `narrow`, `medium` or `broad`; two or more designs need a narrow one and a wider one, or `chosen_design.same_scope_reason`;
- `shape_family` (0.3.3, optional) is `skill`, `cli`, `library`, `service`, `extension` or `app`, the nearest family of `shape`. A design whose candidate parts are a non-empty subset of another design's, in the same shape family, is a slice of it, and `check` refuses it unless `chosen_design.slice_reason` says why the comparison is still honest. An undeclared family counts as shared, so two nested designs pass only by declaring different families. `new:` and `existing:` parts are not compared, and a design with no candidate parts is never a slice. Two designs with the same candidate parts in one family are reported as one design, and a pair already reported as having the same parts and shape is not reported again as a slice;
- `parts` are candidate IDs, `new:<component>` or `existing:<product>`. Every design passes the same checks: a candidate part may not be on route `defer`, its donor must be reviewed and its rights resolved, and a code route needs licensed-reuse or permission rights (permission for source-available or proprietary code);
- each `shape_changes` entry reads `changes the shape because <reason>`;
- text fields follow the placeholder rules (`none: <reason>` is accepted for a cost or an exclusion).

**`chosen_design`** is `{design, rationale, one_design_reason?, same_scope_reason?, slice_reason?}`. It is required when designs exist and must name one. The chosen design's candidate parts are exactly the selected candidates: a part that is not selected, or a selected candidate missing from it, blocks. Designs and capabilities share the stable-ID namespace.

**Across revisions.** A design not chosen stays in the record as an alternative, and its candidates stay too, so its code seams enter the [seam ledger](#seam-ledger-024) of the next revision. `check` names any prior design that was dropped.

**Report and review packet.** `report` adds a Capability map section (similar, unique, kept and dropped counts, then one row per capability) and a Designs section: a side-by-side table with the recommended design first, its stitched, borrowed and new counts derived from its parts, costs, strongest reason against and shape changes, then the recommendation and its rationale. Records without these fields render as before. `review-packet` lists every design by ID and each capability's providers, and withholds the chosen design, its rationale and the capability choices and reasons; it lists every candidate by ID with each part's disposition withheld (from 0.3.5 in records without designs too; ownership, interactions and derived pairs still show the selection, as the packet states). From 0.3.3 the comparison table has a Shape family row and a `slice_reason` bullet, each packet design line names its family, and the packet and its review template ask the blind reviewer whether the designs are genuinely different or one is a slice of another.

**Lite dossier.** A dossier may add this table; `check-lite` checks it when present:

| Design | Starting point | Shape | Scope | Focus and exclusions | Parts | Stitched / borrowed | Costs | Strongest reason against |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DS1 | anchor-donor: D1 membership lesson | One Python module | narrow | One deduplicated list; leaves out sync | P1, P2, new:Store | 0 / 2 | none: standard library, one file, no process | Reports only a count of new entries |

with the bullets `- **Chosen design:** DS1`, and where needed `- **One design reason:** …` or `- **Same scope reason:** …`. `check-lite` checks one to three rows, the starting-point form and a known anchor donor, distinct starting points, the scope, the `N / M` count form, the chosen-design bullet, and that the chosen design lists exactly the parts table (plus `new:` or `existing:` entries) with counts matching its parts' routes. Lite lists only the chosen design's parts, so it cannot check the rights of parts in designs not chosen; its output says so. The template does not carry the table, which keeps the default reading set inside its budget. The lite table has no shape-family column, so `check-lite` does not apply the slice rule; review asks.

**Limits.** The checks establish structure, references and consistency, and refuse a same-family slice. Whether designs that pass are genuinely different (a declared family can be wrong), whether a reason against is the strongest one, whether a kept capability is worth its bloat, and whether re-ranking happened are judgements for review, and live-agent behaviour remains unqualified.

## Requirement trace (0.3.2)

The ideas come from reverse-engineer-anything's obligation ledger and are rebuilt here; no code is copied. Requirements come from the brief and are never generated from donor surfaces, so a donor's shape never becomes the product's spec. There is no interface-kind table, no stage pipeline and no app-shaped proof level.

**When the rules apply.** Schema 1.1 adds the optional fields below. The trace rules apply when a record uses any of them; `init` writes an empty `unknowns` block, so every new record meets them. Once any field is used, every in-scope requirement is traced, not only the ones the author chose. A record that uses none keeps exactly its 0.3.1 result, which is how shipped examples and earlier 1.0 and 1.1 records stay valid (the 0.3 legacy digest pins them). A continuation cannot drop a requirement to leave the rules: every requirement in its `prior_record` must still be listed, marked out-of-scope or deferred if it no longer applies. From 0.3.4 a prior record that used the trace switches the rules on for its continuation, even one that carries no 0.3.2 field. This is the smallest honest switch, as with the designs block. Its limit is that a record written by hand without `init` and without any 0.3.2 field is checked as a 0.3.1 record, so a requirement met only by `new:<component>` with no test still passes there; review should ask where its trace is.

**Trace.** `test.requirements` lists the requirement IDs a test proves, and each must be a brief requirement. Before design readiness every in-scope requirement needs at least one frozen test naming it; a planned (`not-run`) test counts. From 0.3.4 a requirement whose naming tests are all failed, skipped or blocked is not traced. A negative control may name requirements but never counts: it shows that the oracle is live, not that the need holds. Together with the capability map, the chain runs capability → requirement → test: a part's `need` or `requirement_coverage` says what meets a requirement, and the tests that name it say what proves it.

**Acceptance profile.** A requirement may declare:
- `cases`: the case kinds its tests must cover between them, from verification's list: positive, boundary, malformed, missing, conflict, duplicate-reordered and interruption-restart;
- `proof`: the minimum proof level, from the neutral levels unit, integration, product-path and observed (lowest first); a higher level meets a lower one;
- `disposition`: in-scope (the default), out-of-scope or deferred, with a `reason`. An out-of-scope or deferred requirement stays visible in the brief and the dossier, is never deleted, and needs no part, coverage or test.

A test declares the `cases` it exercises and the `proof` level it reaches. `check` fails when the frozen tests naming a requirement leave one of its case kinds uncovered, or none reaches its proof level; a test without `proof` reaches none.

**Unknowns register.** `unknowns` lists entries with `id`, `question`, `affects` (one or more requirement IDs), `next_evidence` (what would settle it), `blocks` (true or false), `status` (open or resolved) and, once resolved, `resolution`. An open unknown with `blocks: true` blocks readiness. An open unknown that does not block holds every requirement it affects at "unknown" in `report`, even when that requirement's tests pass. Unknown and slice IDs share the stable-ID namespace.

The three registers stay as they are and do different jobs: `blind_spots` sits on each donor and says what was not inspected; `unresolved` holds design blockers that are not tied to one requirement and must be empty before readiness; an unknown is a question aimed at named requirements, with the evidence that would settle it. Move a blind spot or an unresolved line into `unknowns` when it bears on a requirement.

**Slices.** `slices` lists entries with `id`, `requirements` (what the slice closes), `tests` (what it runs) and optional `allowed_unknowns` (open unknowns it accepts) and `deferred` (requirements it leaves for later). `check` refuses unknown references, a requirement both closed and deferred, and an allowed unknown that blocks. `report` gives each slice one result, with reasons:
- failed: a slice test failed;
- unknown: a slice test is `inconclusive`, an open unknown not in `allowed_unknowns` affects a slice requirement, or a record finding names a slice test or its receipt;
- partial: no slice test names a slice requirement, a naming test has not run, a profile is unmet, or an in-scope requirement outside the slice is still open and not listed in `deferred`;
- ready: none of these.

This replaces the all-or-nothing gate only for slices that declare a boundary: design readiness and the implementation state still cover the whole record.

**Results and oracles.** Test status adds `inconclusive`: the test ran but cannot settle the claim, as the evidence vocabulary defines it. It needs a receipt like pass and fail, never counts as passed or tested, keeps a required test from readiness and never promotes a part. A test may declare its oracle's semantics: `claims` (the fields or properties it asserts), `normalisation` (`{field, rule}` entries the oracle applies before comparing), `ordering` (ordered or unordered) and `repeats` (a minimum run count). `check` refuses a normalisation that names a claimed field (compared without case or spacing) and a normalisation declared without `claims`. Whether a rule erases a claim some other way, and whether the ordering and repeats fit the claim, are for review. Freshness stays with byte hashes: there is no clock-based expiry.

**Report.** `report` adds a Requirement trace section (each requirement out-of-scope, deferred, failed, unknown, untraced, tested or untested, with the tests naming it and any unmet profile), an Unknowns section and, when slices exist, a Slices section; each test line names the requirements it proves. Records without 0.3.2 fields render as before.

**Lite dossier.** Lite carries no trace column. The lite template is at 725 of its 726-word budget and the default reading set at 3,136 of 3,137, and a Req column on the Tests table costs about eight words; lite results are pass or fail only. A design that needs a requirement-to-test trace, profiles, unknowns or slices uses the full record.

## Speed lessons (0.3.5)

These rules come from the 2026-12-06 skill-dna report on frankenmine, deep-dive and adopt-adapt (section 2, items 2, 4, 6 and 7; items 3 and 5 are in [verification](verification.md) and [continuation](continue-synthesis.md)). `check` enforces the query-ledger outcome, stereotype labels and donor-risk evidence; the plans search, deep-dive intake and whether a donor needed a risk screen are instructions that review asks about.

### Query ledger (0.3.5)

A search that was claimed but never run, or a grep that failed silently, looks like an empty result. So every `discovery_searches` row records `outcome`:
- `results`: the query returned sources; `considered` lists them.
- `none`: it ran and found nothing; `considered` may be empty and `chosen` must be.
- `error`: it failed (a rate limit, a 403 or 429, a bad path); `reason` holds the error and `chosen` must be empty.

`check` refuses a row without an outcome. A row written before 0.3.5 still loads, renders in `report` and `review-packet` as "outcome not recorded", and `check` names the field to add; nothing crashes. A continuation keeps every row of its `prior_record`, so a failed or empty query cannot vanish: `check` names a dropped row, and a kept row whose outcome, source, query or date changed (a row written before 0.3.5 may gain its outcome; log a rerun as a new row). Log greps inside a donor and negative searches (looked for X, found none) as rows too, with the donor or path in `source`. Every "searched X" claim in a dossier names its row ID.

### Search before rating a need down (0.3.5)

Before a need is marked out-of-scope or deferred, or a lesson's `target_need` stays a `hypothesis:` because no stated need matches it, search every status folder of `<plans_dir>` ([user profile](user-profile.md)) and the project's rules (AGENTS.md, CLAUDE.md, CODEBASE_RULES.md and similar) for it. In one review a grep of the plans found a deferred plan behind a finding rated DISCARD 1 and restored it to ADAPT 2. Keep the search bounded, and skip what the run must not read: held-out evaluation records and the plan for this run itself. Record where you searched as a `discovery_searches` row (`source` names the folders, with an outcome) or, in a lite dossier or an answer, in one line. A plan found there is added to the brief as a requirement citing the plan's path, or the lesson stays a `hypothesis:` naming the plan; how a plan ranks against a need the user stated is unsettled (skill-dna report section 3). Nothing found leaves the need as it was.

### Stereotype labels (0.3.5)

"Cypress is a browser test framework" and "Radar fetches feeds, not signed archives" dropped real findings, and both passed the domain check: the first names no domain word, and concrete words such as "browser" and "test" do not make a label a reason. A reason that opens with an identity label (`X is a Y`, `X is a <domain> tool`, `X is not a Y`) or a contrast label (`X does A, not B`) is refused wherever the code-seam rule applies: `code_reuse_declined`, a dropped capability, and the lite Prior seams table. It passes when it cites file:line evidence of the mismatch, or says no open need requires the part or another part covers it. Backticks, quotes, a second sentence and a leading disposition such as `Rejected:` do not hide a label; a negated need or coverage phrase ("does not overlap") is not one, and a version such as `v12.3:1` is not a file:line citation. A concrete mismatch phrased as a label ("Its amounts are integer cents, not decimals") therefore needs its file:line. Detection is keyword-based and catches only these forms; a label phrased another way, and a skip that was never written down, are for review.

### Donor risks (0.3.5)

A skill, hook, MCP server, plugin or agent-config donor can carry instructions aimed at the agent that reads it. For these donors, screen each one as adopt-adapt's donor-risk audit does (its `due-diligence.md`), and record the result on the donor as optional `risks`: `{code, evidence, status, scope}`, with `status` present, absent or unknown. Evidence cites file:line or a URL. A `present` risk forbids taking that donor as a `dependency`, as adopt-adapt forbids ADOPT; any other route records the fix in its seam, and review judges it. A missing `risks` field says nothing was screened, so a screened donor lists every code it checked, `absent` ones included (adopt-adapt accepts `[]` after screening; here a clean screen stays visible, and `check` refuses an empty list). Codes come from adopt-adapt's due-diligence list and are not validated here. Donor records carry no kind field, so `check` cannot tell which donors needed the screen; review asks. `review-packet` and `report` show each donor's risks, so the reviewer sees them; in the speed kit four findings were wrong because the verifier never received the donor-risk section.

## Upgrading a 1.0 record

There is no migrate command. Upgrade by hand, then run `check`:
1. Set `schema_version` to `"1.1"`.
2. Add `review.author` and `review.independence`, and drop or align the `independent` boolean.
3. For each selected candidate, add `seam.evidence`, `rights.category`, `touches`, and `basis` on a reimplementation.
4. Give each pair that shares a key an `interaction` or `integration` test; a pair whose declared touches are disjoint needs no record.
5. Add `requirement_coverage` for any requirement no selected candidate's `need` covers.
6. For an accepted review, save the reviewer's report in the run root and add `review.report`.
7. In implementation mode, add `artifacts` and the `artifacts` each latest receipt tested.

Every remaining readiness message names the field to add or the rule to meet.
