# xSyncrAI-023 — Validate and quarantine uploaded files

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [xSyncrAI-022](xSyncrAI-022.md): delivered and archived, still In Review |
| OpenSpec change | [validate-quarantine-uploaded-files](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/proposal.md) |

## Objective and decisions

Deliver the [023 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-023--validate-and-quarantine-uploaded-files) on the existing whole-request admission foundation. The user confirmed a separate automatic background validator with persistent per-file progress, restart recovery and fail-closed scanner dependency handling on November 6, 2026. Preserve document identities and ordered replay; validation does not imply normalization or reconciliation.

The [design](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/design.md), [validation delta](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/specs/evidence-validation/spec.md), [environment delta](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/specs/local-development-environment/spec.md) and [implementation tasks](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/tasks.md) own details. The implemented Linux/Compose consumer, restricted profiles and structural resource bounds are ready for delivery review; pypdf 6.21.4 is locked and verified. No blocking scope or implementation question remains.

Experience reference: [New batch validation progress](../mocks/index.html) and [walkthrough](../mocks/README.md). Real UI remains 054; fixed mock matching/clearance is not validation evidence. Preserve 022 decimal admission bounds rather than the mock client's MiB calculation. Normalization remains 024 and analysis workers remain 039/045.

## Planning verification — November 6, 2026

Planning artifacts and task/index created; story remains To Do and Unassigned. Strict change validation, generated-backlog consistency, scoped local links/anchors, artifact containment and whitespace checks passed. All four CLI planning artifacts are complete; implementation checklist remains unchecked. No application implementation, runtime tests, persistent migration, commit, push or archive occurred. Existing 022 review status is preserved. Next workflow after plan review: separately requested xsyncrai-apply.


## Apply progress and design pause — November 7, 2026

Implementation requested. Story/task/index are In Progress and Unassigned; 1/16 implementation tasks complete. Added explicit app_0009 migration, reviewed catalog snapshot and disposable verification harness plus migration/rollback documentation. Draft private reader, strict scanner adapter, structural profiles, parser runner and regression tests are present but not connected to API startup, uploads or inspection. No persistent developer environment was migrated. Remaining tasks stay unchecked.

Verification: `backend/.venv/bin/python -m database.verify_validation` passed concurrent claims, retry timing, organization/lease/token fences, narrow grants, outcome audit, populated app_0008 upgrade/downgrade/re-upgrade and fresh-head catalog checks on harness-owned disposable PostgreSQL. Scoped Ruff formatting/lint, strict OpenSpec validation, generated-backlog consistency and whitespace checks passed. Focused validation tests passed 16 cases with the known isolated-parser test explicitly deselected; the full focused run has 16 passes and one failure. Aggregate service/contract/real-scanner/Compose acceptance remains pending; no implementation-completion claim is made.

Blocking implementation finding: macOS Python rejects the design's 256 MiB RLIMIT_AS setting with `ValueError: current limit exceeds maximum limit`. A network-only Seatbelt diagnostic succeeds only when that limit is omitted; the stronger file-read Seatbelt profile additionally aborts startup (exit -6). No fallback that removes the bounds or sandbox is enabled. Linux parser isolation and real-scanner acceptance remain unverified. Apply is paused under the underlying skill's design-issue rule, pending agreement on a revised supported execution model. Recommended next step: revise the plan so resource-limited Linux/Compose hosts automatic validation while native host startup retains diagnostics; then resume apply. No design/spec revision, archive, commit or push occurred in this pause.


## Approved execution revision — November 7, 2026

The user accepted Linux/Compose for validation with native host diagnostics preserved. Proposal, design, environment delta and parser task now state that supported execution model. Native host staging remains private/unvalidated; explicit unsupported validation enablement must fail configuration. This supersedes the design pause above and authorizes resuming the existing apply workflow. No safety bounds were removed.


## Resumed implementation and verification — November 7, 2026

The approved Linux/Compose revision is implemented in the draft. Automatic API-lifespan consumption, validation-gated private access, optional inspection metadata, separate readiness, scanner startup, bounded shutdown and contract candidate 4.0.0 are present. Candidate 4.0.0 uses a new major/migration note because the conservative checker classifies optional response additions as breaking; previous releases remain immutable. No normalization, preview/download, finalization, analysis or payment authority was added.

