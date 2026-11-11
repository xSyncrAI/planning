# Owner business authorization

Story [013](../tasks/xSyncrAI-013.md) provides a shared boundary for future owner business routes. Account routes retain their purpose-specific protection. Health/discovery, framework docs and the existing sample diagnostic are explicit public exceptions; they have no tenant or business authority. New routes have no implicit public access.

Register synchronous callbacks through `src.authorization.OwnerRouter.operation`, with a path containing `{organization_id}`, explicit `permission="read"` or `"write"`, and HTTP methods. The callback receives `(request, connection, principal)` and runs on a worker thread inside the authorized transaction. Use the supplied connection; do not open another transaction or perform network/model calls. `principal` contains server-derived user, organization and membership role. Do not declare an async callback. Return a serializable value or a fully constructed response; no lazy database work or file reads after the transaction.

Read permits owner/reviewer/viewer, write permits owner/reviewer; unsafe HTTP methods must declare write. These are baseline permissions, not account administration rights. Later operations can impose narrower checks. A selected organization is only a selector; body/query/user/role claims never establish authority. Scope every resource lookup by authorized organization plus ID and return `AccessDenied(404, "not_found")` for missing/foreign records before opening private storage or dispatching work. File keys must come from authorized server metadata. No download route is delivered here.

The guard reuses owner-cookie parsing, transport and exact Origin rules. Mutations require session-bound CSRF; the database rechecks proof, session expiry/revocation, user verification/status, credential version and selected active membership/role in the operation transaction. The restricted helper locks user, credential, session and membership rows through commit. A revocation that commits first denies access; an authorized operation already holding locks completes before revocation becomes effective. Expiry is checked at authorization, including after lock waits, not continuously during the operation. Keep transactions short; do not stream or run model work while holding these locks. Exceptions roll back; no automatic business mutation retry occurs.

Errors use correlated no-store envelopes: 401 invalid owner authority, 403 membership/permission/browser failure, 404 missing scoped object, 503 unavailable authorization storage. `/auth/me` remains unchanged and can return an empty memberships list. Upload-only/pre-login/account-action tokens confer no owner authority, including when copied into the owner-cookie slot.

## Explicit local setup and migration

Create the normal private database profile with the existing [provisioning instructions](../database/README.md). Create a separate app-only capability file from that profile’s app credentials, following the existing auth-only configuration pattern. Its JSON fields are `host`, `port`, `database`, `capability: "app"`, `username`, `password`, matching the existing auth-only file structure. Keep it private and ignored; never substitute the auth/admin profile. Configure `SYNCRAI_BUSINESS_DATABASE_FILE` to its absolute path. This new setting is optional and loaded lazily; existing account configuration remains separate. Health/demo startup needs neither file.

From the repository root, explicitly apply the application migration using the private full target profile:

```bash
backend/.venv/bin/python -m database.manage upgrade --config /absolute/private/.env.database-local.json --history app
backend/.venv/bin/python -m database.verify_authorization
```

The first command targets the named database; the verifier creates and removes only its own PostgreSQL containers. Ordinary API startup never migrates. The app_0007 helper runs as the unassumable gate role with a fixed search path and only xs_app execution permission; app credentials cannot read session/credential tables or assume the gate role. Generic transaction context setters are trusted internal infrastructure, not authentication APIs.

Disable new business integration before rollback. Downgrade is restricted to harness-owned disposable databases; use the verifier's app_0007 -> app_0006 -> head cycle to validate removal/reinstallation of only the helper and its extra gate grant. For persistent environments prefer an additive corrective migration rather than bypassing downgrade guards. Historical migrations/catalogs/releases are immutable.

## Route and acceptance checks

`src.access_policy.inventory` lists effective registered paths and policies, including included routers. Unclassified routes and OwnerRouter routes registered without `operation` are denied before handlers. Public exceptions are explicit route classes, never wildcard prefixes. Follow the guarded registration pattern for every new business endpoint; inventory tests must cover additions.

Focused HTTP tests: `cd backend` then `.venv/bin/python -m pytest tests/test_authorization.py -q`. Real restricted-role, pool, race and HTTP boundary checks: run the verifier above. Test routes exist only in test/harness code and never appear in production OpenAPI. Their resource/file-metadata and dispatch spies do not establish actual storage/download, real client-session lifecycle or durable service-boundary acceptance. See the [change design](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/design.md) for downstream obligations. The existing sample workflow endpoint remains credential-free; future business workflow endpoints require a restricted service boundary before client exposure.

## Bounded streaming operations

022 adds `OwnerRouter.streaming`: a synchronous preflight commits its private transfer reservation before body consumption, then an asynchronous transfer runs outside transaction locks. The transfer receives an authorized transaction runner and must reauthorize admission. Every database phase uses the same cookie, selected organization, Origin and CSRF proof; a saved preflight principal grants no publication authority. The existing synchronous `operation` helper remains appropriate for short reads/writes. See [intake recovery](INTAKE.md) for transfer expiry, explicit cleanup and the filesystem writer fence used by demo reset.

### Evidence content adoption (025)

The organization-scoped document content GET uses OwnerRouter READ and the
restricted application role, allowing current owner/reviewer/viewer membership.
It verifies validation and byte identity inside transaction-bound authority;
foreign/missing lookup denies before private storage is opened. Preparation
serializes with membership/session revocation; delivery uses completed immutable
bytes after the authority transaction and private reader have closed. A copy
already authorized before revocation can finish delivery.

`backend/.venv/bin/python -m database.verify_content` supplies production-route,
real-session/RLS and revocation/reset-race acceptance, with results tracked in
[025](../tasks/xSyncrAI-025.md). This does not complete future client-session or
workflow-service authorization acceptance. See [content guide](INTAKE.md#authorized-original-content-025).
