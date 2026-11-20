# xSyncrAI-042 — Implement summary and evaluation read APIs

| Field | Value |
| --- | --- |
| Status | Done — approved scope reviewed and archived |
| Owner | Unassigned |
| Dependencies | [019](xSyncrAI-019.md): Done; [036](xSyncrAI-036.md): In Review with recorded technical readiness; [039](xSyncrAI-039.md): Done |
| OpenSpec change | [implement-summary-evaluation-read-apis](../openspec/changes/archive/2026-11-20-implement-summary-evaluation-read-apis/proposal.md) |

## Objective and confirmed scope

Plan [042 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-042--implement-summary-and-evaluation-read-apis). On November 20, 2026 the user accepted operational organization/batch summaries, canonical current-state counts, queue-compatible attention counts and exact review invoice amounts by currency, with a separate explicit evaluation-unavailability representation. Measured-result publication and held-out execution remain deferred; this plan does not claim complete measured-evaluation delivery. Delivered [050](xSyncrAI-050.md) supplies accepted outcomes for the connected demo. No blocking product question remains for this slice.

The [requirements](../openspec/changes/archive/2026-11-20-implement-summary-evaluation-read-apis/specs/reconciliation-summary/spec.md), [design](../openspec/changes/archive/2026-11-20-implement-summary-evaluation-read-apis/design.md) and [implementation checklist](../openspec/changes/archive/2026-11-20-implement-summary-evaluation-read-apis/tasks.md) own details. Experience references: [Overview and Evaluation mock](../mocks/index.html) and [walkthrough](../mocks/README.md). 053 must distinguish total cases from completed processing and display invoice value under review rather than discrepancy value. No frontend implementation is included here.

## Planning verification — November 20, 2026

At proposal completion, all four artifacts and strict validation/backlog/link checks passed; runtime verification was pending. The user then explicitly requested apply. Backlog acceptance and dependencies remain unchanged.

## Delivery and verification — November 20, 2026

Delivered authorized organization/batch summaries with independent processing/freshness/outcome groups, canonical queue-compatible attention counts and exact review invoice amounts by currency with missingness coverage. Batch evaluation reports explicit unavailable metrics and null dataset/run attribution without label access. [API usage, limits and 053 handoff](../backend/SUMMARY.md) own operational details. HTTP candidate **9.2.1** and independently pinned consumers were presented for review; 9.2.0 is preserved with an empty-batch example-scope correction in its replacement.

Verified on synthetic/harness-owned targets:

- Backend `make check POETRY=.venv/bin/poetry`: format/lint, **514 passed, 10 platform-specific skips**, local application contracts. Focused summary/case/release tests: **49 passed**. The initial sandboxed full run could not bind scanner test sockets; the authorized rerun passed.
- Workflow `make check POETRY=.venv/bin/poetry`: format/lint, **616 passed**, independent contract exporter and examples. Frontend Node 24 `npm run check`: typecheck/lint, **174 passed** plus contract checks; the updated independent summary-example checks pass all **3** consumer tests.
- `backend/.venv/bin/python -m database.verify_summary`: real owner/reviewer/viewer access, revoked/foreign/missing denial, batch scoping/empty batches, all queue types and full traversal parity, shared-check/case deduplication, request-more/retry denominators, exact mixed/missing-currency totals, failed unchanged rerun, stale/rejected precedence, concurrent immutable correction snapshot consistency, unchanged business-row fingerprints and runtime label-schema denial passed. The 1,000-case Aggregate plan executed in **11.2 ms**, approximately **0.03 s** wall time on the disposable local target; this is bounded fixture evidence, not a production benchmark.
- `backend/.venv/bin/python -m database.verify_cases`: full persistent case-read regression passed after extracting the shared type predicate.
- `backend/.venv/bin/python -m database.verify_business_pipeline`: real 038 publication/039 hydration/durable 046–049 execution/independent application promotion passed, including added summary/queue parity after imported outcomes and concurrent security/policy fencing. Existing stored-result, lease, rejection, correction and retry recovery checks also passed.

Final candidate 9.2.1 aggregate checks, both independent consumer checks and focused release/summary tests passed. Strict OpenSpec validation, generated-backlog consistency, 153 scoped Markdown targets/anchors, artifact containment, exact-story backlog isolation and whitespace checks passed. All 14 implementation tasks are complete. Earlier verifier runs exposed synthetic fixture identity/immutability/domain constraints and a processing-state/issue SQL alias collision; corrected final runs passed. No production data or retained database was used, migrated or reset.

## Review handoff and limits

The approved operational-summary/evaluation-unavailability slice is ready for review. Measured-result publication, held-out execution and evaluation UI remain deferred; no measured quality or complete evaluation delivery is claimed. Story 053 still owns Overview appearance and browser integration. Its handoff distinguishes total cases from completed processing, invoice values from discrepancy values, overlapping categories and the two supported review-status queue filters. Ten Linux-only backend checks remain platform-skipped; no model credentials or live providers were used.

The delivery handoff requested review; the closeout below records the subsequently authorized sync/archive. No commit or push occurred. No dependent story or prerequisite review state changed.


## Specification sync — November 20, 2026

Under the explicit sync/archive request, created the maintained [reconciliation-summary specification](../openspec/specs/reconciliation-summary/spec.md) from all 11 added requirements, preserving the authored Purpose and every scenario. No existing capability was modified. Content comparison confirms no remaining delta differences. The sync checkpoint leaves the change active and status In Review; archival follows under the same authorization. Runtime verification remains the delivery evidence above.


## Review and archive — November 20, 2026

The user explicitly requested sync and archive after the verified implementation handoff. Accepted and closed the approved operational-summary/evaluation-unavailability scope as Done; backlog acceptance and dependencies are unchanged. Measured evaluation, publication and the 053 Overview UI remain outside this approved slice.

Synced all 11 requirements to the maintained capability and verified the Purpose and every requirement/scenario against the delta before archival. Strict validation of the new specification and change passed; all 34 maintained specifications pass normal validation with the pre-existing unrelated workspace-navigation length warning. Archived [implement-summary-evaluation-read-apis](../openspec/changes/archive/2026-11-20-implement-summary-evaluation-read-apis/proposal.md) with all four artifacts and 14/14 tracked tasks complete; retained metadata, implementation evidence and historical contract candidates. The archive command skipped repeat spec updates because the separate sync was already verified.

Refreshed archive-relative links and current task/documentation references. Final checks passed: 193 scoped local links/anchors, archive metadata and 14 task markers, exact Purpose/scenario preservation, absence from the active-change inventory, exact-story backlog isolation, generated-backlog consistency and whitespace. Runtime suites were not rerun for this specification/documentation-only closeout; passing apply evidence and platform limitations remain above. No retained database deployment, commit or push occurred.
