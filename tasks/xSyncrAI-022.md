# xSyncrAI-022 — Implement owner batches and file staging

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-006 and xSyncrAI-008 Done; xSyncrAI-013 In Review, authorization foundation delivered |
| OpenSpec change | [implement-owner-batches-file-staging](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/proposal.md) |

## Objective and decisions

Deliver the [022 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-022--implement-owner-batches-and-file-staging): authenticated organization-owned batch creation, private generated-key file staging and visible intake state. The user confirmed whole-request admission on November 6, 2026: staging failure returns no successful partial occurrence; later validation remains per document.

The [design](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/design.md), [intake spec](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/specs/owner-evidence-intake/spec.md), [demo reset delta](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/specs/demo-environment/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/tasks.md) own details. The implementation follows bounded multipart uploads, terminal failed keys, short authorization transactions, explicit owner-authorized cleanup and recoverable reset before demo writes. Legacy document ordinals remain unknown rather than fabricated. No blocking product questions remain.

Experience references: [New batch mock](../mocks/index.html) and [walkthrough](../mocks/README.md), covering batch name, ordered file selection/filename preview and truthful staging state. UI delivery stays with 054, scanning/type validation with 023, normalization with 024. No analysis or payment authority is introduced. Real intake authorization evidence contributes to 013 without declaring its broader acceptance complete.

## Delivery and verification — November 6, 2026

Implemented organization-scoped batch creation/inspection, guarded incremental uploads, private generated storage keys, durable whole-request admission and ordered replay, app_0008 persistence/RLS/audit, explicit cleanup, and demo file/database reset recovery. [The intake guide](../backend/INTAKE.md) owns setup, bounds, wire behavior, recovery and downstream handoff. Contract candidate 3.0.0 and consumer snapshots are published; its [migration note](../backend/contracts/releases/3.0.0/migration-plan.md) explains the typed inspection response following immutable candidate 2.4.0. Publication awaits review.

- Backend `make check` passed formatting/lint, 238 tests and application contract checks; the final expanded backend run passed 241 tests and scoped lint. Aggregate `scripts/contracts.py check` passed live exporter, compatibility and consumer provenance checks.
- `backend/.venv/bin/python -m database.verify` passed 59 acceptance groups on disposable PostgreSQL 18.6, including baseline migration/account/session/recovery/authorization regressions and intake. The final focused `database.verify_intake` run additionally passed concurrent initial/replay admission, logout/expiry/credential/user/membership fences, timeout, cleanup, restart mapping and populated/fresh migration checks.
- The final demo wrapper/evidence regression run passed 313 tests, including interruption after each file removal. `backend/.venv/bin/python -m scripts.verify_intake_demo` passed normal real upload/reset and interruption before/after file removal. Its `--races-only` run passed restarted API, unknown files, symlinks, wrong target, neighbor sentinels and stopping a live transfer before reset admission. Both created and removed only their own Compose projects.
- Workflow `make check` passed 65 tests and contract checks; frontend Node 24 `npm run check` passed typecheck/lint, 78 tests and contract provenance checks.
- Strict change validation, generated-backlog consistency, scoped local links/anchors and whitespace checks passed. Runtime input used synthetic bytes only; no evaluation/held-out material was submitted.

## Review readiness and limits

All 19 implementation tasks are complete; refreshed CLI apply state is `all_done`. The API slice is delivered for review. UI delivery stays with 054; no browser appearance review is claimed. Candidates remain unscanned/staged, with no parser, preview/download, case or analysis route. The full fixture-rendering setup harness was not run because `synthetic/.venv` is absent; the isolated demo acceptance used normal `accounts` onboarding plus explicit synthetic HTTP uploads, while prepare-only setup behavior retains unit coverage. Persistent developer targets were not migrated or reset.

Story/task/index are In Review and Unassigned; 013 remains In Review with its broader future endpoint obligations. Next workflow is review, followed by a separately requested sync/archive. No archive, commit or push occurred.

## Spec sync — November 6, 2026

Synced `implement-owner-batches-file-staging`: added nine requirements and its Purpose to [owner evidence intake](../openspec/specs/owner-evidence-intake/spec.md), and merged three reset requirements into [demo environment](../openspec/specs/demo-environment/spec.md). All 12 delta requirement/scenario bodies match the maintained result; the demo Purpose and 29 untouched requirements are preserved verbatim. No pending differences remain for these deltas.

Strict validation passed for all 23 maintained specs and the active change; backlog consistency, scoped links/anchors and whitespace checks passed. This operation changed specifications and this task note only; runtime checks were not rerun and existing delivery evidence/limitations remain above. The change stays active and story/task/index stay In Review. Review and a separately requested archive are next; no archive, commit, push or new implementation-completion assertion occurred.

## Archive — November 6, 2026

The user authorized archival after the readiness assessment and spec sync. Archived as [2026-11-06-implement-owner-batches-file-staging](../openspec/changes/archive/2026-11-06-implement-owner-batches-file-staging/proposal.md) with all four artifacts and CLI-tracked 19/19 tasks complete. Both delta capabilities already matched maintained specs (nine intake requirements and three reset modifications), so no additional sync was needed. Relocation-sensitive archive/task links were refreshed and original verification evidence is preserved.

Strict maintained-spec/archive validation, scoped links/anchors, active-change inventory, backlog consistency and whitespace checks passed. Runtime tests were not rerun for this archive/documentation-only operation. Story/task/index remain In Review with the recorded review and fixture-renderer limitations; archival makes no additional completion or contract-review assertion. No commit, push, deployment or persistent-environment migration occurred. Next work is any remaining delivery review and the separately scoped downstream intake stories.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
