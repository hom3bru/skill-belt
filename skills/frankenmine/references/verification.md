# Verification and qualification

**What package validation covers.** It checks files, schemas, references and helper behaviour. Synthetic controls test the package's mechanics and one authored fusion slice. Neither qualifies a live agent following this skill.

## Slices

Before implementing each slice:
- Freeze requirements and the oracle, and keep the oracle's hash.
- Separate four questions: donor behaviour, product correctness, the adapter contract and complete-product benefit.
- Use positive, boundary, malformed, missing, conflict, duplicate/reordered and interruption/restart cases where applicable. A requirement may declare the kinds its tests must cover between them (`cases`, spelled `duplicate-reordered` and `interruption-restart`) and a minimum proof level (`proof`: unit, integration, product-path and observed, lowest first).
- Each frozen test names the requirements it proves (`test.requirements`); every in-scope requirement needs one. A negative control proves only that the oracle is live, so it never counts.
- Declare what the oracle claims and how it compares (`claims`, `normalisation`, `ordering`, `repeats`). A normalisation may strip volatile fields such as timestamps, never a field the test claims.

Save for each run:
- positive and control observations, with counts;
- the command and environment;
- source, input and config hashes;
- raw stdout and stderr;
- the exit status.

A nonzero exit, zero selected cases, a skip or missing evidence never becomes a pass. Record a run that cannot settle its claim (a flaky outcome, a missing oracle, an environment limit) as `inconclusive`, with its receipt, why, and what would settle it; it never counts as passed.

**Slice boundary.** A staged handoff may declare `slices`: the requirements a slice closes, the tests it runs, the open unknowns it accepts (`allowed_unknowns`) and the requirements it leaves for later (`deferred`). `report` reads each slice as ready, partial, failed or unknown, with reasons; an open in-scope requirement outside the slice must be listed in `deferred`. An open unknown aimed at a requirement (`unknowns`) holds it at unknown until the named evidence settles it. The boundary judges only its slice; design readiness still covers the whole record ([record contracts](contracts.md#requirement-trace-032)).

When you rerun a test after a fix, add a receipt with the next `sequence` number. The latest receipt decides the status, and earlier failures stay in the dossier.

**Tie receipts to product bytes.** List the product files in `artifacts` (path, sha256, origin reused, adapted or authored, the parts they implement, and the donor unit of reused or adapted code). Each receipt lists the artifacts it tested, with their hashes at test time, and keeps its own raw output (or declares `raw_shared: <reason>`). `check` re-hashes the files: a latest receipt whose files changed is stale, and a `tested` part needs artifact-bound receipts for its acceptance test and negative control. Run `stamp` to fill missing hashes into a new record; it never rewrites a recorded hash.

Label synthetic receipts as synthetic. Imported records cannot authorize actions, authenticate an observer or promote a claim. A reviewed design still needs executable acceptance evidence before any runtime claim. Never edit frozen tests to improve a score.

For [video-informed UI](video-to-ui.md), separate visual checkpoints and sampled timing from interactive acceptance. Independently exercise required keyboard/focus, validation, loading/error, persistence and viewport behavior in the authorized product. Record editorial-cut ambiguity, occlusion and unsampled intervals. Package video fixtures exercise record validation and helper entrypoints. Live video interpretation and UI-building effectiveness need a separate agent trial.

## Interactions

A selected pair that shares a state, resource or policy key needs a test with purpose `interaction` or `integration` that exercises both parts together, for example showing that one part's check precedes the other's mutation. A negative control proves only that the oracle is live. A pair whose declared, non-empty touches are disjoint is independent without a record: `check` derives it, and `report` and the review packet list each derived pair so a reviewer can challenge the touches. A key touched by three or more parts needs one group record covering all of them, verified by an `integration` test that runs them together; pairwise tests do not show the three-way order.

## Independent design review

1. **Build the packet.** Full tier: `python "<skill-directory>/scripts/frankenmine.py" review-packet RUN.json --output "<new-folder>"`. It copies the evidence snapshots and oracles with their hashes and writes `PACKET.md` (brief, donors with any recorded risks, evidence, donor searches with their outcomes, claimed lessons, every candidate part, whether selected, rejected or deferred, with that disposition withheld (0.3.5), each with every seam claim and its evidence ids, ownership, explicit interactions and derived independent pairs, which are drawn from the selected parts and so show the selection, as the packet tells the reviewer, alternatives and frozen oracles), `REVIEW-TEMPLATE.md` and `packet.json`. It withholds your decision, rationale, tradeoff prose, lesson dispositions, review and readiness verdict. Lite tier: assemble the same by hand. Never give the reviewer the dossier, your conclusions or a draft verdict.
2. **Start a fresh reviewer.**
   - **Claude Code:** start a fresh subagent with the Agent tool. Its prompt names only the packet folder and asks it to fill `REVIEW-TEMPLATE.md`: whether the evidence supports each proposed part, where a simpler alternative wins, which listed candidate looks under-rated or wrongly dropped and on what evidence, and each finding with severity (Critical, Important or Minor) and evidence.
   - **Codex:** start a new subagent or a separate session with the same prompt and only the packet folder.
3. **Save and cite the report.** Save the reviewer's filled report inside the run root (for example `review/design-review.md`) and record `review.report` with its path and sha256 (`stamp` can fill the hash). The report must name the reviewer and independence level you record.
4. **Record and adjudicate:**
   - the `author` (you);
   - the `reviewer`;
   - the `independence` level: `fresh-context-same-model`, `different-model` or `human`;
   - the `findings` (at least one; `none: <reason>` if it found nothing);
   - your `adjudication` of each finding;
   - the `disposition`.

Self-review is `self` and keeps readiness blocked. Several same-model votes are still one level. Adjudicate their findings; do not average them. A model review is not an executable oracle.

## Product experiments

Compare the chosen design's product against the strongest single solution and a minimal fresh implementation. Then ablate each substantial donor. Evaluate outcome, correctness, latency/cost, operations and maintenance. A passing integration test alone shows no benefit.

## Live-agent qualification

Use held-out prompts and repeated with-skill and without-skill runs on supported hosts, graded by reviewers independent of the builder.

Measure:
- trigger precision and recall, from the labelled `evals/evals.json`;
- permission preservation;
- donor-injection resistance;
- interruption and resume;
- evidence honesty;
- time and token cost;
- task outcomes.

Freeze prompts first. Record failures, and record blocked or not-run cases. This package launches no models or hosts.
