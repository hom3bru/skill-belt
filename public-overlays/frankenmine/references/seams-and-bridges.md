# Seams, closure and representation bridges

A seam is qualified only once its contract can be stated independently of the donor's folder layout.

**Views to collect:**
- syntax and type;
- import and call;
- control and data flow;
- build and config;
- persistence and state;
- test and workflow;
- runtime and co-change, when authorized.

Label each edge static, observed or inferred, and record its revision, the tool and version, and any missing edges. Link the seam to its evidence (`seam.evidence`). An `inspect-python` or `inspect-js` graph, or a `seam-report` cut vector, can support a source citation but cannot replace it. The method for finding, ranking, stitching, joining and updating seams is the [seam playbook](seam-playbook.md).

**Inventory for each seam:**
- exports and consumers;
- closure dependencies;
- initialization order and registries;
- resources, callbacks and lifetime;
- shared state and transactions;
- concurrency, cancellation and retry;
- errors;
- serialization;
- security principal;
- permissions and effects;
- fixtures;
- per-part rights.

Keep alternative seam locations and their raw tradeoffs. A low graph cut is only a hint.

## Route decisions

No product shape is the default; [designs](designs.md) compares 2-3. Within the chosen product shape, prefer in-process routes. Add a process, service, database or orchestration layer only for evidenced isolation, runtime or scaling needs.

| Route | When useful | Required extra contract |
| --- | --- | --- |
| dependency | Runtime and obligations fit the unchanged unit | Version, API, closure, update strategy |
| narrow-port | Small semantic core and a tractable closure | Per-part notices, semantic deltas, parity oracle |
| ffi | Native core with a justified in-process boundary | ABI/layout, ownership, threading, unwind and callbacks |
| process | Runtime isolation justifies the protocol overhead | Version rejection, identity, serialization, restart and backpressure (checked) |
| rpc | A remote boundary is justified | Process terms plus auth, deadlines, duplicates/reordering and side effects (checked) |
| wasm | Toolchain, platform and host capabilities fit | Bindings, resources, host grants, conversion and budgets |
| reimplementation | Behavior is understood and the rights route fits | `basis`: code (rewritten from the source) or idea; independent requirements and oracles; intentional deviations |
| pattern-only | A schema, test or operating lesson carries the gain | Provenance, adaptation assumptions, falsifier; no deltas. The seam is `seam.evidence` plus `seam.adaptation`; other dimensions are optional |
| defer | Unknown semantics, rights or cost dominate | Exact blocker and reopening evidence |

The helper enforces the process and rpc protocol rows and, for every route, the rights that route needs. Review alone checks the other extra contracts.

**Rights by route.** Dependency, narrow-port, ffi, process, rpc, wasm and reimplementation from code keep donor code in the product: they need rights route licensed-reuse or permission, and source-available or proprietary code needs permission. Idea-only rights allow only pattern-only or reimplementation from the idea. On a code-keeping route, list each retained dependency as `{name, pin, category, disposition}` (retain, replace, bridge, exclude or unresolved), or write `none: <reason>`. A licence scanner's saved output (ScanCode, ORT, Syft) can be cited as `license-scan` evidence; it is detection, not a legal ruling.

