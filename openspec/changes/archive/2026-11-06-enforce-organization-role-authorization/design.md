# Design

## Context

See [proposal](proposal.md) for motivation. `owner_principal` and `AccountStore.owner_context` resolve current authority, but finish their auth transaction before business work. `transaction` supports fixed service roles and local organization/user/upload context. `app.member_access` enforces active enabled membership and read/write roles, but does not validate owner-session expiry or credential fencing. `load_database` currently accepts only the auth capability. Current routers expose account, health and diagnostic operations; business routes are absent.

The mock's organization header, no-membership screen, owner workspace and separate client-upload flow inform access boundaries, not security implementation. The already delivered 051/052 shell/account pages own browser presentation. See [mock walkthrough](../../../../mocks/README.md) and [mock](../../../../mocks/index.html).

## Goals / Non-Goals

**Goals:** Compose authenticated HTTP operations with a transaction-bound tenant context, narrow database grants and an explicit route policy. Establish reusable denial evidence before downstream endpoints ship.

**Non-Goals:** New business/file endpoints, account administration, role-assignment UI, client-session issuance, durable workflow service authentication and changes to the public diagnostic experience. No claim of complete endpoint acceptance using fixtures alone.

## Decisions

### Shared access policy and permission vocabulary

Add a dedicated backend authorization module rather than copying checks into handlers or relying on frontend selection. Produce typed server-derived user/organization/role context. Organization IDs are selectors, never authority; do not silently select another membership. Start with read (owner/reviewer/viewer) and write (owner/reviewer), matching existing RLS. Explicit endpoint permissions may be stricter; unknown values deny. No administrative permissions follow from baseline write access.

Classify current routes as public infrastructure/diagnostic, purpose-protected account, or owner business. Attach policy metadata through shared route registration so owner routes cannot omit guards. Add an inventory check that compares actual registered routes with declared policy, including framework docs/discovery routes. Avoid a blanket `/api/v1` login middleware, which would break onboarding and diagnostics. Future business routes use the guarded registration mechanism. Test-only routes mounted only by tests exercise real dependencies without inventing product endpoints.

### Authenticate and operate on one business transaction

Keep `/auth/me` unchanged. Request-level validation can reject transport, duplicate cookies, invalid UUID selectors and unsafe Origin early, but a previously resolved principal is insufficient for database operations. Add a restricted business transaction adapter using separately loaded app-capability credentials; never reuse the auth credential file as app or grant xs_auth general business writes. Keep engines lazy and optional for health/demo startup.

Introduce an additive, narrow SECURITY DEFINER helper executable by xs_app that validates the owner-session digest, current user/credential state, selected membership/role and (for mutations) session-bound proof. It returns only verified identifiers/role, establishes transaction-local context and acquires transaction-held locks on authorization rows. Use a fixed search_path, no PUBLIC execute and no grant of direct credential/session reads. Cookie hashing stays server-side; raw secrets never become business parameters or workflow inputs.

Use a consistent authorization-row lock ordering compatible with logout, reset and account state changes. Acquire locks and revalidate after acquisition; hold sufficient shared locks on session, user, password credential and selected membership to serialize conflicting revocation/version/role updates through business commit. Existing revokers may need additive helper adjustments if their lock order conflicts; preserve account behavior and prove races with independent connections. Deadlock/serialization failures roll back and return a safe failure, never automatically replay mutations. A revocation committed first denies the operation; an operation holding authority locks completes before revocation becomes effective. Expiry is evaluated with database time at authorization, not promised as mid-operation cancellation.

Do not accept independently supplied user/role context from a caller. Existing generic transaction tooling remains an internal primitive, not an owner authorization API. RLS and organization-consistent foreign keys remain defense in depth. Keep database transactions short; never hold authorization locks across network/model work. Durable submissions later persist an authorized intent before service dispatch.

### Resource and file handling contract

Inside the authorized transaction, constrain lookups by organization plus resource ID. Return the same 404 for foreign and missing resources; deny unauthorized organizations/roles before resource lookup. Future downloads authorize metadata before opening private storage, derive storage keys server-side and never expose filesystem paths. Streaming revocation/cancellation is not introduced: authorization occurs at request start, and no bytes may be opened from an unauthorized lookup. Actual storage/streaming tests belong to file-route delivery.

### Errors and browser protection

Reuse shared error construction: 401 invalid owner authority; 403 valid session lacking membership/permission or invalid browser proof; 404 absent scoped resource; 503 unavailable authorization dependencies. Responses carry correlation and no-store, no secret or SQL details. A valid identity with no memberships still receives the existing `/auth/me` empty list; business access is 403. Unsafe business requests reuse exact Origin/session-bound CSRF and account transport rules; revalidate mutation proof in the transaction to fence logout/rotation. No bearer-token alternative or browser-stored authority.

### Explicit diagnostic exception and workflow handoff

The user confirmed preserving public `/diagnostics`, health/discovery and the existing `/api/v1/demo-runs` to `/internal/v1/demo-runs` sample graph. Retain strict payload validation, timeouts and no business inputs; classify these specific operations, not all workflow paths, as exceptions. No new service credential is needed for that graph. Owner cookies/proofs never travel to workflow. Future analysis entry points require owner business permission and a restricted service boundary before exposure; direct workflow service authentication remains with durable job delivery. Upload-only credentials fail at owner authentication even if copied into owner-cookie fields.

### Acceptance and delivery accounting

013 delivers the shared runtime boundary, existing route inventory and real PostgreSQL denial/race checks. Its full wording spans future routes. Keep 013 In Progress or In Review after foundation delivery if actual record/file acceptance remains unverified; do not mark Done solely from test-only handlers. Record downstream evidence obligations for 022 (owner batches/file staging), 024/026 (normalization/audit), 028 (owner-managed requests), 030/032 (client verification/submission), 036/037/040 (cases/review) and 038/039 (analysis dispatch). Do not change their status or acceptance as part of 013.

## Risks / Trade-offs

- Authorization helper gains access to sensitive rows -> narrow parameters/results, restricted executor, fixed search path and real-role denial tests.
- Locks conflict with existing session/reset operations -> deterministic ordering, controlled concurrent tests, bounded transactions and safe rollback; no automatic business retry.
- Test-only route coverage cannot prove future endpoints -> explicit pending acceptance and mandatory route-specific evidence as each ships.
- Broad existing RLS write permission -> operation-level guards can narrow permission; no team/admin product scope is inferred.
- Local diagnostic exception could spread accidentally -> explicit route classification, strict payload tests and no tenant inputs; hosted exposure is a separate deployment decision.

## Migration Plan

Add the next available application migration for the narrow helper/grants, preserving historical SQL and contract releases. Wire a separate app-capability file using existing provisioning patterns; ordinary startup never migrates. Verify fresh/head and previous-head upgrade, restricted-role grants and schema catalog parity. Rollback disables the new business integration first, then removes only the new helper/grants through its reversible migration; existing sessions/accounts and diagnostic contracts stay intact. Extend account revoker locking only if needed for the chosen consistent ordering and include regression/race verification.

## Open Questions

No blocking product questions remain. Exact helper/module names and the next migration number are implementation details; role policy, public diagnostic exception and incomplete-route acceptance accounting are defined above.
