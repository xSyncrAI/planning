# xSyncrAI-008 — Define shared HTTP contracts and errors

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-004, xSyncrAI-005 — both Done |
| OpenSpec change | [define-shared-http-contracts](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/proposal.md) |

## Objective and scope

Plan the [008 contract foundation](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-008--define-shared-http-contracts-and-errors): versioned live API snapshots, reusable planned business schemas, common conventions/correlation and independent compatibility checks. Preserve diagnostic bodies and keep authentication policy, full endpoint implementation, graph internals and workers in their owning stories.

The [design](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/design.md), [requirements](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/specs/shared-http-contracts/spec.md), [business requirements](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/specs/business-api-contracts/spec.md), and [implementation checklist](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/tasks.md) own details. Proposed wire choices include exact decimal/revision strings, separate stale/current/history fields and distinct transport correlation versus logical request/retry identity. Planned schemas remain separate from delivered API routes.

The 016 M2/M7/M9 mapping is an explicit handoff deliverable; this proposal does not assert its owner's agreement or update 016's status. Session transport remains 009 and complete graph payloads remain 043. Only tooling patch versions and small check-entry-point locations remain deferrable implementation choices.

## Verification and handoff

Delivered versioned live snapshots and the separately planned business foundation, exact scalar/state/retry conventions, correlation headers and independent release/consumer checks. Current immutable candidate is **1.0.1** (1.0.0 retained; patch adds valid Swagger examples only). See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md), [candidate manifest](../backend/contracts/releases/1.0.1/manifest.json), and [verification evidence](../backend/contracts/VERIFICATION.md).

Backend checks passed with 123 tests; workflow 63; frontend 28 plus 1 consumer check test. Aggregate parity/digests, semantic and schema examples, compatibility/version refusal, live Compose-to-release parity, real browser correlation/success/failure, both Swagger pages and the existing host launcher passed. Planned schemas do not implement protected business endpoints or workers; 016 owner agreement is still outstanding and its status is unchanged.

All 12 tasks are complete. Isolated containers, network and two evidence volumes were removed; host processes stopped cleanly. Strict OpenSpec validation, Markdown file-target checks, generated backlog consistency and whitespace checks passed. User reviewed the delivered scope and authorized archival on November 1, 2026. Both delta specifications were synced and strictly validated before archiving. No developer database migration, commit or push occurred.

## Review and archive

Archived November 1, 2026 as [2026-11-01-define-shared-http-contracts](../openspec/changes/archive/2026-11-01-define-shared-http-contracts/proposal.md), with all 12 tasks complete. Maintained [shared HTTP](../openspec/specs/shared-http-contracts/spec.md) and [business API](../openspec/specs/business-api-contracts/spec.md) specifications contain all 16 requirements. Aggregate contract checks and strict change/spec validation passed again during archival. Release artifacts remain immutable; 016 owner agreement remains pending.