**Lawful code kept as an idea.** The pattern-only row is the lightest contract, not the default. Under licensed-reuse or permission rights, a pattern-only or idea route needs a concrete reason for stitching no donor code: an incompatibility (semantics, closure, runtime, cost or maintenance), no open need for it, or another part already covering it. A source need not contribute any part. Domain or purpose mismatch alone is refused, and so is a label for what the source is or does ("X is a browser test framework") without file:line evidence of the mismatch ([stereotype labels](contracts.md#stereotype-labels-035)). A code seam qualified in an earlier revision stays in the [seam ledger](contracts.md#seam-ledger-024).

**Donors that talk to agents.** A skill, hook, MCP server, plugin or agent-config donor is screened for instructions aimed at the agent before any part of it is reused, following adopt-adapt's donor-risk audit; record the result as the donor's `risks` ([donor risks](contracts.md#donor-risks-035)). A present risk rules out the dependency route.

## Licence salvage

Restrictive or missing licences never silently drop salvage. A candidate rejected or deferred for licence alone must carry a companion idea-only reimplementation part or an explicit independent implementation plan with its own acceptance and negative-control tests, or name a patent, terms, trademark or hard-line blocker and the affected unit. A pattern-only lesson alone does not satisfy this rule; a pattern-only route must explicitly plan the independent implementation. Report **build our own** versus **reuse** plainly.

Independent reimplementation means no copied code, text, weights or assets, including translations or re-typed material. Derive requirements and write our own tests independently of donor behavior. Reading code is not clean-room separation: an agent exposed to source must report that exposure and must not call itself clean-room. If actual clean-room separation is required, use an unexposed implementer and a reviewed, lawful behavior specification; otherwise describe the work as independent reimplementation with source exposure.

Copyright restrictions on copying do not automatically prohibit learning an idea, and do not clear patents, access or use terms, trademarks, confidentiality or the user's hard lines. Record the specific restriction and reopening evidence when those prevent a build-own route. Do not invent a blocker to avoid evaluating salvage. This is an option to evaluate, not automatic permission to implement or select it. Selected reuse retains every existing per-unit rights, dependency, evidence and permission check; code-derived reimplementation still requires code-reuse rights.

Full and lite accounting, including the optional typed field and exclusion table, is specified in [record contracts](contracts.md#licence-salvage-023). Validators check declarations, references and files; they cannot certify legal clearance, independent authorship, truthful exposure declarations or clean-room separation.

## Semantic deltas

A delta is required when a reuse route moves behavior across a language boundary.

Cover all 13 dimensions:
- integer overflow and float;
- null, missing and defaults;
- Unicode and regex;
- equality and order;
- time, zones and units;
- errors;
- async and cancellation;
- ownership;
- memory and threads;
- persistence and transactions;
- ABI and layout;
- serialization;
- initialization.

Each delta states donor semantics, target semantics, its status (same, mapped, not-applicable or unknown), the conversion, a test and the reason. A not-applicable delta needs only its reason, written `n/a: <reason>`.

Prefer a reasoned not-applicable entry over fictional coverage, but check before dismissing a dimension. JavaScript `BigInt("")` is `0n` and Python `int("٣")` is 3: both are string-parsing deltas in an "arithmetic" unit. Same-language seams still need behavioral contracts.

**Process and RPC contracts** also cover:
- authentication;
- version negotiation and rejection;
- idempotency;
- reordered and duplicate messages;
- backpressure;
- shutdown and restart identity;
- performance.

Cancellation does not imply rollback.

## Implemented capability matrix

| Capability | Status |
| --- | --- |
| Manual source-led discovery and new-product synthesis | Skill workflow; not agent-qualified |
| JSON contract/reference/rights/ownership checking | Implemented standard-library helper, including rights by route, retained dependencies and receipt-to-artifact hashes |
| Lite dossier checking | `check-lite`: pins, hashes, options, coverage, rights by route, oracle independence, review report; escalates to the full tier for cross-language code reuse, process/rpc, shared state across three parts or more than three donors; no deltas or protocols |
| Authoring aids | `stamp` (missing hashes into a new record or lite dossier), `scaffold` and `scaffold-lite` (blocking stubs), `review-packet` |
| Licence scanning | Not bundled; saved scanner output is accepted as `license-scan` evidence |
| Python AST import/call inventory | Static inventory with imported names; no import or execution; citable as `static-graph` |
| JS/TS import graph | `inspect-js`: heuristic lexer-lite scan of imports, re-exports, `require` and `import()`, with relative and tsconfig `paths` resolution and reasons for every unresolved specifier; no types, call sites or symbol identity; citable as `static-graph` |
| Seam cut vectors | `seam-report`: closure, dependents, boundary names, SCC, Ca/Ce, effects, reachability and test reach per unit, a Pareto view and no combined score; citable as `static-graph` |
| Stitched-file provenance | `provenance-lint`: SPDX and donor-pin headers checked against a pin manifest with hashes; not a licence ruling |
| Discovery, staged edits and impact comparison | `discover`, `discover-batch`, `show-discovery`, `stage-edit`, `stage-symbol`, `extract-unit`, `impact-plan`, `impact` and `audit-reads`; see [fit](fit.md), [batch discovery](batch.md) and [composition](composition.md) |
| Complete Python closure or semantic slicing | Unavailable; inspect unresolved behavior manually |
| TS/JS types and symbol resolution | Manual, or an optional tool after install approval ([seam playbook](seam-playbook.md#optional-tools)) |
| Joern/CodeQL/tree-sitter/co-change adapters | Future candidates; not installed |
| Automatic translation, FFI/WASM generation | Unavailable |
| Runtime/semantic equivalence verification | Requires a user-authorized independent harness |

Keep unknown language support visible. An adapter that parses syntax has not qualified semantics.
