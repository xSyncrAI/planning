# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/reconciliation-summary/spec.md) for behavior. Existing `backend/src/apis/cases.py`, `case_inspection.py` and `case_models.py` provide organization-scoped reads and the state/filter vocabulary. `OwnerRouter` supplies current owner/reviewer/viewer authorization and `read_snapshot=True` transactions. `app.business_current` now fences accepted results against current evidence/security/policy context. 050's imported outcomes are available; queue status and current freshness must not be approximated from processing alone.

`database/evaluation_store.py` only registers sealed datasets and labels under evaluator authority. Runtime roles cannot read that schema. No measured-result publication store or API exists. The user approved operational summaries and explicit evaluation unavailability on November 20, 2026; do not inspect held-out content during implementation or testing.

Dependencies: 019 and 039 are Done; 036 is In Review with recorded technical readiness. 050 is Done and supplies connected outcomes. Planning does not waive remaining prerequisite review obligations. The current combined HTTP candidate is 9.1.0; implementation must inspect the then-current candidate before selecting the next additive release.

## Goals / Non-Goals

**Goals:** Compute a coherent projection from existing application records, keep response size independent of case volume, and give 053 enough information to label totals accurately and navigate to queue filters.

**Non-Goals:** Frontend pages, reviewer mutations, workflow changes, label joins, evaluation execution/publication, new runtime credentials, caches/materialized counters and automatic migration. No schema change is expected. A future publication design must define authorized aggregate ingestion, immutable dataset/run/path/stage attribution and applicable denominators before serving measured values; this placeholder is not a publication interface.

## Decisions

### D1. Three read routes using existing authority

Add a summary router under `/api/v1/organizations/{organization_id}`:

| Route | Scope |
| --- | --- |
| `GET /summary?batch_id=<uuid>` | All authorized organization batches/cases, optionally restricted to one batch |
| `GET /batches/{batch_id}/summary` | Same projection for one validated batch |
| `GET /batches/{batch_id}/evaluation` | Explicit evaluation availability for one validated batch |

Use `OwnerRouter`, permission `read`, `read_snapshot=True` and existing no-store/error-envelope conventions. Organization summary accepts only optional `batch_id`; batch routes accept no query parameters. Reject duplicates, unknown parameters, empty or malformed UUID filters with 422 `invalid_summary_query`; malformed path identifiers follow existing 404 identity behavior. Validate batch existence inside the authorized transaction; foreign/missing return 404 `not_found`, unavailable persistence 503 `dependency_unavailable`, authentication/membership errors follow 401/403 conventions. No evaluation-role selector, dataset filter or filesystem path is accepted. Two summary route forms serve the architecture's batch contract and Overview's organization scope without client-side pagination aggregation.

### D2. One canonical case projection and aggregate snapshot

Add `summary_models.py`, `summary.py` and `apis/summary.py` following nearby patterns. Reuse or extract only the minimal canonical state/type SQL from `case_inspection.py`; retain all case endpoint contracts. Do not copy an independently evolving interpretation. Scope cases before aggregation and compute effective status from rejection, accepted result existence, `business_current` and last `request_more` decision in the same way as the queue.

Use set-based SQL with scoped case projection, one row per case, and separate aggregates for batches, cases and amounts. Use `EXISTS` or distinct case/type pairs for issue classification instead of multiplying rows through line/check joins. Reuse queue type predicates and accepted shared-check participation rules. All component queries share one repeatable-read request transaction. Return a database observation timestamp (`observed_at`) but document that it identifies the snapshot observation, not a durable batch revision or a guarantee against changes after the response. Do not sum client pages or count source records before case production.

An existing batch with no cases returns batch_count 1 and zero case counts. Empty organization returns batch_count 0 and zero case counts. Unknown batch is not an empty result. Unchanged rerun failure retains current accepted business outcome; changed context moves historical clearance to stale, and rejected remains the effective outcome regardless of freshness.

### D3. Explicit response groups and denominators

Use whitelisted Pydantic models with fixed enum keys, no embedded case records and no arbitrary metadata dictionaries. Counts/denominators use nonnegative base-10 integer strings to preserve PostgreSQL bigint values in JavaScript; amounts use exact decimal strings without exponent notation. Fixed response shape:

- `scope`: organization UUID, nullable batch UUID, `observed_at`, `counting_unit=invoice_case`.
- `batches`: `total` and `by_state` for the persisted batch-state enum; its denominator is batch total and includes batches without cases.
- `cases`: `total`; `processing` with denominator total and not_started/queued/running/completed/failed; `freshness` with denominator total and never_analyzed/current/stale; `outcomes` with denominator total and pending/stale/awaiting_review/awaiting_information/auto_cleared/human_resolved/rejected.
- `review_required`: count and denominator total; union of awaiting_review and awaiting_information. Each outcome partition sums to total. Freshness can be stale on a rejected case and processing failed on an auto-cleared case because groups are independent.
- `attention`: fixed queue types price/quantity/missing/duplicate/extraction/unsupported/processing, each with affected-case count and review-required denominator; `counting_unit=case_per_type`, `categories_overlap=true`. Include scoped queue filter descriptors (`status`, `type`, optional `batch_id`) rather than unvalidated external URLs. Consumers union the two review statuses for attention navigation; no new undocumented comma-separated status filter is introduced. Categories can overlap and may not cover every review case.
- `amount_under_review`: `basis=invoice_total`, eligible review-case count, included count, excluded count, `missing_amount_count`, `missing_currency_count` and currency entries with currency, amount and included-case count. Missingness counters can overlap; excluded count is the union. Preserve signed totals; do not infer exchange rates, losses or discrepancies. No review cases means an empty currency list. Review cases with no usable amounts also yield an empty list, distinguished by eligible/excluded coverage.

