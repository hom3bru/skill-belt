# Editing and assessing a composition

Read [fit and impact](fit.md), [the seam playbook](seam-playbook.md) and [verification](verification.md) for the underlying gates. The commands below follow `python -B <skill>/scripts/frankenmine.py`. Use absolute paths and fresh outputs in the authorized area. No helper grants reuse rights or permission to run donor code. The procedures also apply to a small comparison made in the reply, with no files.

## Before editing

Trace the normal caller, the actual state change, the error and retry paths, then the tests. Compare candidate cuts with `discover --report`. Name the expected benefit of each part and a concrete edit that disconnects it while leaving the rest intact. Freeze an independent product test and a negative control. A callable helper can be dead in the real product.

### Review the import closure

1. Inventory an immutable source root with inspect-python or inspect-js. Hash the saved graph bytes using SHA-256. Record the actual revision separately.
2. Run `extract-unit ROOT graph.json --sha256 HASH --unit pkg/entry.py`. Repeat --unit for other files or directories. The helper regenerates the inventory from the explicit root, checks it against the frozen graph and follows internal imports, cycles and Python package initializers. Compare incoming callers, external packages, activation effects and exclusions with the intended interface.
3. Unknown local edges, unresolved assets, unreadable files, inherited TypeScript configuration and unexpected omissions block output. Resolve them first. Ordinary dependency and cache folders remain excluded. Check dynamic dispatch, plugin registries, implicit resources, build targets, path aliases, external libraries, notices and tests manually. Bare external imports can mask a missing local mapping. Neither a complete runtime nor a standalone build is implied.
4. After the rights and output checks, append `--output review.zip` to stage the source tree and manifest. Limits are 2,048 files and 32 MiB of source. Unchanged input yields the same bytes on the same toolchain. The archive contains whole files, including comments and unrelated declarations. Review before any disclosure. It does not package external dependencies or install anything.

### Stage a named edit

Run `stage-symbol module.py change.json --output staged.py` on an authorized product copy. The spec uses the source file digest. For example, given a top-level function named adapt with parameter value, use

```json
{"sha256":"<file digest>","symbol":"adapt","contract":"Trim incoming text before decoding","replacement":"def adapt(value):\n    return decode(value.strip())"}
```

Use a complete named function declaration with the same signature and export modifiers. Preserve comments inside the replaced region yourself. Python is compiled without execution. JS/TS uses structural token checks only. It requires an isolated named function with a simple braced body. Run the real project parser, type checker and tests before applying. Use a language-aware editor for classes, overloaded functions, generics, decorators and complex syntax.

For a Python module function rename, replace the replacement field with `"rename":"decode_input"`. Module references, recursion and unshadowed calls in simple functions move together. Local parameters stay local. Ambiguous bindings and recognizable dynamic references require manual review. Check indirect consumers, strings, module exports, serialized names and imports in other files. Neither operation changes other files. Review every diff. Use the [anchored editor](fit.md) for a coordinated adapter patch when suitable.

After staging, re-inventory the changed files. Compare closure, callers, state owners and effects. Exercise the same boundary cases on the original and new path, then disconnect the adapter and verify that the product oracle fails. Restore the working adapter and confirm recovery. Roll back the whole set on a failed gate. Reconsider a changed upstream symbol on the new revision even if its name stayed the same.

## Does the combination earn its cost?

Freeze a subset budget, ordering seed, repeated workload IDs, external alternatives, primary outcome, guardrails and uncertainty rule before measuring. Run `impact-plan --part A --part B --part C --budget 8 --seed 42`. Each subset means exactly those parts enabled with the same supporting harness. Measure the empty harness, components alone, full build and every single removal. Existing and minimal fresh alternatives are additional runs. The budget counts unique subsets, excluding external alternatives, cases, repeats and controls.

- With enough budget the planner requests every combination. With less it reserves the mandatory comparisons, then samples complete addition orders with a fixed seed. Repeated orders share observations. A partial plan may have no complete order.
- Use the [paired measurements format](fit.md). For each metric add a `coalitions` list only for extra subsets, for example `[{"parts":["A","B"],"values":{"first":5,"second":7}}]` for a four-part product. Do not repeat mandatory subsets. Put sampled `orders` at the top level of the measurement file. Preserve the plan and raw observations. Use the exact same case IDs everywhere. Never replace a missing measurement with zero.
- If a part cannot run alone, evaluate a meaningful group or a contract-preserving substitute and describe the resulting question. Do not claim independent attribution for an unmeasurable combination. A constrained set of valid orders describes only those contexts.
- Run `impact measurements.json`. With all subsets, exact Shapley contributions average each part's change over all addition orders. With supplied orders the result is the average over those orders only. A biased order list can bias attribution. Without enough observations the helper withholds that allocation. Preserve negative values. Contributions sum to full minus empty, oriented so positive improves. They do not measure advantage over the best existing solution.
- On additive scales pair effects compare the gain from adding A with B present against the gain from adding A with B absent, holding the background fixed. A positive difference suggests complementarity, a negative one suggests overlap or interference. Inspect the weakest and strongest backgrounds, coverage and named cases where the sign reverses. Contexts receive equal weight for the pair summary. This descriptive contrast is separate from Shapley allocation. Examine worst cases and measurement noise before interpreting a sign.
- For example, if A and B together add six extra correct outcomes without C and lose six with C, their average interaction is zero. Investigate the shared interface with C before recommending all three. Try removing or replacing C, then recheck the strongest external option on the same workload.

The planner supports up to 32 parts and 1,024 subsets. Exact enumeration fits up to ten parts. Split large workloads into bounded paired blocks. The analysis limits work for imported records and omits pair contrasts on nonadditive scales. No outcome is a statistical guarantee. Report unmeasured results, blocked cases and unresolved tradeoffs explicitly.
