# Structured review completion

Use this with [the records contract](records.md) and [the coverage gates](gates.md). Answer quick questions and bounded manual calls within their write limits. For a batch, use [the batch workflow](fast-batch-workflow.md). When no run directory is authorized, report PARTIAL and the missing work. A hook never grants permission to write.

## Capture before deciding

For a repository root, declare kind repo and visibility public or private. Justify private visibility on public hosts with a specific visibility_note. Keep unknown or private identities off hosted services. Resolve conflicting locators before claiming full coverage. Preserve the original input queue and all recipient pairs.

Follow [trees and forest](trees-and-forest.md). For each public repository, add both deepwiki and codewiki to the intake artifact coverage. Each read needs state read, surface full-text or selected-source, a note and read evidence IDs. Use actual HTTPS provider origins for the target, such as deepwiki.com/owner/repo and codewiki.google/github.com/owner/repo. Preserve page contents separately from source evidence. Do not request new indexing. For a missed page, capture the actual failure, use that exact URL as evidence origin and record an attempt with method deepwiki or codewiki, url, outcome not-found, error or stub, evidence and note. Capture an observable failure such as HTTP 404, a timeout or an indexing stub. If the failure cannot be identified from the saved response, keep the check open. Record fallback attempts. No metadata-only reads or borrowed receipts.

On every READY decision including DISCARD, give each salvage area its own observation in note, reason for the result, and source evidence IDs with a specific read_scope (file and lines or section). The same location may support different observations. Inspect incidental strengths as well as targeted needs. Whole-tool restrictions never end the search through accessible material. An inaccessible source stays BLOCKED with its reason and next access step. Preserve source and rights limits. Old records lacking reasons need an explicit review before certification.

## Finish

Use a new report path. Reserve finalize-receipt.json for the checker. Add --complete and the --session-id from the host reminder when certifying an armed request. The checker binds the active request and turn automatically. A partial finalize records missing work but never certifies completion. Keep the report, intake, inputs, captures and immutable run together. After any change, reassess and publish to a new report.

Stop rechecks the saved contract, live inputs, source coverage and rendered bytes. On exhaustion after two reminders, put PARTIAL first and list remaining checks. The hook records status and gaps at the local path in the reminder even if the host suppresses notices. A cancelled turn is never blocked. A host may skip or disable hooks. Neither a receipt nor a host message certifies semantic accuracy. These checks detect accounting errors and stale work, not deliberate fabrication by a writer controlling all the local files.