Progress is 5/16 tasks complete: migration, private validated access, isolated parser execution, contract publication and cross-service/documentation checks. Remaining tasks retain their unchecked status; code presence is not acceptance evidence.

Verification:

- `docker build -f backend/Dockerfile --target validation-check -t xsyncrai-023-validation-check .` passed 28 focused tests as non-root UID 10001 in Linux. This includes all four isolated profiles, active-PDF rejection, real seccomp denial of network/file/process access, the 256 MiB memory cap, CPU/output limits, deadline termination and reaping. Trusted UTF-8 codecs are preloaded before sandbox lock. One upstream FastAPI TestClient deprecation warning was observed.
- Backend `make check` passed format/lint, 264 tests and application contracts, with two then-existing Linux-only tests skipped on macOS. Subsequent added optional-field coverage passed independently; the final Linux stage includes all 28 focused tests. This is not an aggregate database or Compose acceptance claim.
- Workflow `make check` passed 65 tests and contracts. Frontend Node 24 `npm run check` passed typecheck/lint, 78 tests and contract provenance. Aggregate `scripts/contracts.py check` passed with candidate 4.0.0 and synchronized consumer snapshots.
- Demo account/wrapper tests passed 308/309 initially; the remaining assertion was updated for scanner startup and the focused wrapper rerun passed 99/99. Database account tests were unchanged. The sandbox-blocked first wrapper run is not counted as implementation evidence.
- Strict OpenSpec validation, generated-backlog consistency, 31 scoped local links/anchors and whitespace checks passed.

External verification blocker: Docker builds and BuildKit test execution work, but ordinary new containers remain in Created state. A bounded cached `postgres --version` launch also timed out after 20 seconds, independently of the validator image. All six task-created probe containers were removed; existing developer services, databases and volumes were not restarted, migrated or reset. The user has been asked to check Docker Desktop. Real ClamAV clean/EICAR, aggregate/focused database reruns, actual upload-to-validation, concurrency/restart and reset acceptance remain pending. The Linux parser design blocker above is resolved; apply is now paused only pending ordinary container launch recovery and remaining integration work. Story/task/index remain In Progress. No commit, push or archive occurred. Resume this same apply change once Docker can start disposable containers.


## Final verification refresh — November 7, 2026

Docker recovery removed the external launch blocker. Final backend `make check` passed format/lint, 279 tests and application contracts (five Linux-only tests skipped on macOS). The final non-root Linux `validation-check` image passed all 43 focused tests, including kernel-sealed snapshots, network/file/process/filesystem-mutation denial, memory/CPU/output bounds, deadline reaping, every supported profile and pending-outage inspection. One upstream FastAPI TestClient deprecation warning remains.

`database.verify` passed 60 acceptance groups against the finalized app_0009 catalog; `database.verify_validation` passed invalid transitions, capability/tenant fences, concurrent claims, retry/expiry, historical/unadmitted exclusions and fresh/populated upgrade/downgrade/re-upgrade. The standalone `database.verify_intake` also passed its fresh/populated migration and intake suite. Its session-expiry fixture now expires at the current clock rather than backdating before a newly created session.

Real `scripts.verify_validation_demo` acceptance passed all four profiles, clean/EICAR discrimination, safe rejection reasons, sanitized scanner provenance, decimal file/count/aggregate limits with no partial admission/work, ordered replay before/after restart, tenant denial, scanner outage/recovery, pending-file feedback, owner-authorized cleanup retention and competing expired in-flight claims. The final command exited successfully after live-reader reset quiescence and removed only its harness-owned project.

`localdev` account/wrapper/evidence tests passed 314 cases. The full `scripts.verify_intake_demo` proved normal and before/after-removal reset recovery and neighbor preservation; its last held-transfer fixture originally finished naturally before the new 75-second shutdown grace. After holding it longer, `--races-only` passed restarted API, unknown files, symlinks, wrong-target and actual unfinished-upload quiescence checks. No reset protocol requirement was removed.

