# Efficient runs with unchanged evidence standards

Use this flow for multi-artifact or multi-recipient reviews. Retain every artifact, recipient, decisive source trace and experiment opportunity.

## Fast bounded route

About 12 turns (not a cap), batching independent calls ([batches](fast-batch-workflow.md)).
1. Map first ([trees and forest](trees-and-forest.md)), one parallel turn: SKILL.md, [ledger template](bounded-ledger-template.md), pinned tree with sizes, README, associated-artifact list (links, owner's repositories), wikis by web fetch, not shell. Authenticated API clients preferred.
2. Use [automatic reads](fast-batch-workflow.md#automatic-reads) plus chosen pinned files, numbered together, including each promising artifact’s README and tree. Disclose unread artifacts.
3. Screen recipients' needs (index entries: leads, reused while HEAD SHA, dirty status and rules/plan files match) against every mechanism, CLAIMED ones too, and search donor paths for those needs, naming terms. Write candidate pairs' refutation targets, then list every seam and donor file behind each match, with ranges, and read them in one call per recipient, never one file per turn (unreadable: pair INCONCLUSIVE, §8). Every mechanism ends in a pair or one-line no-need note naming needs compared; pairs end READY (no_link: DISCARD, value 0, reasoned) or §0.5 state.
4. Never narrow. Before no_link or a real gap below value 2, search the user's plans, deferred and done too, and recipient rules and docs, naming where; a plan or rule naming the input is a stated need (§4). A read-only `python -B` stdin probe of recipient code, never donor, can lift that gap to TESTED.

## Acquire once, assess separately

Keep concurrency bounded (normally four, or a provider's lower limit) within rate limits. Dependent redirects, identity resolution and new links enter the next wave. A wave is not a shortlist or stopping budget. Optional read-only plan:

```text
python -B "<skill-directory>/scripts/acquisition.py" RUN/run.json --jobs 4
```

The plan proposes tasks and preserves the source/recipient matrix; it retrieves nothing and certifies no read. Mark `source.visibility` public/private/unknown from established identity/access evidence; unknown identity gets confirmation before hosted checks. Record actual provider-page reads with `intake.artifacts[].coverage.deepwiki`/`codewiki` rows citing full-text captures for replanning; complete coverage of a public repository requires both checks ([completion](completion.md)).

Fetch each confirmed canonical artifact/version once. Share its pinned captures and source-built map across recipients; retain all parent edges, aliases and source IDs. Inspect existing unread captures; never refetch automatically. Each registered subject needs its own evidence; identical stored bytes may be shared, never another recipient's claims.

Changed revisions, scopes, unresolved identities and different media/coverage need their own work. A failed method may prevent an immediate identical retry, but never suppress another retrieval method or future changed conditions. Finish structured runs once with `finalize`.
