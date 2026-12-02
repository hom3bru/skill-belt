# Designs: diverge, then converge

Frankenmine fixes the process, not the product. The dossier's sections and process steps stay fixed; what the product is, how wide it is and which shape it takes stay open. Like westack or adopt-adapt, it looks across every source for the strongest set of capabilities, and it weighs usefulness against bloat and what overlaps against what is unique. Unlike a do-everything super tool, it may build something narrow.

## Map capabilities

Across the reviewed donors, list each capability, the donors and units that provide it, and whether it is similar (two or more providers) or unique (one provider).
- For a similar capability, choose at most one implementation, one owner, with a reason: why this provider over the others.
- A unique capability is kept only if its usefulness for the chosen focus outweighs its bloat: dependencies, persistent state, processes and maintenance.
- Dropping a capability needs a reason. "no open need" is valid, as is another part already covering it, and a source need not contribute any part. Domain or purpose mismatch alone is refused, as for code seams.

The map is a working view, not a quota. It shows where donors overlap, so a design does not carry two implementations of one job, and what only one donor offers, so a unique strength is weighed rather than missed.

## Diverge

Sketch 2-3 genuinely different designs from different starting points: an anchor donor, a product shape, a user journey or a scope width. When the need allows, include at least one narrow-and-deep design and one broader design. Product shapes are chosen by trade-offs, never by default: for example a skill with scripts, a CLI, an extension or app, a library, or a service. There is no app-shaped template: a template would decide the product's shape before the evidence does.

Be creative here; two runs on the same brief may sketch different designs. Randomness lives only in ideation; evidence, rights and tests stay deterministic, and every design passes the same checks. A design's parts face the same route and rights gates whether or not it is chosen.

Each design records:
- its starting point;
- its shape, and its shape family: skill, cli, library, service, extension or app, whichever is nearest;
- its scope (narrow, medium or broad), its focus and what it leaves out;
- its parts: candidate IDs, `new:<component>` for authored code or `existing:<product>`;
- its stitched and borrowed counts, which the helper derives from its parts;
- its costs: dependencies, persistent state, processes and maintenance;
- its strongest reason against.

## Different in kind, not a slice

At least two designs must differ in mechanism, product shape, or the owner of the main state or authority; differing only in scope is not enough. A design whose candidate parts are a subset of another design's, in the same shape family, is a slice of that design, not an alternative. A parent skill with two subskills, followed by each subskill on its own, is one design shown three times. A narrow-and-deep design is narrow in its own right: built for its focus, not the broad design with parts taken out. A scope-width starting point picks a different job, not a smaller share of the same parts.

For a video and website-motion evidence tool, genuinely different designs could be:
- existing tools orchestrated as-is: a thin skill that drives tools the user already runs, with little authored code and no new store;
- the evidence living in an existing host: a Palette-native module, where Palette owns the records and the product adds only capture and review;
- a capture-first recorder: an extension or app that records first and lets the user mark the evidence afterwards, so the recorder owns the raw state.

Each changes what runs, who owns the state or what the user touches; a change of scope alone changes none of them.

`check` refuses a slice. It compares candidate parts only: `new:` and `existing:` parts do not make a slice an alternative, and a design with no candidate parts is never a slice. An undeclared shape family counts as shared. Sometimes the honest comparison is the whole product beside its first slice, for example when the user asks for it; record why in `chosen_design.slice_reason`.

**Diverge yourself.** When another agent or model does the design step as a contractor, hand it the brief and the evidence, not a design sketch. A split written into the handoff becomes the designs, and the contractor fills in slices of it instead of diverging.

## Scope is a choice

Strongest means strongest at the job the design picks. A do-everything design is a valid candidate and wins only when the comparison shows it is most valuable; a narrow design can win. Capabilities earn their place by usefulness against the stated focus, which trims a broad design as readily as it keeps a narrow one narrow. The smallest coherent product is the smallest one for the job its design picks, not the narrowest job.

## Converge as seams connect

After each part is decided, re-rank the remaining candidates by fit with the decided collection: shared runtime, data shapes and interfaces make a part cheaper; needed bridges make it costlier. A high-value part that does not fit may redirect the design only with an explicit note, "changes the shape because …", recorded in the design's `shape_changes`.

This joins the per-piece narrowing in [continuation](continue-synthesis.md#carry-the-design-forward) rather than repeating it: narrowing decides which needs are still open, and re-ranking decides which remaining part fits the collection best. Neither drops a recorded seam.

Within the chosen shape, use the fewest moving parts: add processes, services, databases or orchestration only on isolation, runtime or scaling evidence.

## Present and choose

Present 2-3 designs, recommendation first, each with its focus and exclusions, stitched and borrowed counts, costs and its strongest reason against. The user picks one or mixes them; a mix is a new design and passes the same checks. One design is enough only with a stated reason, such as the user asked for one or only one viable design exists.

The best-existing, minimal-fresh and fusion comparison stays. It is the sanity check by ablation, applied to the chosen design, not a replacement for the design step: compare the chosen design with the strongest applicable existing solution and a minimal fresh build, and drop what does not beat them. Keep the tradeoff dimensions that matter (coverage, complexity, state risk, rights, maintenance, cost, user outcome); when no option dominates, show the Pareto set instead of a universal score. Choose `fusion` only when a donor unit is reused; a fresh build or existing product applying donor lessons is `minimal-fresh` or `best-existing`, keeping them as selected pattern-only provenance.

A design not chosen stays recorded as an alternative. Its candidates stay in the record, so its code seams stay in the [seam ledger](contracts.md#seam-ledger-024) for every later revision.

## Records

A full record carries `capability_map`, `designs` and `chosen_design`; a lite dossier may add a Designs table. Fields, checks and the switch that keeps older records' results are in [record contracts](contracts.md#designs-03).

Traceability runs capability → requirement → test. The capability map says which part keeps each capability, a part's `need` or `requirement_coverage` says which requirement it meets, and `test.requirements` names the frozen tests that prove each requirement ([requirement trace](contracts.md#requirement-trace-032)). A capability kept for no requirement is bloat to justify; a requirement no test names is not yet designed.
