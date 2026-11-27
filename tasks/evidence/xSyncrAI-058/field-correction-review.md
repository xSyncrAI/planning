# 058 owner field correction — author verification

Base main: **358f9d5636d2ba234603b9c7b701c3a9c964e0d1**, the reviewed PR #15
merge. The full main tree is the publication base. Before editing, 91 materialized
frontend source/config/current-contract files matched its unchanged remote blobs.
The source snapshot is separate from retained Mac demos and frozen worktrees.

## Scope

The [design](../../../openspec/changes/archive/2026-11-27-correct-case-fields-in-workspace/design.md)
connects existing owner-only 037 corrections to 058. One field per command, one
selected existing direct citation, exact raw text or null, a rationale and review
before explicit save. Supported fields: PO number, invoice total, and line PO number,
quantity, unit price, line amount. No evidence-link operations, calculations, rules,
provider, backend, contract, dependency or session-gating change.

A material correction invalidates batch analyses under existing server policy. The
receipt removes the old case/check/source/history panels; explicit Refresh case
reads the new context before another edit. No-op receipts are distinct. There is no
automatic arithmetic, analysis submission, link confirmation, resolution or payment.

## Author checks

| Check | Result |
| --- | --- |
| Frontend check | Typecheck passed; **394 tests passed** (345 base + 49 new); contract manifest and **3 contract tests passed** |
| Lint | No errors; **9 react(refs) warnings** (7 inherited, 2 on the new ref-passing sites); no clean-warning claim |
| Production build | Passed; existing large-chunk warning remains |
| Safeguard mutations | Four caught: omit CSRF header, drift serialized retry body, omit accepted-result context check, omit stable line identity; original source restored |
| Backlog | No story data/status/ownership/dependency change; 058 remains In Progress |

The existing locked dependency installation was reused by symlink. No fresh npm ci
or clean dependency provisioning is claimed. This is a partial source snapshot;
unused historical releases are not all materialized. Publication overlays only the
explicit changed paths on the full remote tree; partial local history is never pushed.

## Meaningful test coverage

- Exact strings and stable line IDs, explicit null, no floating-point conversion;
  bound rationale/raw strings and field scopes, and no implicit recalculation.
- No initial form read/write on mount; no correction POST/proof before explicit
  review and save; cancel/back preserve or clear drafts without dispatch.
- Current source/line context, pagination forward/back with retained target/rationale,
  non-derived document citation selection and safe text quotes.
- Owner/reviewer/viewer through the real frontend App route, with distinct batch,
  case, actor and citation identities. A saved receipt removes the accepted-analysis
  section, old identity, sources and history; explicit refresh reads current values.
- Fresh CSRF, same-origin/no-store, fixed request paths, full four-field read-context
  drift, expected version and checked material/no-op receipts.
- No automatic retry or double submit; a possible-commit network failure locks the
  command. Explicit retry reuses identical bytes/key with new proof and deliberately
  skips the obsolete initial context fence so server idempotency can resolve it.
- Invalid JSON/receipts and 408/503 are unconfirmed, not successful. Access/context
  failures clear drafts; validation rejection permits an explicitly revised new
  command. Private error-body text is never rendered.
- Independent case version/input revision/accepted-result/currentness changes dispose
  the draft. A late 401 after changing cases cannot end the new session or publish
  success. StrictMode lifecycle is exercised.

## Independent review gate and remaining limits

Keep this PR draft. These are DOM/transport mocks, not real PostgreSQL writes or
native browser evidence. Request exact-head independent review, a fresh install,
strict OpenSpec validation, actual owner correction/no-op/clearing/line-price flows,
batch-peer staleness, 409/403 and uncertain-response retry on disposable synthetic
services, plus desktop/390px and keyboard checks. Do not mutate retained demo data
or call providers to validate this UI.

Strict OpenSpec CLI validation was not run here. An earlier CLI invocation in this
session was rejected for external transmission and was not retried; no validation
success is inferred from manually structured artifacts. No aggregate root contract,
backend/database suite, native picker, Safari/device or screen-reader run is claimed.

The known foreground session check still discards private UI/drafts, including a
pending retry command. Aborting a request does not establish rollback; the copy directs
readers to current history before another edit. No private draft is retained through
an access check. The earlier narrow replacement-focus follow-up remains open globally.
This slice does not complete link editing, 040, 041, full 058 or 069. No provider,
retained-demo/data change, merge of this candidate or archive occurred.

## Follow-up after independent review at d6f01e2

The reviewer reproduced an accepted unit-price edit citing a supplier ID on another
invoice in the same CSV. The older API checked batch evidence readiness without
binding each citation to its field and row. The original browser tests and the
reviewer's real-service retry, staleness and access evidence refer to d6f01e2.

The owner picker now queries original CSV cells for its field and stable invoice
line. Review shows the selected value and original recorded value. The correction
POST independently rejects a citation from another invoice, another field, or
another row of the same invoice for a line edit. Existing recorded retries still
replay before these checks. Candidate 14.0.0 documents the narrower acceptance
policy and the new additive GET. The application schema export changed only by
that GET and its two models. The workflow snapshot was copied byte-for-byte from
13.0.0. No new migration is needed.

Author verification on this follow-up:

- Disposable native PostgreSQL 18.6 through app_0021, with the guarded FastAPI
  routes exercised by TestClient. The 037 runtime harness passed. It checked
  correct header and line lookup, a foreign line yielding no cells, and rejection
  of same-CSV peer invoice, wrong field, and same-invoice wrong-row citations with
  case states unchanged. Its existing save, replay, authorization, batch
  invalidation, rollback and concurrency checks also passed.
- The 399 frontend tests passed with five workers. The default parallel run had
  one timeout in an unchanged account test. Typecheck, frontend contract checks
  and build passed. Lint reports the same nine warnings as d6f01e2, with no errors.
- Backend source lint/format and live application contract export checks passed.
  The full separate workflow/Compose suite and strict OpenSpec CLI were not rerun.
  Two integration fixtures now select the existing original PO field citation
  deterministically in place of an arbitrary first citation.

Header selection is visible even before a line is picked. The line selector loads
up to 100 lines per page and sorts within each page. The source list no longer
requires paging through unrelated checks. Refresh from the saved receipt focuses
the existing case heading. A 422 still has a generic server reason, so the form
shows the documented format for the chosen field. Multi-page line navigation,
native keyboard/screen reader checks and the full 27-line walkthrough still need
independent follow-up. The existing foreground recheck behavior remains open.

## Follow-up to independent review of 97fceab

The reviewer closed the Medium finding in Chrome and at the API boundary. The
27-line walkthrough preserved exact raw values and cleared the selected cell
when the target changed. PostgreSQL checks confirmed wrong citations left
corrections and case versions unchanged. The reviewer found one new blocker:
the backend OpenAPI case-route test still expected the previous route count.

The test now asserts the explicit route set and checks the new endpoint's
method and session security. The form labels the original source cell separately
from the value recorded before the edit. Added frontend regression tests cover
stale case version and analysis state, mismatched fields and lines, duplicate
citation IDs, and disclosure of the source list cap.

Local verification: full backend pytest 574 passed and one platform-dependent
skip. Full frontend suite 405 passed with five workers; typecheck, frontend and
live backend contract checks, and frontend build passed. The 14.0.0 release
artifacts are unchanged. Its wire-example and GET metadata nits are follow-ups.
The pre-existing standalone harness downgrade issue is outside this update.
