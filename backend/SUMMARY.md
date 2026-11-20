# Summary and evaluation availability (042)

Authenticated owner, reviewer and viewer members can read:

- `GET /api/v1/organizations/{organization_id}/summary`, optionally `?batch_id=<uuid>`.
- `GET /api/v1/organizations/{organization_id}/batches/{batch_id}/summary`.
- `GET /api/v1/organizations/{organization_id}/batches/{batch_id}/evaluation`.

All reads recheck membership and use one repeatable-read transaction. Missing and foreign batches return identical 404 responses; malformed/duplicate/unknown queries return 422 `invalid_summary_query`; missing authority returns 401/403. Unconfigured/failed persistence, query timeout or response overflow returns 503 `dependency_unavailable`. Every response uses `Cache-Control: no-store`. Batch routes accept no query parameters. Organization identifiers follow the existing business authorization boundary.

## Counting and Overview handoff

Counts and denominators are nonnegative integer strings; amounts are exact decimal strings. Case totals count persisted invoice cases once, not lines, files, retries or runs. Batches include those without cases. Finalized evidence before Start analysis does not count as an invoice case.

Processing, freshness and effective outcome are separate partitions, each with the case-total denominator. A failed unchanged rerun can retain current clearance. A stale prior clearance is historical and leaves the current auto-clear bucket. Rejection takes precedence over stale outcome. Never-analyzed cases have a separate freshness bucket. `observed_at` identifies the response's database snapshot observation, not a durable revision; later navigation can observe newer data.

042 reuses `case_inspection.OUTCOME`, `BASE`, and `type_predicate`, including the same accepted/shared-check participation filters used by the case queue. Each attention category counts distinct current review cases, not findings; one case can count in multiple categories. Review-required is the union of awaiting_review and awaiting_information. Each category supplies two queue-filter descriptors; request each supported status separately and union the cases rather than inventing a comma-separated status parameter. Zero categories do not imply every review case was classified.

Amount under review is invoice value, not discrepancy or loss. Sum each review case once per currency, never across currencies; no exchange rates are inferred. Missing amount and currency counts can overlap, while excluded count counts their union. An empty currency list with eligible/excluded cases means unknown coverage, not zero exposure. Negative invoice totals retain their sign. No cases needing review returns an empty currency list and zero eligible cases without inventing a currency.

Story 053 must label `cases.total` as invoice cases or use `cases.processing.completed` for “Invoices processed”. Use `cases.outcomes.auto_cleared`, `review_required.count`, attention filters and per-currency invoice totals for the [Overview mock](../mocks/index.html). Pending/stale/failure counts must remain inspectable. Clearance never authorizes payment.

## Evaluation boundary and limits

The evaluation endpoint returns `availability: unavailable`, `reason: no_published_evaluation`, null dataset version/run/path/stage, and ten fixed metric entries with explicit units and null values, numerators and denominators. It neither reads labels nor determines whether a sealed dataset exists. Operational counts never supply ground-truth denominators. Zero auto-clears does not establish a zero unsafe-clear rate. This release implements no measured-result publication, held-out evaluation, provider accuracy claims or evaluation UI; 059/064 and future publication work remain separate.

Responses are capped at 1 MiB and 100 currencies. The 101st currency fails the whole read, without truncation. Each aggregate statement has a 10-second PostgreSQL timeout in the existing business transaction; timeouts abort instead of returning partial success. The response contains fixed groups and no case arrays. No new database migrations, grants, background jobs or dependencies are required. Database-free diagnostics remain available.

Run focused unit/HTTP tests with `backend/.venv/bin/python -m pytest backend/tests/test_summary.py backend/tests/test_cases.py -q`. Real-role persistence acceptance uses `backend/.venv/bin/python -m database.verify_summary` on harness-owned disposable PostgreSQL only; it never accepts a retained database target. Contract publication uses the existing immutable candidate workflow; activation requires matching independently pinned consumers. Rollback uses the prior application and consumer build without altering persisted business records.

HTTP candidate **9.2.1** carries the additive routes and executable `examples/summary.json`. Backend, workflow and frontend check the summary examples independently, including rejection of fabricated evaluation zeros. Previous releases are preserved unchanged.

Candidate 9.2.0 remains immutable. Replacement 9.2.1 corrects the empty-batch example to carry its selected batch into queue filter descriptors; wire schemas are unchanged.
