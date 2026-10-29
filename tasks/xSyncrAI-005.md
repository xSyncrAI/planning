# xSyncrAI-005 — Design the DDL and ownership model

| Field | Value |
| --- | --- |
| Status | Done (reviewed reference design; archived) |
| Phase / scope | Phase 1 / MVP 1 core |
| Owner | Unassigned |
| Dependencies | None in backlog; interface coordination with 006/008/009/016/019 and downstream intake/analysis stories |
| OpenSpec change | [`design-postgresql-ownership-model`](../openspec/changes/archive/2026-10-29-design-postgresql-ownership-model/proposal.md) (archived) |

## Objective

Deliver the reviewed ERD and initial PostgreSQL DDL required by [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-005--design-the-ddl-and-ownership-model). Apply produces design/reference SQL and isolated verification, not migrations or runtime features.

## Confirmed direction

- Raw source records are separate from typed invoice/supplier/PO/receipt interpretations.
- Organization-scoped foreign keys, application authorization and database RLS protect tenant access.
- One email identifies one global user; organization memberships carry independent roles/access. Application users do not require PostgreSQL logins.

The [design](../openspec/changes/archive/2026-10-29-design-postgresql-ownership-model/design.md) records proposed defaults, rationale and 016 interface crosswalk; [specifications](../openspec/changes/archive/2026-10-29-design-postgresql-ownership-model/specs/) own requirements and [tasks](../openspec/changes/archive/2026-10-29-design-postgresql-ownership-model/tasks.md) own apply progress. Proposed numeric limits, source namespaces, email normalization and role/helper details remain reviewable; no agreement with other owners is implied. 008 owns API vocabulary, 009 account policy and 006/019 deployed evaluation isolation.

## Delivered design

The [data model/ERDs and 488-column dictionary](../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md), [ordered reference DDL](../docs/architecture/ddl/README.md) and [verification evidence](../docs/architecture/ddl/VERIFICATION.md) cover 51 tables across app/workflow/evaluation. Maintained architecture/account documents link the model. The existing development database remains unchanged; 006 still owns migrations and deployed service roles.

## Apply verification — October 29, 2026

- Clean PostgreSQL 18.6 schema load in a disposable, network-isolated tmpfs container: passed.
- `verify.sql`: 75 passing SQL/access/storage assertions; main fixtures rolled back.
- `verify-concurrency.py`: 5 passing checks for simultaneous code consumption/finalization, resend counters, competing versions and revoked access.
- Column/constraint dictionary regenerated from the loaded PostgreSQL catalog; verified file fingerprints recorded with evidence.
- Read-only inspection of the existing `xsyncrai` database: 0 app/workflow/evaluation schemas; no DDL or fixture writes there.
- Disposable tmpfs container removed after checks; persistent PostgreSQL remains healthy.
- Strict change/all validation: 7 items passed; backlog matches JSON; 13-file link/anchor/whitespace check clean; verified SQL fingerprints match evidence; `git diff --check` clean.

OpenSpec apply progress: 17/17 tasks complete. User ERD/DDL review and archival authorization were recorded October 29, 2026; cross-story alignment remains pending in the crosswalk. Owner remains Unassigned to match the backlog.

User ERD/DDL review closes OpenSpec task 4.3. The [interface crosswalk](../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md#016-interface-crosswalk-and-review-gate) records proposals; no other owner alignment is claimed and 016 is unchanged. HTTP authorization/pooling, code delivery/throttling, safe-file processing, reviewer applicability, workflow recovery and held-out tooling remain downstream work. The review and archive request authorize finalizing 005; 006 is a separate workflow.

## Proposal verification

Proposal created October 29, 2026:

- `openspec validate design-postgresql-ownership-model --strict`: valid; all four planning artifacts complete.
- `openspec validate --all --strict`: 7 items passed, 0 failed.
- `python3 scripts/render_backlog.py --check`: Markdown matches unchanged JSON; 005 remains To Do/Unassigned.
- Local Markdown links/anchors and whitespace check: 8 files, 0 issues; `git diff --check` clean.

The proposal itself changed no runtime/database behavior; reference SQL and isolated verification were subsequently delivered by apply as recorded above.

## Review and archive — October 29, 2026

The user reviewed the documents and requested archival, then selected specification sync. All 17 tasks are complete. Three new maintained specs (23 requirements) were synced and compared against every delta before archival. Eight maintained specs passed strict validation. Cross-story interfaces retain their pending-owner status; 016 is unchanged. Migrations/deployed roles remain 006 work; no database rollout, commit or push was performed.

Post-archive checks: `openspec validate --all --strict` passed 9 items; backlog regeneration/check and whitespace checks passed. Archived/main spec content matches, local links/anchors resolve, and no live links target the old active path. Active inventory now contains only the separate 016 change.
