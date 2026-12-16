# Seam playbook: find, rank, stitch, join, update

[Seams and bridges](seams-and-bridges.md) says what a seam must satisfy and which route fits. This playbook is the method for the rest: find candidate seams in an unfamiliar donor, compare cuts, stitch a chosen unit behind a recipient-owned interface, join two donors, and keep the stitch current. It adds no record tier and no mandatory side file: use each step only as deep as the decision needs. Rights, execution, review and test gates are unchanged; nothing here weakens them.

**One ledger.** Every finding is evidence for a candidate. When a scan or report supports a seam, attach it to an existing candidate ID (`seam.evidence`, or the lite parts table); register a new candidate only for a new unit. Never start a second ledger, and never turn a code seam into an idea silently: a lawful code seam stays in the [seam ledger](contracts.md#seam-ledger-024) as stitched, or rejected or deferred with a concrete reason.

**Ideas, not code.** Each mechanism below was reimplemented from an idea; [Sources](#sources) names where each came from. No donor code or text was copied.

## 1. FIND

1. **Pin the repository**: a full commit, or an immutable tag plus a content digest, before any claim.
2. **Inventory roots**: package, build, test and config roots; runtime entrypoints (bins, export maps, framework routes, plugin registries, workers); generated code and its generator; licence units (per-folder LICENSE and NOTICE files, vendored third-party code).
3. **Reachability from framework-aware entrypoints.** Frameworks make some files roots by convention (routes, pages, config files, test globs), which a plain import graph misses; list those roots before computing reachability. A file reachable from no root is an orphan to explain, not proof of dead code.
4. **Trace both ways.** Trace forward from an entrypoint through calls and data to the exports; separately work backward from existing feature tests and narrow input/output functions (a parser's entry, a serializer, a pure transform). Follow symbol references, not matching names.
5. **Generate candidates at several sizes**: a parser or codec, a data model plus its validation, a deterministic transform, and a cohesive module or whole package. Keep singleton functions: a one-function parser can be the best donor unit, and clustering that drops singletons loses it. Treat a graph cluster as a proposal to split or merge by what the code means. A pure-looking name is a hypothesis, not evidence of purity.
6. **Classify the seam.** Say whether it already exists (a parameter, an interface, an import boundary where behavior can be swapped without editing the unit) or must be introduced (inject a dependency, narrow a type, pass config in), and name its enabling point: the place where a caller chooses the behavior.
7. **Expand closure to a fixed point** until imports, initialization, config and resources, registration, and state and effects are accounted for, with the types, schemas, assets and generated artifacts the unit needs. Mark every unresolved or dynamic edge (computed imports, reflection, registries, dependency injection): reachability is a lower bound, and an unknown edge is not an empty one.
8. **Optional co-change overlay**: files that change together with the candidate, with both files' change counts, the time window, and bot and bulk-formatting commits filtered out. Co-change is correlation, not a call, and sparse history is not independence. Runtime traces need their own authorization and record the scenarios they exercised.
9. **Finish with a bounded shortlist** with reasons: each kept candidate, and each rejected or deferred one with its reason, in the existing ledger. Never execute donor code without its own authorization; a hand-authored isolated fixture is the next evidence gate, not the graph.

Read widely but shallowly, then deeply only the shortlisted units and their closure, and say what was not read. Helpers: `inspect-python` and `inspect-js` give a static import graph; `seam-report` adds reachability, orphans and closure.

**Batch independent reads (0.3.5).** Reads that do not depend on each other, such as several files of one donor or the same check across donors, go in one turn rather than one turn each. In adopt-adapt reviews these fewer, fatter turns cut 35-76 turns to 9-14. Frankenmine has not measured this, so claim no speed-up for a run unless you measured it there.

**Large donors (0.3.5; a hypothesis, untested on fresh sources).** When a donor has more files than one pass will read, a single reader's shortlist samples it almost at random. Above a threshold you state (a file count you will not read in full), have two or three independent pickers each shortlist files from the inventory without seeing the others' lists, read the union, and record coverage beside the shortlist as "N of M files read". In one speed test three scouts picked different files and only their union found all five targets; whether this holds on new donors has not been tested.

## 2. RANK: a cut vector, not a score

Rank shortlisted candidates by a cut vector, not a score. At the donor pin, record raw, labelled metrics:
- closure files, symbols and LOC;
- external packages, standard library or third party;
- incoming and outgoing edges, by direction and edge type;
- unresolved edges and coverage (the share of closure edges that resolved);
- SCC (import cycle) membership and size;
- Ca, Ce and instability, I = Ce / (Ca + Ce);
- interface surface: the names other code imports from the unit;
- mutable globals and shared writers;
- persistence participants (files, databases, browser storage);
- side effects and initialization flags (module-level calls, I/O, environment reads, decorators, registries);
- tests that import the unit, directly or transitively.

Where it matters, add what a static graph cannot see, each with its reason: co-change, expected adapter size, update surface, and the domain, consistency, security and lifecycle criteria a structural cut misses.

Apply hard blockers first: rights, unknown material behavior, unknown state owner, untestable requirement, or a missing resource or lifecycle contract. A blocked candidate is not compared; it is fixed or deferred with its reopening evidence. For each remaining cut, list its prerequisites (a seam to introduce, a cycle to break, config to pass in) and count that work in its cost. Then make a Pareto comparison of the rest on the dimensions that matter to the chosen design: a smaller closure, less state and fewer effects win only at equal required capability. Never print a single number alone. A ratio such as internal over crossing edges, or a conductance, may sit beside the raw counts as an indicator, never instead of them: one giant component has few crossings, and a tiny pure parser can still be the better unit. Report candidate and graph coverage with the vector, and re-rank as parts are decided ([designs](designs.md#converge-as-seams-connect)).

`seam-report` prints this vector per unit, a Pareto view (which units another unit beats on every raw count) and no combined score.

## 3. STITCH: an executable lifecycle

States, in order: candidate → rights-cleared → capsule-pinned → adapter-specified → boundary-checked → parity-checked → integrated → update-ready. Each gate ends passed, blocked or not-run. Blocked or not-run at every gate is a valid, reported outcome, and a later state never hides an earlier gate that did not pass.

1. **Rights-cleared.** The route's rights hold for every unit and retained dependency ([rights by route](seams-and-bridges.md#route-decisions)). Run a licence gate before the capsule: classify each unit's licence, apply the policy, and prepare the notice the route needs. Saved scanner output is `license-scan` evidence, not a ruling.
2. **Capsule-pinned.** Freeze a pristine donor capsule: source URL, full commit, unit paths and hashes, the retained closure, each unit's LICENSE and NOTICE files, and intentional exclusions with reasons. It is a diffable initial copy, so donor internals stay recognizable until behavior is established. Beside it keep the unit's intent: the contract the product needs and a short why note, so a later rewrite can keep the intent. Record the capsule as a provenance statement: each subject (path and content digest), a predicate type, and a predicate holding the donor URL, commit, original path, licence and modification note. Each stitched file carries a header (`SPDX-License-Identifier`, `SPDX-FileCopyrightText`, `Frankenmine-Donor`, `Frankenmine-Commit`, `Frankenmine-Original-Path`, `Frankenmine-Modified`), and a pin manifest lists its hash; `provenance-lint` checks both. Keep reused or adapted code distinguishable from authored code. The vendored path is a managed snapshot and is not for hand edits: a sync owns it.
3. **Adapter-specified.** Define a recipient-owned interface: the product's port, named in the product's terms. Put a thin adapter outside the vendored path that owns conversions, errors and effects, so the donor unit stays untouched. Choose the route by the existing rules (dependency, narrow port, process or RPC, FFI or WASM, rewrite). Reconcile build and config: compiler and module settings, path aliases, environment, assets, resource paths and package metadata the unit relied on. Carry tests: bring the donor's relevant tests along, labelled as donor tests; they show donor behavior and never stand in for product requirements.
4. **Boundary-checked.** Independent acceptance tests and adapter contract tests are frozen first, before adapting, from the requirements rather than from donor behavior. Add a disconnected-adapter control: the same tests against an adapter that drops or fakes the donor call must fail, or they prove nothing; a contract test that survives a broken copy is weak, as mutation testing shows. Check the boundary rule: the stitched unit may import only the adapter and the standard library, and any other import is denied unless declared. `seam-report` with the stitched unit as `--unit` shows it: outgoing boundary edges reach only the adapter, external packages are standard library, and no edge is unresolved. Run malformed, missing, duplicate, cancel and restart cases where they apply.
5. **Parity-checked.** Donor parity only if donor execution is authorized, against the pinned capsule, listing intentional divergences apart from bugs. Otherwise parity is not-run and authored fixtures carry the requirements; never call that "equivalent".
6. **Integrated.** An integration test through the adapter exercises real product behavior, state and effects, and its receipts name the exact product bytes. A key touched by three or more parts gets its group test.
7. **Edit by symbol, not by text.** A syntax match is not symbol identity: a pattern for calls to an imported function also matches a shadowed parameter with the same spelling, and a rewrite would change it. Every stitch edit is symbol-resolved (a language-server or compiler-API tool, after install approval) or each match is verified by hand. Count wrong symbol selection as a failure. `inspect-js` reports import bindings and claims no call-site identity.
8. **Clean up temporary bridges.** List every shim, compatibility re-export, flag or dual path added to make the stitch work, each with an exit condition (the test or event after which it goes), and remove it when that condition holds. A bridge with no exit condition is permanent code and is designed as such.
9. **Update-ready.** Name an update owner and mechanism ([UPDATE](#5-update)), with no automatic merge.

## 4. JOIN: two donors through the recipient

For every interaction between donor A and donor B, record A.output → recipient canonical port → B.input; the donors never call each other directly. For each mapped item record:
- field path;
- type and range;
- units;
- null versus absent (missing, null, empty and default are four different things);
- encoding;
- enum meaning (equal labels can name different states);
- ordering;
- ID scope (two `id: string` values do not share identity because they share a type);
- time zone;
- error, retry and cancel behavior;
- ownership (who allocates, mutates and frees);
- side effects.

Write the mapping as a per-field rule table in data, keyed by the canonical field: the source field on each side, the conversion, and the merge rule when both donors supply it (A wins, B wins, merge per identifier, replace whole, omit), with an explicit precedence. List lossy, defaulted and dropped fields explicitly. An unmapped required field blocks the join, and a narrowing conversion fails loudly rather than vanishing under a mapper default. A constraint one side imposes (a unit, a range, a config flag) becomes a check on the other side. Samples are examples, not a contract. Record which donor and field each joined value came from.

One owner for state and retry: persistent state, and the retry policy for any combined effect, sit in one recipient component, because two reasonable retries can duplicate a side effect. Shared support that both donors bring (a logger, a date library, a schema) is deduplicated or isolated on purpose, never loaded twice by accident.

Tests: a pair test through the canonical port, an invalid-conversion test, and a disconnected-mapping control in which the pair test must fail when the mapping is bypassed. For example, donor A emits whole cents as an integer and donor B expects decimal currency: passing both through an unqualified `number` type-checks and is wrong by a factor of 100, so the pair test asserts the converted amount and the control passes the raw value through. Three or more participants sharing state keep the group test gate. Prefer a small handwritten adapter to a mapping framework for a five-field join.

## 5. UPDATE

Name the update owner and the mechanism: a manifest-plus-lock snapshot for a pristine selection, a configured transform for repeated adapted imports, or a subtree when history matters. A pin-bump proposal is a proposal, never an accepted update. Keep importing separate from upstream sync, and protect local edits: a sync that would overwrite a hand edit stops. On a donor bump:
- re-diff the closure and licences, and the exported surface (names and signatures) of every stitched unit; until a surface-diff helper exists, compare `seam-report` interface names and `inspect-js` node symbols at the old and new pins, and read signatures by hand;
- invalidate the reverse closure of what changed (every adapter, contract and integration test that depends on a changed unit), stopping where a recomputed unit hashes the same as before;
- re-merge local edits against an explicit base revision rather than an inferred one;
- rerun the adapter, parity, integration and negative-control tests;
- require deliberate acceptance: no automatic merge on green exit codes.

## Helper commands

All three use only the standard library, read donors as bytes and never execute them, never replace a file or write inside the skill folder, and take absolute paths.

- `inspect-js <root> --revision R --output graph.json`: a heuristic, lexer-lite JS/TS import scan, labelled `heuristic`, in `inspect-python`'s graph shape. It skips comments, strings, template bodies and regex literals but scans `${}` expressions. It finds `import … from`, `import type`, side-effect `import 'x'`, `export … from`, `require('x')`, `import x = require('x')` and `import('x')`; a template `import()` gets a glob and stays unresolved. Relative specifiers are probed with `.ts`, `.tsx`, `.d.ts`, `.js`, `.jsx`, `.mjs`, `.cjs`, `.mts`, `.cts` and `index.*`, including a TypeScript `./x.js` that names `./x.ts`. `compilerOptions.paths` in the root `tsconfig.json` is read (comments and trailing commas allowed; `extends` is not followed). Bare specifiers become external packages, and every unresolved specifier carries its reason. Nodes list top-level statements other than declarations, imports and exports, top-level `let` and `var` state, and declared symbols.
- `seam-report <graph.json> --unit <file-or-folder> [--unit …] [--entry <file> …] --output report.json` reads an `inspect-python` or `inspect-js` graph and writes, per unit, the cut vector above with its evidence: closure, external packages, direct and transitive dependents, boundary edges with imported names, SCC membership (iterative Tarjan), Ca, Ce and instability, orphan files, reachability and the shortest chain from an entry, effects, tests that import the unit, unresolved edges and coverage. Python effects come from the AST (module-level calls, I/O, environment, mutable globals, shared writers, decorators, the main guard), and a source is re-read only if its bytes still match the graph's hash; JS/TS effects come from top-level statements and a few identifiers. It adds the shortest import chain between each pair of units and the Pareto view, names the hard blockers it cannot judge, and never prints a combined score.
- `provenance-lint <stitched-dir> --manifest pins.json` checks every stitched file for the six header fields and a full 40-hex commit, a manifest entry whose hash and fields match, and every listed notice file. LICENSE, NOTICE and COPYING texts are exempt from headers, and a file that cannot hold comments (JSON, an image) carries its header in a `<file>.license` sidecar. The manifest reads `{"format": "frankenmine-pins-1", "files": [{"path", "sha256", "donor", "commit", "original_path", "license"}], "notices": [{"path", "sha256"}]}`. Consistency is not a licence ruling.

**Evidence.** Cite a saved `seam-report` output, or an `inspect-js` graph, as `static-graph` supporting evidence in the existing candidate's `seam.evidence`, exactly like an `inspect-python` graph; its `revision` must equal the donor's. Every count in it traces to a graph node or edge. It supports a source citation and never replaces one.

## Optional tools

Each needs the user's install approval, per run. Before asking, say what the tool runs, writes, uploads or hooks into (install scripts, telemetry, CI, agent files), from its documentation and open issues. None is bundled; the standard-library helpers stay the default.
- dependency-cruiser: a rule-checked JS/TS module graph (reachable, orphan, circular, instability) with a full resolver.
- ts-morph: compiler-API symbols and references, for symbol-resolved edits.
- Knip: framework-aware entrypoints and unused files, exports and dependencies.
- Artie-Lens: import-graph clusters as candidate units; split or merge each by meaning, and keep the singletons it drops.
- Code Maat: co-change and coupling from git history (GPL-3.0: run it, copy nothing).
- ast-grep and jscodeshift: structural search and codemods; verify each match's symbol.
- vendir: declarative pristine snapshots with a lock file.
- Copybara: repeatable transformed imports.
- quicktype: models and serializers from a schema across languages; units, IDs and null semantics stay authored.
- Pact: consumer-driven contract files when a boundary is HTTP or messages.
- By need only: Backthread's extractor (framework and config contributions without installing the analyzed repo's dependencies; its graph is file-level and best-effort); GitNexus, idea-only because of its PolyForm Noncommercial licence; WAC and jco only when a WASM component boundary is justified by the chosen donors.
- Deferred: a persistent graph server and automatic adapter generation, until a run shows that cross-file exploration or adapter writing is the bottleneck.

## Evaluate the playbook

A plan only: run nothing external until the user authorizes the donors and any installs. Use the same pinned JS/TS fixture donors in every arm:
- a pure parser;
- a React feature with CSS and assets;
- a stateful registry;
- a static-analysis-hostile case with barrels, path aliases and dynamic loading;
- a second donor with a similar-looking but semantically mismatched contract, such as cents against decimal currency;
- then an upstream change to one donor.

Compare three arms: (a) the manual 0.3 method; (b) this playbook plus the optional tools; (c) this playbook plus a FeatureGraft-style lifecycle (pinned capsule, frozen checks, isolated adaptation, update diff). Freeze independent requirements and holdout cases first. Measure missing support, wrong symbol selection, state and effect misses, adapter correctness, original-tree integrity, update preservation, outcome, minutes, cost and maintenance, and compare each arm with a minimal fresh build and the strongest existing tool. Windows success is required. Check each arm's contract tests against broken copies; a test that survives one counts against its arm.

## Sources

Every mechanism here was reimplemented from the idea; no code or text was copied. Public source pins are listed below (short SHAs from tag pages; full SHAs still owed). Private research fingerprints omitted. Licences are listed for attribution, not as reuse clearance.
- **FIND:** idea from Knip (framework-aware entrypoints) and dependency-cruiser v18.7.2 (f51bc48, MIT) reachable and orphan rules; idea from grimp v3.19 (b0d6ff4, BSD-2-Clause) upstream and downstream sets and pydeps v3.0.9 (caed555, BSD-2-Clause) distance from a target; idea from Artie-Lens (MIT) candidate clusters, without dropping singletons; idea from Code Maat co-change with its filtering rules; idea from Feathers' seam and enabling point (Working Effectively with Legacy Code, 2004, through secondary summaries; no text taken) and from finding-seams (chloebrett/slay, MIT) for introducing a seam; idea from the LEGO code-primitives paper (arXiv 2610.09079) for graph candidates refined by meaning; idea from Rune graft (MIT) and Repomix for separating wide reading from narrow, budgeted reading.
- **RANK:** idea from dependency-cruiser's instability and madge v8.0.0 (456057b, MIT) cycle reports, with Tarjan SCC in place of an approximate cycle path; idea from grimp's shortest chain; idea from Artie-Lens's internal/(crossing + 1) ratio and graph conductance, as indicators only; idea from Service Cutter (Apache-2.0, unmaintained) criteria with explained weights; idea from the SPADE repository intelligence graph (arXiv 2601.10112) that every edge cites its evidence; the Mikado Method (Brolund and Ellnestam, 2014; no text taken) for recording prerequisites before a cut.
- **STITCH:** idea from FeatureGraft ed090a8fdce55992578ebb6056c595277df4d809 (MIT) capsules, frozen checks and stale-verification detection; idea from LiteCode transplant-code (MIT) for the diffable copy, build and config reconciliation, carried tests and cleanup; idea from Vibe Taker's portable intent (contract and why note); idea from REUSE 3.3 headers and the in-toto Statement v1 and SLSA provenance shape (subject, digest, predicate); idea from ORT's analyze, evaluate and notice pipeline; idea from vendir v0.46.3 (43e80d1, Apache-2.0) that a managed directory is not for hand edits; idea from import-linter v2.16 (1fecad4, BSD-2-Clause), tach v0.35.3 (bc92d71, MIT) and Nx tag constraints (deny by default) for the boundary rule; idea from μScalpel for keeping donor, host and acceptance suites apart; idea from the Adaptive Project Internalizer that a temporary bridge needs an exit condition; idea from Stryker mutation testing for the broken-copy check; a source-inspection ast-grep observation (a shadowed parameter matched) for the symbol rule; Fowler's strangler fig (2024; no text taken) for switching traffic through the adapter and retiring the old path.
- **JOIN:** idea from Pact (specification MIT) consumer-needs fixtures; idea from MapStruct and quicktype for explicit field maps that fail on unmapped fields; idea from ocds-merge (BSD-3-Clause) per-field merge rules with precedence; idea from LEGO constraint propagation across a join; idea from Foundry's shared-organ deduplication and CodeCarbonCopy representation alignment; idea from database provenance (which source produced each joined value).
- **UPDATE:** idea from Copybara (Apache-2.0), git subtree and the Renovate custom manager (proposals, never automatic acceptance); idea from MINE for keeping import apart from sync and protecting local edits; idea from oasdiff v1.36.0 (cc2d863) for an exported-surface diff; idea from Bazel Skyframe invalidation with change pruning and Turborepo input hashing; idea from an agent note on openfilm (MIT) for an explicit three-way merge base.
- **Helpers:** idea from es-module-lexer 3.0.4 (1c17334, MIT) for a comment-, string- and template-aware import lexer with template globs; iterative Tarjan and breadth-first shortest chains are textbook algorithms.
