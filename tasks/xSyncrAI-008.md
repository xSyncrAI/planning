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

## Follow-up: intake document mapping and citation semantics (proposed November 2, 2026)

OpenSpec change [`clarify-intake-document-mapping`](../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/proposal.md) (archived November 2, 2026; candidate 2.0.0 published and reviewed the same day for the scope below). It resolves 016 gap B1: no earlier release states how `IntakeOccurrence.document_ids` corresponds to submitted files.

- **Approved direction:**
  - one distinct document ID per admitted submitted file, in the order of the payload-equality file list;
  - admission establishes identity and mapping only, not scanning, validation, or permission to parse; partial admission is outside the guarantee;
  - identical ordered mapping on replay;
  - distinct entries for same-named or byte-identical files;
  - persistence mechanism left to 022 and 027.
- **Also clarified:** CSV `record` counts the header as record 1, so `INV-007` in the first data row is record 2. EML header and body offsets are code points into the exact stored value, and `text_raw` equals the slice. A repeated header is not cited by location and never silently selected.
- **User decisions (November 2):** 008 stays Done, with this tracked as a follow-up pending review; 016 stays In Progress until its separate alignment review; version 2.0.0 with a migration plan; publish as an unreviewed candidate.
- **1.2.0 review evidence, reported and not approved:** the 1.2.0 manifest state is `candidate`. The 011 task records "candidate 1.2.0 awaits review", and its archive entry records only the user's choice to sync and archive the story. No release review is recorded for 1.2.0 or 1.1.0; only 1.0.1 has a recorded review (HTTP guide).
- **Implemented (working sources only):**
  - descriptions on `IntakeOccurrence`, `CsvLocation`, `EmlLocation`, and `EvidenceReference`;
  - `uniqueItems` on `document_ids`;
  - validators for distinct document IDs and the EML code-point slice length;
  - three CSV examples corrected to record 2;
  - new `intake-mapping.json` (10 cases) and `citations.json` (16 cases) with `check.py` checkers, required for releases after 1.2.0;
  - 31 new backend tests.
- **Compatibility:** the comparator flags `IntakeOccurrence` (`uniqueItems`) as breaking, and validators narrow `EvidenceReference` without changing its shape. This is safe for receivers and incompatible for senders and producers ([assessment](../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/design.md#compatibility-assessment-implementation-november-2-2026)). The release is a major with a [migration plan](../backend/contracts/migration-plans/2.0.0.md). No delivered business-component user exists, and 2.0.0 introduces no `/api/v2`.
- **Verification after publication:** aggregate contracts, backend (184 tests), workflow (65 tests), and frontend (28 tests plus the consumer check) all PASS. 1.0.0–1.2.0 bytes and earlier consumer copies are unchanged, and the 2.0.0 application and workflow snapshots are byte-identical to 1.2.0. Two publication-tooling defects were found before publishing and fixed with tests: consumer sync of the migration plan, and the workflow consumer's example requirement ([details](../backend/contracts/VERIFICATION.md)).
- **Review (November 2, 2026, commit [`7ce65d1`](https://github.com/xSyncrAI/planning/commit/7ce65d1fcfe974084cea2a2fdf6257c10d63054f)):** the user accepted the ordered document mapping and replay contract, the CSV and EML citation conventions, and the associated release and consumer tooling. The review was code and artifact inspection; the reviewer did not rerun the service suites, so the executed results above remain the pre-review publication evidence. Runtime intake, persistence, and retries, and the registration (1.1.0) and verification (1.2.0) functionality the release inherits, are not approved by this review. The immutable 2.0.0 manifest keeps its original `candidate` state.
- **Archive (November 2, 2026):** archived as [`2026-11-02-clarify-intake-document-mapping`](../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/proposal.md) with 13/13 tasks. Its 11 added requirements were synced into the maintained [business API specification](../openspec/specs/business-api-contracts/spec.md), preserving its 8 existing requirements and Purpose (19 total, strict validation passed). 008 stays Done. The 1.1.0 and 1.2.0 reviews stay separate, and runtime intake, persistence, and retries remain unimplemented. 016 records its own acceptance of 2.0.0 in its task.
