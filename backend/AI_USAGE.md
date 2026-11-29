# Batch AI usage

Open a batch to see **AI usage** above its files. The panel shows recorded LLM
call attempts, input tokens, output tokens and total tokens, with extraction,
matching and explanation breakdowns. It refreshes every ten seconds while the
page is visible and has a manual refresh button.

Counters cover all provider ledger entries attributed to the selected batch,
including retries and earlier analyses. They count original PDF, legacy matching
and large CSV matching ledger rows once, rather than summing copies in case
results. Reading a batch or reusing a cached result does not create another
provider call. No new model calls are made by this feature.

An attempt reserves a provider request before dispatch. If no response was
retained, the attempt may not have reached the provider. The panel identifies
unconfirmed attempts separately. When token usage is absent it displays the
known token subtotal and the count of attempts with unknown usage. An unavailable
service displays an unavailable message, never a fabricated zero. These are
recorded usage counters, not a billing statement.

Current application execution renders explanations deterministically. Its
explanation count is zero. A future application path that invokes an explanation
model must add its durable provider ledger to this projection before using this
summary for that path.

## Installation and API

Apply workflow migration `wf_0010` using the normal database upgrade/setup
workflow, then restart the backend and workflow services and rebuild/reload the
frontend. Preserve existing provider budgets and run IDs. Existing retained
provider ledgers are included immediately; no re-upload or re-analysis is needed.

`GET /api/v1/organizations/{organization_id}/batches/{batch_id}/ai-usage`
uses the existing owner-session read authorization (including viewer/reviewer
read access), checks batch visibility before contacting the workflow service and
rechecks authorization after the read. Responses are not cached. The internal
endpoint requires the existing service bearer secret and returns only bounded
aggregate counters. The runtime receives execute access to the read-only
`workflow.batch_usage(uuid,uuid)` function, not direct ledger-table access.

The web API needs `SYNCRAI_USAGE_SERVICE_SECRET_FILE` pointing to its mounted
workflow service secret. Compose supplies this independently of the background
sync worker settings; the API does not need `SYNCRAI_SYNC_ENABLED`.

If the workflow service or migration is unavailable, the batch page still works
and only the usage panel reports that usage is unavailable.

## Verification

`backend/.venv/bin/python -m database.verify_usage` creates and removes its own
disposable PostgreSQL instance. It verifies migration/catalog consistency,
PDF/legacy/large CSV totals, retries, unknown usage, repeat reads, organization
and batch isolation, zero usage, and least privilege. Backend transport and
frontend component tests cover scope validation, authorization rechecks, partial
totals, service failures and polling.

Validated on 2026-11-29:

- Frontend: 640 tests across 43 files passed with `npm test -- --maxWorkers=2`.
  The initial unrestricted 43-worker run hit timing failures under load.
- Backend: 36 usage, authorization and application tests passed.
- Workflow: 21 durable and usage tests passed; the separate application/usage
  run also passed all 13 tests.
- Disposable PostgreSQL usage/migration acceptance passed. Its container was
  removed afterward. No demo database was changed.
- Type checking, frontend contract checks (five tests), Python lint/formatting
  and whitespace checks passed. Frontend lint retains existing unrelated
  warnings and adds none for this feature.
- Browser fixture checks passed at 1440px and 390px, with screenshots inspected
  and no horizontal overflow. No provider requests were made during verification.
