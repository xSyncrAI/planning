# Tasks

## 1. Permission policy and route registration

- [x] 1.1 Add typed read/write permission and selected-membership resolution with safe 401/403/404/503 mappings; verify role matrix, independent multi-organization roles, unknown roles, forged claims, missing credentials and no-membership behavior in focused backend tests.
- [x] 1.2 Introduce guarded owner-business registration and explicit classification of all existing account, infrastructure, docs and diagnostic routes; verify inventory checks reject an unclassified route and test-only owner routes cannot run their handler without authorization. Document the route-registration contract and diagnostic exception in the backend guide.
- [x] 1.3 Reuse configured transport, duplicate-cookie rejection, exact Origin and session-bound CSRF for unsafe business routes; verify upload/pre-login/account-action secrets cannot substitute for owner authority, invalid proofs make no mutation and errors contain no secrets.

## 2. Restricted transaction authorization

- [x] 2.1 Add an additive migration with narrow app-executable authorization helper, explicit grants and fixed search path; verify fresh/head and prior-head upgrade, downgrade/re-upgrade, catalog parity and denial of direct secret reads, role escalation, DDL and workflow/evaluation access with real restricted logins.
- [x] 2.2 Add lazy separate app-capability configuration and a scoped business transaction adapter; verify capability confusion fails closed, derived context authorizes only the selected organization and pool reuse after commit/rollback inherits no authority. Document configuration, explicit migration and rollback commands in the backend/database guides.
- [x] 2.3 Implement transaction-held authorization locking and revalidation compatible with existing session/logout/reset helpers; verify controlled independent-connection races for membership revocation/role downgrade, logout, reset and user disablement. Verify prior revocation denies, authorized operations serialize before effective revocation, expired sessions deny at authorization and failed transactions leave no changes.

## 3. End-to-end boundary evidence and adoption

- [x] 3.1 Exercise guarded test-only read/write/file-metadata routes with two synthetic organizations and real PostgreSQL sessions; verify valid owner/reviewer access, viewer write denial, foreign/missing resource equivalence, stale preflight denial and zero resource-open/workflow-dispatch calls on rejection. Keep harness routes absent from production route exports.
- [x] 3.2 Verify no-store correlated errors and safe storage outages through the real API dependencies; rerun account/session/recovery regression checks and prove signed-out diagnostics still work without account configuration and reject business payload fields.
- [x] 3.3 Document downstream record/file and analysis-route adoption obligations in the owning account design and 013 task evidence; verify links to 022/024/026/028/030/032/036/037/038/039/040 and clearly separate synthetic credential-substitution checks from future real client-session/file-download acceptance. Do not mark 013 Done while full route acceptance remains pending.

## 4. Integration checks and review handoff

- [x] 4.1 Run affected backend and database verification suites, aggregate contract compatibility checks and workflow/frontend diagnostic regression checks where integration changes affect consumers; record exact results and limitations, publishing an immutable contract candidate only if a public contract changes.
- [x] 4.2 Run strict OpenSpec validation, backlog generation consistency and scoped link/whitespace checks; update task/index/backlog status consistently with delivered evidence and pending endpoint acceptance, and present the review handoff without archiving automatically.

## Workflow follow-up

- Later endpoint stories must supply real record/file/client/workflow denial evidence; shared-boundary tests do not complete them or the full 013 acceptance.
- Sync/archive only after an explicit request and the relevant review requirements are satisfied.
