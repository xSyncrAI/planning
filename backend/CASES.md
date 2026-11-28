# Case inspection (036)

Current deployments also require 037's explicit `app_0013` migration for revision-specific effective evidence membership. See [correction rollout](CORRECTIONS.md#verification-and-rollout); this does not add automatic startup migration or change read authority.

Case reads run in the application API using the existing private app-capability profile (`SYNCRAI_BUSINESS_DATABASE_FILE`) and current owner cookie. Owner, reviewer and viewer memberships can read. No new credentials, OpenAI calls, worker or startup migration is needed. See [authorization setup](AUTHORIZATION.md).

## Lifecycle and routes

Normalization (024) and intake finalization (027) do not create cases. [038's explicit owner Start analysis](ANALYSIS.md) publishes initial cases/lines/revisions from supported finalized owner evidence together with its immutable snapshot/outbox. A queue remains empty until that explicit write succeeds. GET never creates cases, starts analysis or changes business records. Disposable case fixtures remain separate verification inputs.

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

The list `status` filter accepts `pending,awaiting_review,awaiting_information,auto_cleared,human_resolved,rejected,stale`. Awaiting information requires a current awaiting-review outcome and a latest persisted `request_more` decision committed against the current input revision: its expected case version is at least the version produced by the correction that created that revision. A request from an earlier revision remains in history and decision receipts but no longer determines the queue status once a rerun accepts the corrected revision; the case shows its accepted outcome instead. A request recorded after a correction, even while stale, belongs to the corrected revision, and an unchanged rerun keeps it. Same-revision targeted applicability is deferred: a current-revision request keeps the case waiting even when its targeted issues are absent from the accepted result or discharged by an applicable resolution, because evaluating resolution applicability per row exceeds the queue and summary statement budgets. Rows, status filters, the review cohort and summaries share this projection. Run `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_information_requests` for the disposable correction/rerun acceptance. Processing alone never implies review. Stale is a queue projection, never a canonical business outcome.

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


## Pending PDF correction references (072)

Explicit `app_0024` publishes immutable references to prepared PDF regions for
known header/technical-line targets when cases are created. These references do
not adopt extracted business values. If a target has no prepared field text,
its `document_anchor` quotes a real region of the same invoice and is explicitly
labeled as a document reference, not as the missing field's value. Existing
owner rationale, exact replacement validation, expected-version and field/line
citation guards remain enforced. CSV source semantics and response values stay
unchanged.

Correction-source reads use `location_kind=pdf`, `page=1`, null `record_number`
and `purpose=prepared_region|document_anchor` for PDFs. Clients must use those
labels instead of inventing a CSV row or showing a reference as an extracted
value. The current form implements this distinction in edit and review. Corrected
values retain owner authority separately from original prepared text; they
advance input/context versions and leave frozen older requests unchanged.

The 15.0.0 contract candidate records this response extension and migration
sequence. Existing pending PDF cases from app_0023 receive explicit source-anchor
adoption with an affected batch-context advance; historical requests remain
immutable. Guarded result import is implemented below; offline and bounded live
acceptance are recorded in [072](../tasks/xSyncrAI-072.md).

## Persisted PDF interpretation (072)

After explicit app_0027 upgrade, PDF case detail supplies extraction_url. Header
and line reads and queue filters use the accepted interpretation overlaid with
current owner corrections. Original input revisions remain unknown except for
owner edits. The extraction collection separately exposes original extracted and
current values, classifications, correction authority and model/parser/prompt/
schema/recorded-usage metadata. Failed or indeterminate extraction leaves original
fields unknown; a completed missing field is missing, never an invented zero.
Cached call counts describe retained history, not new provider dispatches.

The collection uses existing bounded page sizes and binds continuation to case
version, preparation, retained record, freshness and processing state. Exact PDF
citations include page 1, region, bounding box and code-point span. Long excerpts
are explicitly incomplete and have bounded text fragment URLs. Those URLs bind
both record and case version and cannot silently rebind after a new acceptance
or correction. The ordinary original-content endpoint independently rechecks
admission, security identity and current caller authority. Historical/stale
interpretations remain labeled while current corrections stay attributable.

## Revision and run history (041)

Deploy app_0029 explicitly before using history routes. Under the existing case prefix:

- `GET /revisions` discovers initial and corrected revisions and links to the existing immutable revision detail, line and evidence reads.
- `GET /runs` and `/runs/{request_id}` discover every retained logical application request, including failed and superseded requests. Worker retries do not add runs. Active request, accepted result, processing and accepted-analysis freshness are independent markers.
- `/runs/{request_id}/inputs` and `/inputs/lines`, `/inputs/evidence` inspect submitted values and pinned relationships. Supported PDF results additionally expose the selected run's original extraction and effective correction overlay; unknown submitted values remain distinct.
- `/runs/{request_id}/checks`, `/explanation`, `/citations` and `/participations` inspect that run's retained findings. Supported unpromoted/historical output uses a pure validated projection, with no provider, promotion or business rerun. Availability is `available`, `not_produced`, `unsupported` or `invalid`; required missing/corrupt storage fails safely.
- `/runs/{request_id}/decisions` links immutable receipts and distinguishes applicability recorded at acceptance from applicability to the current accepted analysis. Before app_0029, missing acceptance proof remains unknown. A later decision cannot rewrite the recorded acceptance observation. Stale current analysis and rejection confer no closure authority.

History pages default to 25, maximum 100. Use returned `next_url`; discovery uses numeric revision/UUID or timestamp/UUID order with a high-water boundary and current-case-version binding. Run pages/fragments bind organization, case, request, result/fingerprint, availability and case version. State changes can return `409 version_conflict`; refresh the selected run rather than rebinding to today's accepted result. Every page reauthorizes current owner/reviewer/viewer read membership.

Collection items expose a labeled preview, `incomplete` and `value_url` for exact JSON. Follow `/runs/{request_id}/values/{kind}/{value_id}` URLs and concatenate `text` fragments before parsing JSON. Fragments contain at most 4096 Unicode code points, preserve exact decimal strings/nulls, and carry context. The cursor is required and grants no authority. Never treat truncated previews as complete source text. Unknown/duplicate queries or cross-scope cursors return 422; resource identity drift returns 409; required corrupt/oversized projections return safe 503. Responses are capped at 1 MiB and no-store. Source-content URLs still independently check current security, membership and integrity.

Material corrections and links to eligible already-included same-batch evidence append revisions and mark non-rejected batch peers stale. The owner explicitly reruns each desired case through the existing analysis command; reads do not create work or silently rerun peers. No-ops/exact retries add no duplicate revisions/runs. Finalized membership stays closed; later uploads/batch amendments and browser viewers remain separate work. See [041 plan](../openspec/changes/archive/2026-11-24-implement-case-run-history/design.md) and [task evidence](../tasks/xSyncrAI-041.md).

Run `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_history` from the root for harness-owned PostgreSQL/real HTTP deterministic workflow acceptance. This never targets a retained database or calls paid providers.

## Review presentation projections (077)

Case collection rows add nullable `reconciliation_result` (`queue-result-v1`): accepted
analysis identity, current/historical basis, bounded deterministic issue categories and
exact reported/pass/review/not-evaluated/human-resolved counts. Missing canonical
identity or coverage is explicitly unavailable. Human resolution uses the same proven
applicability as prioritized checks and never increments deterministic passes. One
aggregate statement enriches the selected page; the browser makes no row-detail fan-out.

`GET /api/v1/organizations/{organization_id}/cases/review-context` accepts the queue's
status/cohort/type/supplier/batch/search filters, excluding cursor and limit. It selects
at most one awaiting-review case in existing server order, up to four scoped evidence
references and an observation timestamp. No-actionable-match is distinct from global
completion. Reads use current membership and the request snapshot; original content
links independently enforce current evidence security. Source references now include
nullable authoritative `record_kind` for format-aware selection.

The strip uses the explicitly selected batch, or the suggested review's batch labeled
**Suggested review’s batch**. Counts describe that whole batch, not the filtered queue.
No candidate and no selected batch means no batch context; no arbitrary latest batch
is selected. Processing completion and outstanding human review remain separate.

Run `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_review_projection`
for disposable PostgreSQL projection/authority checks and real scoped-resolution parity.
No provider calls or new migrations are needed. Deploy the additive API/contracts before
the UI; older APIs produce explicit unavailable result/context states. Revert frontend
presentation independently without rewriting decisions or evidence.
