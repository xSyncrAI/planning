# xSyncrAI-013 — Enforce organization and role authorization

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-012, xSyncrAI-008 — both Done |
| OpenSpec change | [enforce-organization-role-authorization](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/proposal.md) |

## Objective and decisions

Plan the [013 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-013--enforce-organization-and-role-authorization) through a shared owner permission boundary and transaction-bound tenant authorization. The user confirmed preserving the credential-free sample diagnostic exception on November 6, 2026; it grants no business or tenant authority. Baseline read/write permissions follow existing RLS; the plan adds no team administration or business endpoints.

The [design](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/design.md), [tenant spec delta](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/specs/tenant-identity-storage/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/tasks.md) own details. Mock references are the organization header, no-membership state and separate owner/client flows; existing 051/052 own UI delivery. No blocking product questions remain.

## Delivery and verification — November 6, 2026

Shared permission/route registration, separate lazy app-capability configuration and app_0007 transaction authorization are implemented. The helper locks current user, credential, session and membership rows through business commit, fencing revocation/reset/role changes and clearing scoped context on completion or rollback. The [runtime guide](../backend/AUTHORIZATION.md) owns setup, errors, route adoption and rollback. The [account design](../docs/architecture/xSyncrAI-Accounts-and-Intake.md#runtime-owner-business-authorization) links downstream intake, client, case and analysis obligations.

- Backend `.venv/bin/poetry run make check`: formatting/lint, 223 tests and application contract checks passed (22 new HTTP/permission tests).
- `backend/.venv/bin/python -m database.verify`: 54 acceptance groups passed on disposable PostgreSQL 18.6, including existing migration/registration/verification/session/recovery regressions and 013 role, tenant, pool, race, real HTTP and restricted-capability checks.
- `backend/.venv/bin/python -m database.verify_authorization`: final focused run passed eight groups, including real document-metadata lookup, foreign/missing denial before file-open/dispatch spies, actual unavailable-database 503 through the HTTP guard, verification/credential fencing and lock-observed concurrent membership/role/logout/reset/disablement. Prior-head upgrade, populated downgrade/re-upgrade and fresh-head catalog parity passed. Harness-owned containers were removed; persistent developer data was not used.
- Workflow `.venv/bin/poetry run make check`: formatting/lint, 65 tests and independent contract checks passed. Frontend Node 24 `npm run check`: typecheck/lint, 78 tests and consumer-drift check passed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate compatibility/export/consumer provenance passed. No public wire shape changed; no contract release was published.
- Strict OpenSpec validation, generated-backlog consistency, scoped local links/anchors and whitespace checks passed; other story records and historical migrations/releases were preserved.

## Review readiness and limits

All 11 tracked implementation tasks are complete. Story 013 remains In Review rather than Done because its full record/file acceptance extends to future endpoint delivery. Test-only routes use real restricted PostgreSQL and owner sessions but are absent from production OpenAPI. File-open and dispatch spies verify denial ordering; no actual download/storage endpoint, real client-session lifecycle or durable workflow service authentication is delivered. Synthetic upload/pre-login/account-action credential substitution does not establish future client lifecycle acceptance. Later endpoint stories must adopt the guard and provide their own evidence; none were marked complete.

Existing public health/discovery and sample diagnostics stay credential-free and account-database-independent. No UI behavior changed and no manual browser review is claimed. The new app capability is opt-in and no persistent environment was migrated. Next step is review of this change and its evidence; sync/archive requires a separate user request. No commit or push occurred.

## Spec sync — November 6, 2026

Synced all six added requirements from `enforce-organization-role-authorization` into the [maintained tenant boundary](../openspec/specs/tenant-identity-storage/spec.md), preserving its Purpose, seven prior requirements and scenarios. All delta requirement/scenario bodies match the maintained result; no pending spec differences remain for this delta. Strict validation passed for all 22 maintained specs and the active change; generated-backlog consistency, local links and scoped whitespace checks passed. This was a specification/documentation sync; runtime tests were not rerun.

The change remains active and story/task/index status stays In Review. Review and future record/file/client/workflow endpoint acceptance remain pending as documented above. No archive, commit, push or implementation-completion assertion was made by this sync.

## Archive — 2026-11-06

The user authorized archiving the completed authorization foundation after confirming that OpenSpec archival does not mark the broader backlog story Done. All four artifacts and 11/11 CLI-tracked tasks were complete; all six delta requirements matched the maintained tenant spec, so no additional sync was needed. Archived as [authorization foundation](../openspec/changes/archive/2026-11-06-enforce-organization-role-authorization/proposal.md). Relocation-sensitive artifact links and current callers were refreshed. Strict maintained-spec/archive validation, local links, active-change inventory, backlog consistency and scoped whitespace checks passed. Runtime tests were not rerun for this move/documentation-only operation.

Story 013 stays In Review with its recorded future record/file/client/workflow endpoint acceptance obligations. The implementation evidence above is preserved; no new completion assertion, commit or push occurred. Next work is downstream endpoint adoption and acceptance, through its own story workflow.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