The mock's “Invoices processed” is ambiguous for pending work. The response exposes total and completed separately; 053 must label the total as invoice cases or bind “processed” to completed processing. The mock's review amount is explicitly total invoice value. This plan supplies per-currency totals even though the current sample uses USD, preventing misleading cross-currency sums in persisted data.

### D4. Evaluation availability is independent of operational state

The batch evaluation response has scope, `availability=unavailable`, `reason=no_published_evaluation`, `dataset_version=null`, `evaluation_run_id=null`, `path=null`, `stage=null` and a fixed metric list. Each metric has `id`, explicit `unit`, `availability=unavailable`, the same reason and null `value`, `numerator`, `denominator`. Do not substitute an operational denominator or infer dataset versions from filenames. No `available` branch or measured values are implemented in this change.

Catalog IDs: `unsafe_auto_clear_rate` (case ratio among auto-clears), `unsafe_review_required_rate` (case ratio among ground-truth review-required cases), `exception_precision` and `exception_recall` (issue classification ratios), `extraction_value_correctness` (field ratio), `evidence_traceability` (field/claim support ratio), `structured_output_validity` (execution ratio), `latency` (milliseconds per execution), `retries` (attempt count) and `failure_isolation` (execution ratio). Their unavailable status makes no claim that operational counters measure these dimensions. Future available metrics need category/path/stage breakdown and provenance/localization separation under the maintained evaluation spec; a single fabricated aggregate is not an acceptable extension. A future zero denominator is undefined rather than zero; that future publication work is not implemented here.

Operational read permission authorizes this fixed availability response only. It does not authorize label access or future measured summaries. Authentication and batch authorization still run when evaluation is unavailable so absence does not become a tenant side channel. Keep the unavailable representation in its own endpoint rather than nesting misleading quality percentages into workflow counters.

### D5. Budgets, isolation and compatibility

Use the existing business transaction deadline and a documented 1 MiB serialized-response cap. Limit currency entries to 100, detecting the 101st entry and failing with 503 rather than truncating. Fixed groups/metric arrays remain bounded; do not introduce case pagination for aggregates. Evaluate a 1,000-case synthetic query plan using the real disposable harness before accepting SQL; do not add speculative indexes or migration privileges. Any timeout/aggregate failure aborts the entire response. Existing database-free diagnostics continue to work when persistence is unconfigured.

Publish the next additive immutable HTTP candidate through existing exporters, contract checks and independently pinned frontend/workflow consumers; never edit prior releases. Extend API usage documentation with count definitions, error behavior, examples and 053 handoff. Architecture's proposed unscoped batch-summary path remains conceptual; document the implemented organization-qualified route as with existing business reads.

### D6. Verification and completion evidence

Unit/HTTP tests cover query rejection, whitelisted models, exact integer/decimal encoding, unavailable metrics, response caps and database-free errors. Extend shared-state tests if a canonical helper is extracted. Add `database.verify_summary` using existing disposable cluster/session fixtures and actual restricted runtime roles. Verify owner/reviewer/viewer, revoked membership, foreign/missing batch, populated and empty batches, sum identities, multi-issue and shared-check counts, mixed/missing currencies, failed unchanged rerun, stale and rejection precedence, current policy/security fences and consistent snapshots during a concurrent correction or promotion.

Compare aggregate counts to fully traversed queue reads on a stable fixture, including each supported exception category and both review statuses. Check business-row fingerprints before/after GETs and actual runtime denial of evaluation schema; unavailable responses must not cause evaluator connections or reads of held-out files. Reuse existing synthetic case/pipeline fixture builders, without introducing private labels. Check current 050 accepted outcomes in at least one real producer/import-backed setup rather than relying entirely on hand-inserted states. Tests must run only on harness-owned disposable targets.

## Risks / Trade-offs

- State/type logic can diverge from queue reads → reuse minimal canonical predicates and verify queue parity on a stable snapshot; preserve case inspection regression coverage.
- `business_current` per case may dominate summary cost → scope first, measure a representative query plan and preserve existing deadlines; future optimization requires evidence.
- Currency/metadata omissions can disguise partial exposure → return explicit coverage and fail on overflow instead of silently dropping entries.
- Unavailable evaluation can be mistaken for completed evaluation delivery → document the user-approved slice and deferred publication; do not claim 059/064 acceptance or held-out reliability.
- Independent HTTP requests can observe different snapshots → document observation times; each response is internally coherent, but dashboard/queue navigation may see later persisted changes.

## Migration Plan

No database migration or grant changes are planned. Deploy additive API contracts with the normal application release; no startup initialization or background backfill is required. Roll back by returning to the prior application build and pinned consumers; persisted business state is untouched. Update [task record](../../../../tasks/xSyncrAI-042.md) with actual verification and review state during apply, preserving backlog acceptance and dependent-story statuses.
