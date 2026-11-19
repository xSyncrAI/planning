# Case inspection (036)

Current deployments also require 037's explicit `app_0013` migration for revision-specific effective evidence membership. See [correction rollout](CORRECTIONS.md#verification-and-rollout); this does not add automatic startup migration or change read authority.

Case reads run in the application API using the existing private app-capability profile (`SYNCRAI_BUSINESS_DATABASE_FILE`) and current owner cookie. Owner, reviewer and viewer memberships can read. No new credentials, OpenAI calls, worker or startup migration is needed. See [authorization setup](AUTHORIZATION.md).

## Lifecycle and routes

Normalization (024) and intake finalization (027) do not create cases. Story 038's explicit Start analysis action owns initial case/line/revision publication from finalized included evidence, together with its analysis snapshot/outbox. Until that producer exists, an empty queue is expected. GET never creates cases, starts analysis or changes business records. Synthetic persisted cases exist only in the disposable acceptance harness.

The route prefix is `/api/v1/organizations/{organization_id}/cases`:

| GET suffix | Response |
| --- | --- |
| empty | Filtered `Page[CaseRow]` |
| `/{case_id}` | Invoice header, state, accepted analysis and initial lines/checks/evidence/history pages |
| `/{case_id}/lines` | Current immutable revision lines |
| `/{case_id}/checks` | Accepted per-case and participating shared checks |
| `/{case_id}/evidence` | Invoice source plus candidate/confirmed/rejected evidence links |
| `/{case_id}/history` | Persisted case events with actor/request/decision identities |
| `/{case_id}/participations` | This case's line participation in accepted shared checks |
| `/{case_id}/citations` | Current revision, link and accepted-check provenance references |
| `/{case_id}/values/{kind}/{value_id}` | Exact text/JSON fragments for revisions, lines, checks, shared checks, decisions or citations |

Example list: `GET /api/v1/organizations/00000000-0000-0000-0000-000000000001/cases?status=awaiting_review&type=price&supplier_id=SUP-1&limit=25`. Replace the organization UUID with an authorized one. Use returned `next_url` and fragment/source URLs directly; cookies remain necessary and URLs grant no authority.

All collection pages default to 25, maximum 100; singleton `limit,cursor` only. Detail takes no query parameters and returns the first 25 rows of each embedded collection. Follow each collection's own `next_url`, or begin its continuation endpoint with a smaller/larger limit. Lines/checks/evidence/citations/participations order by immutable UUID ascending; checks and evidence use their origin as a tie-breaker across separate identity namespaces; history orders by `(created_at,id)` ascending. List orders by `(created_at,id)` descending. Total counts are deliberately absent.

List additionally permits singleton `status,type,supplier_id,batch_id,q`; filters compose. `supplier_id` compares the exact source identifier, without confirming a supplier relationship. `q` is 1–200 Unicode characters and matches literal substrings of invoice number, supplier name/reference or PO number; `%` and `_` have no wildcard meaning. Unknown/duplicate parameters, malformed UUIDs and incompatible cursor scope/filter/collection return 422 `invalid_case_query`. Limits use ASCII decimal digits. Cursors are bounded encodings, not credentials.

## State and queue mapping

`input_revision` and concurrency `version` are distinct decimal strings. Invoice/line monetary values and quantities are exact decimal strings. Missing values remain null. `discrepancy` is null until a producer supplies an agreed aggregate; reads never execute reconciliation rules, sum shared exposure or invent a zero.

`state` separates processing, analysis freshness, current outcome, last accepted outcome and closure eligibility, following [business contracts](../openspec/specs/business-api-contracts/spec.md). A failed unchanged rerun retains current accepted clearance. Stale accepted analysis retains its prior outcome but has null current outcome and cannot close. Rejection takes precedence. Never-analyzed cases are pending.

The list `status` filter accepts `pending,awaiting_review,awaiting_information,auto_cleared,human_resolved,rejected,stale`. Awaiting information requires an awaiting-review outcome and a latest persisted `request_more` decision; processing alone never implies review. Stale is a queue projection, never a canonical business outcome.

`type` matches any completed failed/unable-to-evaluate accepted check (including shared checks) using these exact check-type or reason-code mappings. The processing filter also matches processing_failed execution; incomplete checks do not become ordinary price/quantity discrepancies. It excludes stale observations. No match means unknown/unmapped, not clean:

| Type | Check type / reason code |
| --- | --- |
| price | price, price_mismatch |
| quantity | quantity, quantity_mismatch, receipt_coverage |
| missing | missing_po, missing_evidence, required_evidence |
| duplicate | duplicate, possible_duplicate |
| extraction | extraction, field_validation; or input issue category |
| unsupported | unsupported; or unsupported issue category |
| processing | processing; or processing_failed execution |

Checks retain execution/result semantics: incomplete execution has null result. Issue categories come from stored issue observations, not failed-result inference. Shared check participation is restricted to this case and its accepted request's snapshot analysis. Standalone collection `context` identifies input revision, case version, accepted result and whether that analysis is current; stale accepted checks remain inspectable as historical evidence.

## Bounds, consistency and evidence

Each request uses one repeatable-read transaction established before current session/membership authorization. Detail headers and collection heads therefore share a snapshot. Revision/result/version changes invalidate collection cursors with 409 `version_conflict`; restart from detail. List pagination is live, not an organization-wide frozen snapshot: insertions newer than a cursor appear on refresh, and changes to filter membership may affect later pages.

Large classifications, compared values, decision rationales and exact citation text use immutable-resource fragment URLs rather than nested unbounded payloads. `offset` is a Unicode code-point offset, default 0; fragments have at most 4096 code points and a `next_offset/next_url`. Concatenate JSON fragments before parsing. Missing citation raw text is represented by empty text; the location still distinguishes derived provenance. IDs are rechecked against the requested case and current revision/accepted result on every read. A resource no longer current returns 404; refresh detail. Arbitrary analysis payloads and event metadata are never serialized. Selected JSON containing reserved private/evaluation keys is rejected with 503, including keys nested inside objects; it is not silently stripped. Case provenance references do not imply content availability; document provenance and original retrieval retain their own readiness, validation and integrity checks.

Responses are whitelisted and capped at 1 MiB serialized; consumers can request a smaller page if exceptionally wide rows exceed that cap. Oversized/invalid stored projections and missing database capabilities return safe 503 `dependency_unavailable`, never a misleading empty success. Unknown and foreign case IDs return the same 404; missing sessions return 401 and unauthorized organization membership returns 403. Every response carries correlation and `Cache-Control: no-store`.

## Verification and rollout

Run `backend/.venv/bin/python -m database.verify_cases` from the root. It creates/removes a harness-owned PostgreSQL container, seeds synthetic evidence/cases and exercises real restricted-role HTTP access, state, pagination, fragments and concurrent detail reads. It accepts no caller-supplied reset target. Normal backend `make check POETRY=.venv/bin/poetry` includes focused case/contract tests. Existing table grants and organization indexes support these reads; no new migration is required. Deploy the additive API/contract candidate together. Rolling back the API leaves case/evidence data intact; diagnostics remain database-independent.
