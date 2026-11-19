# Tasks

## 1. Prerequisite integration gate

- [ ] 1.1 Verify delivered 028/032 acceptance, current routes/migrations, equal receipt retries and closure lock order; record concrete references in the task note and stop implementation if prerequisites are unmet.
- [ ] 1.2 Record the shared authority/request/batch lock order and organization selector against delivered prerequisite code; verify no path acquires locks in reverse order and update the integration design if necessary.

## 2. Revocation authority and lifecycle

- [ ] 2.1 Add owner-only oversight authorization through existing transaction-bound session policy; verify owner success, reviewer/viewer/client rejection, cross-organization/missing resource equivalence, current-membership removal, CSRF/Origin denial and unavailable storage.
- [ ] 2.2 Extend prerequisite persistence only where needed for atomic revoke/session/challenge invalidation and audit; verify additive migrations/catalog, RLS, organization-consistent links and workflow-role denial in a disposable database.
- [ ] 2.3 Implement pending request revoke with safe repeat and request_closed for consumed requests; verify restart/repeat produces one transition and preserves accepted receipts/evidence, and document the revoke response/error contract.
- [ ] 2.4 Integrate revoke with 032 final admission/finalization closure checks; verify both race orderings using real PostgreSQL barriers, expiry during transfer, multiple tabs, cleanup eligibility and fault-injected rollback without partial state.

## 3. Inbox and inspection

- [ ] 3.1 Implement accepted-submission collection/detail and bounded audit projection using persisted client/request/document relationships; verify safe metadata and independent validation/normalization/disposition states survive restart with no workflow activity.
- [ ] 3.2 Implement bounded scope-bound keyset pagination/filtering; verify stable traversal, invalid/cross-scope cursors, foreign filters, safe no-store correlated responses and absence of secrets/private paths/raw content.
- [ ] 3.3 Update OpenAPI/error components and snapshots, accounts/intake endpoint documentation and 055 mock-to-field handoff; verify contract checks and that documented responses cover pending/expired/revoked/submitted request states and inbox empty state.

## 4. Explicit start handoff

- [ ] 4.1 Add the transaction-level accepted-submission eligibility operation sharing closure locks; verify pending/revoked/unaccepted intake denial, consumed-but-accepted eligibility, finalized included security membership and stale-validation denial with database integration tests.
- [ ] 4.2 Document concrete 038 integration references and processing-readiness responsibilities; verify a focused probe distinguishes deferred extraction from security readiness and proves no read/client finalization automatically creates cases, requests or dispatch work.

## 5. Cross-boundary verification

- [ ] 5.1 Run relevant backend tests, disposable database lifecycle/concurrency probes and `backend/.venv/bin/python scripts/contracts.py check`; record commands/results and remaining integrated 038/055 acceptance limitations in the task file.
- [ ] 5.2 Run strict OpenSpec validation, backlog render/check and local-link/diff checks; synchronize task/index/story status from actual evidence without declaring downstream analysis or UI work complete.