Workflow `make check` passed 65 tests; frontend Node 24 `npm run check` passed 78 tests. Consumer contract checks were refreshed successfully for final candidate 5.0.0, whose migration note documents the explicit 503 readiness response; aggregate contract checks passed. All earlier candidates remain immutable. Strict OpenSpec validation, generated-backlog consistency and scoped links/whitespace passed and will be checked once more after final tracking updates. All database/Compose checks used harness-owned disposable resources; persistent developer targets were not migrated or reset.


## Delivery ready for review — November 7, 2026

All 16 tracked implementation tasks are complete. Story/task/index are **In Review**, Unassigned; the active change remains `validate-quarantine-uploaded-files`. The Linux/Compose validator automatically scans and structurally validates admitted files with sealed byte identity, persistent per-file states, bounded isolated parsing, retry/restart recovery, narrow service authority and stale-token fences. Inspection reports safe reasons, including live dependency outages for pending files. Normalization, client intake, frontend 054, previews/downloads and business analysis remain outside this delivery.

Final acceptance commands exited successfully: backend `make check` (279 passed, five Linux-only skips); non-root Linux `validation-check` build (43/43 passed); aggregate `database.verify` (60 acceptance groups); standalone `database.verify_validation` and `database.verify_intake`; `scripts.verify_validation_demo` (real ClamAV, every format, spoofing/HTML rejection, provenance, limits, replay, tenant denial, outages/restart, cleanup retention, competing in-flight claims and live-reader reset); and `scripts.verify_intake_demo --races-only`. The earlier full intake-demo run proved all three normal/interrupted-removal recovery points and neighbor sentinels; the final race run verified unfinished-transfer shutdown with its corrected hold duration. Localdev account/wrapper/evidence tests passed 314 cases. Workflow/frontend checks and final 5.0.0 consumer provenance passed as recorded above. Strict OpenSpec, backlog, scoped links/anchors and diff checks passed.

The native macOS isolation limitation is intentional: native diagnostics/staging remain available with validation disabled; Linux/Compose enforces the approved bounds. The only observed test warning is an upstream FastAPI TestClient deprecation. No browser UI delivery is claimed. Maintained specs await a separately requested sync/archive after review; no blocking implementation questions or outstanding acceptance checks remain. All temporary database/Compose projects were removed; persistent developer targets were not migrated or reset. No commit, push or archive occurred. Next workflow: delivery review, then separately requested xsyncrai-sync or xsyncrai-archive.


## Spec sync — November 7, 2026

Synced `validate-quarantine-uploaded-files` into maintained specifications: created [evidence-validation](../openspec/specs/evidence-validation/spec.md) with its delta Purpose and nine requirements; merged two modified and two added requirements into [local-development-environment](../openspec/specs/local-development-environment/spec.md). The existing environment Purpose, ten unrelated requirements and surviving scenarios are preserved. No requirements were removed or renamed, and no TBD Purpose remains.

Strict validation passed all 24 maintained specs and the active change. Semantic coverage/idempotency, backlog consistency, scoped links and whitespace checks passed; all 13 delta requirement/scenario bodies match maintained specs. This sync changes maintained specs and this note only; runtime tests were not rerun, and prior delivery evidence/limitations remain above. Story/task/index remain In Review and Unassigned; the change stays active. Delivery review and a separately requested archive are next. No archive, commit, push or new implementation-completion assertion occurred.


## Archive — 2026-11-07

The user requested archival after delivery readiness and spec sync. Archived [validate-quarantine-uploaded-files](../openspec/changes/archive/2026-11-07-validate-quarantine-uploaded-files/proposal.md) with all four artifacts and CLI-tracked 16/16 tasks complete. Both delta capabilities already matched maintained specs (nine evidence-validation additions and two modified/two added environment requirements), so no further sync was needed. Relocation-sensitive artifact/task links were refreshed, and original delivery evidence and limitations are preserved above.

Post-archive checks passed: all 24 maintained specs and 26 archived task records validated strictly; all 13 delta requirement/scenario bodies still match maintained specs; scoped links/anchors, empty active inventory, backlog consistency and whitespace checks passed. Runtime tests were not rerun for this archival/documentation-only operation. Story/task/index remain In Review and Unassigned; archival adds no contract-review or implementation-completion assertion. No commit or push occurred. Next work is any remaining delivery/contract review or a separately scoped story.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
