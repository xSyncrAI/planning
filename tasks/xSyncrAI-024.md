# xSyncrAI-024 — Normalize structured records and source metadata

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [016](xSyncrAI-016.md) Done; [022](xSyncrAI-022.md) and [023](xSyncrAI-023.md) delivered/archived, In Review |
| OpenSpec change | [normalize-structured-evidence](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/proposal.md) |

## Objective and confirmed scope

Deliver the [024 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-024--normalize-structured-records-and-source-metadata) using the validated-byte handoff and fixture contract. On November 8, 2026 the user agreed to fixed versioned CSV schemas, EML-only saved emails and automatic post-validation normalization with persisted progress/restart recovery. TXT is unsupported in this adapter version; PDF extraction remains deferred.

The [design](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/design.md), [adapter requirements](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/specs/structured-evidence-normalization/spec.md), [fixture delta](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/specs/synthetic-fixture-inputs/spec.md), [environment delta](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/specs/local-development-environment/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/tasks.md) own the details. The plan preserves raw evidence, exact values, source references and invalid/conflicting records; pre-case invoice persistence avoids premature finalization. Security validation, normalization and later business outcomes remain distinct.

Experience reference: [New batch and source evidence](../mocks/index.html) and [walkthrough](../mocks/README.md). These simulate parsing; UI remains 054 and later evidence/review work. No blocking product question remains. Internal names and contract release classification are implementation details.

## Planning verification — November 8, 2026

Proposal, three spec deltas, design and 20-item implementation checklist created; CLI reports all four planning artifacts complete. `openspec validate normalize-structured-evidence --strict` and `openspec validate --all --strict` passed (25 items: this change and 24 maintained specs). `python3 scripts/render_backlog.py --check`, 66 scoped local links/anchors across eight files, artifact containment and scoped whitespace/`git diff --check` passed. Story acceptance, dependencies, status and owner are unchanged; the only index addition is 024's row.

Implementation and runtime acceptance are pending; no code, migration, persistent environment, commit, push, sync or archive is part of this proposal. Status remains To Do and Unassigned. Existing uncommitted deadline guidance is preserved. The maintained fixture spec/contract still describe TXT as open until the proposed delta and owning-document update are applied through the subsequent workflow; they are not silently treated as delivered behavior.

Next workflow after review: separately request xsyncrai-apply for `normalize-structured-evidence`.

## Apply progress — November 8, 2026

Implementation requested; story/task/index are In Progress, Unassigned. Task 1.1 is complete: draft app_0010 work/output schema, frozen catalog, guarded disposable downgrade, migration guide and focused verifier. `backend/.venv/bin/python -m database.verify_normalization` passed fresh and populated app_0009 upgrade/downgrade/re-upgrade, tenant policies/narrow grants, no case creation, evidence preservation and byte-for-byte legacy source/validation row preservation. Scoped Ruff checks passed. Docker Desktop was started after its socket was initially unavailable; verification used only harness-owned disposable PostgreSQL and removed it. No persistent target was migrated. Remaining helpers/adapters/consumer/HTTP/Linux/Compose acceptance are pending; no delivery-completion claim.

### Adapter and first integration verification

Progress is 13/20 implementation tasks complete. The draft now includes authority helpers/atomic publication, all fixed CSV/EML adapters, raw/typed/source-reference persistence, bounded isolated parsing and gated private reading. The initial consumer/inspection/Compose implementation is present but remaining outage/reset and final aggregate acceptance tasks stay unchecked.

Focused disposable database checks passed claim races, lease/token/tenant/fence rejection, retry delay, injected publication rollback, retry without duplicate records, every typed adapter, malformed-key raw retention and email citations. The non-root Linux check image passed 93 tests with one native-platform test skipped; its native counterpart passed on macOS. Backend `make check POETRY=.venv/bin/poetry` passed lint/format, 325 tests (10 Linux-only skips on macOS) and application contracts. One upstream FastAPI TestClient deprecation warning remains.

The first `scripts.verify_normalization_demo` run passed real ClamAV upload-to-normalization for four CSV schemas and EML, TXT/PDF/mapping outcomes, malware exclusion, persisted exact decimals/unknowns/Unicode citations, tenant denial and ordered replay after API restart, removing only its harness-owned project. HTTP candidate 6.0.0 and synchronized consumer snapshots passed aggregate contract checks; earlier releases are unchanged. Subsequent normalizer-owned client I/O bounds are under verification and require a final integration refresh. No final delivery assertion, persistent migration, commit, push, sync or archive occurred.

## Delivery ready for review — November 8, 2026

All 20 implementation tasks are complete. Story/task/index are **In Review**, Unassigned, linked to active change `normalize-structured-evidence`. Automatic Linux/Compose normalization persists fixed CSV and EML interpretations, original rows/header metadata, exact values/classifications and reproducible source references. Claims, sealed readers, bounded parsing/client I/O and atomic publication recover across outages/restarts. Batch inspection reports scoped progress independently of security validation; normalized invoices precede cases.

