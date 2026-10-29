# Proposal

## Why

xSyncrAI-005 must provide a reviewed ERD and initial PostgreSQL DDL before migrations, account access, intake, and analysis persistence can be built consistently. The architecture's illustrative tables do not yet express the agreed global user identities, organization RLS, raw-versus-interpreted evidence boundary, or the storage interfaces required by xSyncrAI-016.

## What Changes

- Design global users identified by one email, separate credentials and sessions, and organization memberships; include organization-scoped foreign keys and row-level security with distinct owner, client, and worker access paths.
- Design immutable raw source occurrences separately from typed invoice, supplier, PO-line and receipt-line interpretations, retaining invalid/conflicting evidence and provenance.
- Specify exact decimal storage, scoped source identities, intake idempotency, immutable case revisions/batch snapshots, stable issues, scoped decisions and shared PO-line results.
- Define application/workflow ownership, restricted evaluation storage, role/grant boundaries, workflow leases, transaction invariants, indexes and a PostgreSQL verification matrix.
- During apply, deliver an ERD/data dictionary, reference DDL and rollback-only verification evidence; reconcile owning architecture/account documents and record 016 alignment proposals and review outcomes.
- This proposal does not create migrations, ORM models, auth endpoints, adapters, workers or a full Compose environment. Initial DDL is a design deliverable, not deployment to the developer's existing database.

## Capabilities

### New Capabilities

- `tenant-identity-storage`: Persistence contract for global account identities, organization memberships, tenant relationships and scoped database access.
- `evidence-case-storage`: Persistence contract for source occurrences, typed interpretations, provenance, reviewable conflicts, stable issues and decisions.
- `analysis-persistence`: Persistence contract for immutable analysis context, shared checks, result acceptance, durable dispatch and workflow execution ownership.

### Modified Capabilities

None. Existing credential-free diagnostic/runtime specifications remain unchanged. These new contracts describe the target storage design; 005 completion does not establish runtime implementation.

## Impact

Story: [xSyncrAI-005](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-005--design-the-ddl-and-ownership-model), currently To Do and Unassigned, with no formal dependencies. Sources: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), [fixture interfaces](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#17-open-dependencies), and [product boundary](../../../../docs/product/SyncrAI-MVP1-Features.md).

Apply adds `docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md` and reference SQL under `docs/architecture/ddl/`, updating relevant maintained design documents and the linked task. Story 006 owns Alembic and deployed roles; 008 owns HTTP vocabulary; 009 owns account policy; 019 owns evaluation tooling; 022/027 own intake mechanisms; 038–041/045 own runtime concurrency/recovery. No agreement with another story owner is implied by this proposal.
