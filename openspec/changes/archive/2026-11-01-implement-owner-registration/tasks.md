# Tasks

## 1. Password provisioning

- [x] 1.1 Lock compatible password/email-validation dependencies and package a versioned offline blocklist with provenance, license, coverage and checksum manifest; verify clean locked installation, `.test` syntax validation without DNS, and asset integrity/fail-closed tests.
- [x] 1.2 Implement exact-input password policy, Argon2id hashing and bounded hashing concurrency; test Unicode length boundaries, spaces, blocklist rejection, unique salts, hash verification, saturation and secret redaction, and record hardware/latency/memory measurements plus final parameters in backend documentation.

## 2. Restricted persistence

- [x] 2.1 Add a forward application migration with the atomic registration helper and restricted grants/RLS; verify four-record creation, unverified state, unrelated constraint rollback and sequential/concurrent normalized duplicates using actual auth-login connections in disposable PostgreSQL.
- [x] 2.2 Add persistent pre-login CSRF digests/expiry, narrow helpers, expiry index and bounded cleanup; test expiry at server time, mismatched proof, context replacement, cleanup and cross-process/restart validation without storing plaintext secrets.
- [x] 2.3 Extend current catalog/reference documentation and database verification without changing historical revision inputs; verify baseline-at-0002 parity, forward migration/repeat upgrade, existing-record preservation, failed migration rollback and denial of direct writes/DDL/helper-role assumption/cross-service/evaluation access for restricted logins.

## 3. Browser protection and account API

- [x] 3.1 Add optional lazy auth database settings and validated trusted/public origins with explicit local/test loopback HTTP opt-in; test invalid hosted/insecure configuration, exact-origin matching, proxy trust boundaries and database-free diagnostic startup, and document safe configuration.
- [x] 3.2 Implement CSRF bootstrap/cookie transport and registration protection; test cookie attributes, no-store, 15-minute expiry, missing/duplicate/malformed headers, absent/untrusted Origin, safe GET bootstrap Origin/Referer checks and no account mutation on rejection.
- [x] 3.3 Implement closed registration request/response models, bounded body validation and transaction orchestration; test neutral 202 new/duplicate responses, normalization including Unicode database compatibility, retry after commit, malformed/oversized input, safe 422/403/500/503 envelopes, correlation and no password/token/input leakage in responses/logs/audit.
- [x] 3.4 Document routes, pending-unverified state, no email/session issuance, cleanup operation and 011/012/052 handoffs in backend/accounts documentation; verify documented API examples through the test client and absence of workspace authority for new accounts.

## 4. Contracts and local wiring

- [x] 4.1 Publish an additive minor contract release with live CSRF/registration operations and safe examples; preserve prior releases, update required consumer manifests/copies, and pass aggregate contract/compatibility checks with unchanged health/demo shapes.
- [x] 4.2 Mount only the auth capability file into the local API and configure explicit loopback account transport; verify container permissions/secret isolation, no startup migrations, real registration through the same-origin proxy and actionable dependency failure, and update the local setup guide.

## 5. Acceptance integration

- [x] 5.1 Run backend `make check`, relevant frontend/workflow consumer checks, aggregate HTTP contract checking and disposable database verification; record exact commands/results and material limitations in the story task record.
- [x] 5.2 Exercise two synthetic accounts through real local HTTP bootstrap/registration, restart persistence, simultaneous case/whitespace duplicate requests and injected partial failures; verify database counts/hashes/unverified membership, no owner session/email and unchanged diagnostics when the account database is unavailable.
- [x] 5.3 Validate OpenSpec strictly, backlog rendering and local links/diff; record acceptance evidence and synchronize only xSyncrAI-010/task/index status according to verified results, leaving downstream stories unchanged.

## Workflow follow-up

- Obtain implementation review before requesting the separate archive workflow; no automatic commit, push, archive or downstream-story implementation.