Final verification:

- Backend `make check POETRY=.venv/bin/poetry`: format/lint, 329 tests passed, ten Linux-only skips on macOS and application contracts. The non-root Linux `validation-check` build passed 97 tests; one native-platform test was skipped there and passed on macOS. One upstream FastAPI TestClient deprecation warning remains.
- `backend/.venv/bin/python -m database.verify`: 61 acceptance groups, 66 current business tables and current catalog checks passed. Focused `database.verify_normalization`, `database.verify_validation` and `database.verify_intake` passed. Normalization verification includes populated output downgrade/re-upgrade, legacy evidence/source/validation preservation, wrong-provenance rejection, atomic refusal for downstream-referenced sources, actual admission-update denial, claim races, client-I/O timeout/pool recovery and all typed round trips.
- `backend/.venv/bin/python -m scripts.verify_normalization_demo`: real ClamAV pipeline, every adapter/unsupported/deferred/mapping outcome, malware exclusion, exact decimals/unknowns/Unicode citations, anonymous/viewer/tenant boundaries, ordered replay after restart, storage/database/scanner outage recovery, expired actual parser claims and reset during blocked live publication passed; neighboring database/role sentinels survived. `scripts.verify_validation_demo` passed real scanner/security regressions, competing claims and active-reader reset. `scripts.verify_intake_demo --races-only` passed unfinished-transfer quiescence with the revised 180-second grace.
- Workflow `make check` passed 65 tests; frontend Node 24 `npm run check` passed 78 tests and consumer provenance. Local-development tests passed 324 cases. Its stale mode assertion now includes both existing API capability exports and explicitly checks their enclosing directory stays mode 700; production file permissions were not changed.
- HTTP candidate 6.0.0 and synchronized consumer snapshots passed aggregate contract checks; prior snapshots are unchanged. Strict OpenSpec, generated-backlog, scoped local link/anchor, artifact-containment and whitespace checks passed; the final tracking refresh repeats these checks.

The first extended integration run exposed a missing lock grant/RLS policy for the admission row. The completed fix gives only non-login `xs_gate` column-level `UPDATE(id)` plus an UPDATE policy with `WITH CHECK (false)`: row locking works while actual mutation is denied. Focused and real-Compose reruns passed.

Supported execution remains Linux/Compose with native diagnostics/staging available when the consumers are disabled. Batch inspection and the enabled consumer require explicit app_0010 upgrade; no persistent developer target was migrated or reset. Every database/Compose acceptance run used and removed its own disposable resources. No frontend 054 or business-analysis delivery is claimed. Maintained spec synchronization, delivery/contract review, archive, commit and push were not performed.

Next workflow: review the implementation and [runtime guide](../backend/INTAKE.md#structured-normalization-024), then separately request xsyncrai-sync or xsyncrai-archive as appropriate. No blocking implementation question or outstanding runtime acceptance check remains.

## Spec sync — November 11, 2026

Synced `normalize-structured-evidence` into maintained specs: created [structured-evidence-normalization](../openspec/specs/structured-evidence-normalization/spec.md) with its authored Purpose and 14 requirements; merged one modified/two added requirements into [local-development-environment](../openspec/specs/local-development-environment/spec.md), and the initial product TXT decision into [synthetic-fixture-inputs](../openspec/specs/synthetic-fixture-inputs/spec.md). Existing purposes, unrelated requirements and surviving scenarios are preserved. All 18 delta requirements match; reapplying the merge would change nothing. Strict validation passed all 25 maintained specs and the active change.

The change remains active at this sync checkpoint; archival follows under the same explicit user request. Story/task/index remain In Review, Unassigned. Prior runtime evidence and limitations are preserved; this documentation/spec operation does not rerun runtime tests or assert a separate delivery/contract review.

## Archive — November 11, 2026

Archived [normalize-structured-evidence](../openspec/changes/archive/2026-11-11-normalize-structured-evidence/proposal.md) as `2026-11-11-normalize-structured-evidence` under the user's explicit sync/archive request. All four planning artifacts and CLI-counted 20/20 implementation tasks were complete. All three delta capabilities already matched the synced maintained specs; no requirement or scenario was omitted. The original metadata and verification history are preserved, and relocation-sensitive artifact/task/current-caller links were refreshed.

Story/task/index remain **In Review**, Unassigned; archival records no additional delivery or HTTP-contract review. Strict validation passed all 25 maintained specs; archived coverage remains 18/18 requirements and 20/20 tasks. Active-change inventory is empty, and scoped local links/anchors, backlog consistency and whitespace checks passed. Runtime tests were not rerun for this spec/documentation-only operation; the prior acceptance evidence remains above. No commit, push or persistent migration occurred. Next action is any remaining delivery/contract review; no further workflow is started automatically.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
