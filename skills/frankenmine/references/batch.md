# Shared donor discovery

Use the same [seam](seam-playbook.md), [evidence](fit.md) and [impact](composition.md) gates across every route. Keep Answer and Lite proportionate. A batch is optional and does not grant file access, execution or installation permission. Use only the named output area. A single request may still use discover.

## One snapshot, separate questions

Inventory a pinned Python or JS/TS root once. Confirm its revision and local modifications. Use the following commands after `python -B <skill>/scripts/frankenmine.py` with absolute paths.

```text
discover-batch graph.json --need "restore checkpoints" --need "reject malformed data"
discover-batch graph.json --need "restore checkpoints" --need "reject malformed data" --report --output results.json
show-discovery results.json --sha256 DIGEST --need "restore checkpoints"
show-discovery results.json --sha256 DIGEST --unit src/parser.py
```

Choose the first command for a quick shortlist or the second when detailed comparisons will be needed. Do not run both routinely. With --output keep the returned SHA-256 separately. Use it in place of DIGEST. The result is a local snapshot. The digest detects changed bytes, not fabricated evidence, source freshness or trustworthiness.

Each batch accepts 1–32 distinct needs, with --limit 1–24 per independent pass per need, default 6. The static mechanism pass is independent of the stated needs. Each need keeps its own direct ranking, paths, Pareto comparison and uncertainties. Multiple needs share one graph resolution, boundary details and cut computation. No helper launches agents. Work serially across donors by default. If resources permit overlapping independent reads, use at most two concurrent reads and drop to one under pressure. Never widen concurrency to recover a slow or failing operation.

Start with the summary. Check every unmatched need and review independent leads even if no query picked them. Read the relevant unit or need view before a consequential decision. A light batch omits cut calculations. A unit view needs --report. Saved batches use the helper's 8 MiB limit. Split large sets of questions and account for all splits. Do not silently drop a candidate or shorten a required source range.

## Review where the decision could change

Inspect priority entries first. Follow both the normal caller and a failure path. Challenge the strongest rejected alternative and each proposed component whose removal might change the winner. Check shared state, unsupported absence claims, stale assumptions, missing tests, hidden setup and negative controls. Keep the independent review required by the chosen record tier. An empty priority list is not approval.

For changed code, rebuild the inventory from the new snapshot and add `--previous OLD.json --previous-sha256 OLD_DIGEST` to a detailed batch. Review changed needs, dropped selections and the listed files. The comparison examines dependency closures and transitive callers on both sides, including test callers. Analyzer, root or configuration differences, omissions and unresolved edges broaden review. It cannot see untracked runtime state, intent, rights or configuration outside the inventory. Recheck those separately. A prior batch never supplies proof for a changed pin.

Reuse matching read receipts only through [the existing read audit](fit.md). Revalidate snapshot bytes and revisions. Reread missing positions, stop on no progress and withhold claims on gaps. Share observations between designs only when the corresponding assumptions still hold. Never share the verdict automatically.

## Spend the interaction budget deliberately

Use [impact-plan](composition.md) with repeated `--pair A B` options for risky joins such as two retry owners or overlapping caches. A requested pair reserves its joint run and the run with both removed. Together with the mandatory runs these expose the interaction with no other parts and with all other parts. If those are the same background, it counts only once. For example, six parts need 14 mandatory subsets and 16 with one priority pair. Insufficient budget fails explicitly. External alternatives, repetitions and controls remain additional.

With sufficient budget the plan remains exhaustive. Otherwise any remaining budget funds complete addition orders. Report the observed context count, missing comparisons and reversal cases. Follow up on unexpected losses with new paired measurements. Keep the original sample and distinguish exploratory follow-up from the frozen comparison.

## Follow unresolved observations across snapshots

Exit zero means discovery ran. Inspect evidence_status and gaps separately. The summary records stale or unreadable Python source even outside the shortlist, unresolved edges, inventory omissions, unsupported configuration and unmatched needs. A JS/TS graph describes its saved inventory. Rebuild it to check current source. No detected gaps does not certify completeness.

A gap ID covers the source root, adapter, category and observed detail. The graph digest identifies the observation. Compare recurring and no_longer_observed with the previous batch. A renamed path, changed reason or a narrower question can remove an ID. Require independent evidence before closing it. Older batches lack this history and trigger broad review. Keep the summary with any expanded single-need report.
