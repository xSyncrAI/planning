# xSyncrAI-054 — Build batches and evidence-library pages

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [022](xSyncrAI-022.md), [023](xSyncrAI-023.md), [025](xSyncrAI-025.md): In Review; [027](xSyncrAI-027.md), [051](xSyncrAI-051.md): Done |
| OpenSpec change | [build-batches-evidence-pages](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/proposal.md) |

## Objective and confirmed scope

Implements [054 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-054--build-batches-and-evidence-library-pages) as persistent Batches, batch detail and Evidence library, including the missing authorized collection reads. On November 11, 2026 the user accepted Create batch → Upload → Monitor validation → Finalize intake → Browse/open evidence, adapting the mock's sample-run/case actions to real intake actions. Ready means finalized intake, with explicit terminal-failure exclusions and retained history; no case or reconciliation outcomes are fabricated.

Relevant reference flows: [mock Batches, New batch/progress and Evidence library](../mocks/index.html), [walkthrough](../mocks/README.md). Existing mutation/content security and normalization boundaries remain authoritative. See [design](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/design.md), [spec deltas](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/specs/) and [implementation checklist](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/tasks.md) for details rather than duplicating contracts here.

## Verification

Executed November 12, 2026 against synthetic data and harness-owned disposable targets:

- Backend `make -C backend check POETRY=.venv/bin/poetry`: lint/format, 361 tests and local contracts passed; 10 platform-specific skips on macOS. Scanner socket tests passed after rerunning with localhost permission.
- Frontend `npm run check`: typecheck, lint, 94 component/session/API tests and local contract checks passed. Intake coverage includes ordered same-name upload retry, malformed responses, explicit exclusion, proof/session errors, stale scope disposal, viewer controls, hidden-page polling and safe content handling. `npm run build` passed; Vite reports a roughly 626 kB main chunk advisory.
- `backend/.venv/bin/python -m database.verify_collections`: scoped pagination/cursor/filter bounds, equal-time ordering, existing read grants/RLS, admitted-only records, bounded query plan and reconnect persistence passed. No migration, new grant or backfill was needed.
- `database.verify_finalization`: existing acceptance plus real HTTP owner/reviewer/viewer collection reads and included/excluded membership passed. `database.verify_intake` and `database.verify_content` passed their upload/retry/revocation, exact-byte/integrity, scope and resource-lifecycle regressions.
- `backend/.venv/bin/python scripts/contracts.py check`: synchronized additive candidate 7.1.0 passed; immutable historical snapshots are preserved. Candidate publication is not review approval.
- `backend/.venv/bin/python -m scripts.verify_intake_workspace`: real browser/ClamAV/Linux-parser flow passed create/upload, interrupted scanner availability/recovery, mixed validation, explicit exclusion/finalization, reload persistence, inert email preview, CSV download, foreign denial, real sign-out cleanup and viewer read-only inspection. The final expanded run also passed verified PDF preview, keyboard file selection, visible scanner-unavailable feedback/recovery and disposal of a held real content response across an organization switch. All owned test resources were removed.

## Review and limitations

The user-approved mock adaptation uses intake actions and real persisted state; no case/analysis/clearance outcomes are fabricated. [Design](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/design.md) owns retry, content lifecycle and API decisions. All 15 [implementation tasks](../openspec/changes/archive/2026-11-12-build-batches-evidence-pages/tasks.md) are complete. [Desktop and 390-pixel screenshots](evidence/xSyncrAI-054/README.md) were visually inspected; controls remain readable without horizontal overflow. Strict OpenSpec validation, backlog consistency, local target/anchor checks and git diff --check passed. The delivered change was archived at the user’s request after the recorded acceptance checks.

The 022/023/025 prerequisite review states remain unchanged. Persistent developer databases were not migrated or reset. No deployment, commit or push occurred. Sync and archive results are recorded below; contract candidate review/publication state is unchanged.

## Specification sync and archival

On November 12, 2026 the user requested specification sync and archival after delivery. Synced three collection requirements into [owner-evidence-intake](../openspec/specs/owner-evidence-intake/spec.md), created [owner-intake-workspace](../openspec/specs/owner-intake-workspace/spec.md) with eight requirements, and merged three [workspace-navigation](../openspec/specs/workspace-navigation/spec.md) requirements. Existing purposes, unrelated requirements and prior scenarios were preserved; every delta block was compared against its maintained counterpart before archival.

All 28 maintained specs passed standard validation. Strict validation passed for the change and both intake capabilities. The navigation destination requirement retains a nonblocking length warning (>500 characters); its approved content was preserved rather than split during sync. All four artifacts and 15 implementation tasks were complete.

Archived artifacts and visual/verification evidence are retained at the links above. Story/task/index are Done based on delivered acceptance evidence and the explicit archival request; prerequisite review statuses are unchanged. Archive links, active-change inventory, backlog consistency and local diff/link checks were verified. No further workflow was started.

## Upload-picker regression — November 17, 2026

During the user's current-build test, Chrome's native picker returned foreground
focus before delivering its file-change event. Immediate session revalidation
remounted the intake form, dropping the selection and leaving Upload files disabled.
Reproduced the selected-file loss with a regression test before fixing it.

Foreground rechecks now coalesce on the next event-loop task so native selection
can be captured first. An in-memory, runtime-scoped pre-submit selection survives
only the same user/session/organization/role/path/authority epoch. Logout, failed
revalidation, replacement identity/session, revocation, navigation and organization
changes release the File references; submission clears the draft before transport.
Session checks, expiry, private-route disposal and server authorization remain in
place. No file data is persisted in Redux, local storage or session storage.

Verification: frontend `npm run check` with Node 24 passed typecheck, lint,
**138 tests** and consumer contract checks. The production frontend image rebuilt
and only the existing `xsyncrai-local` frontend container was replaced. In native
Chrome, selected the three synthetic `output/manual-upload-test/valid/` files,
confirmed their names persisted and Upload files enabled, then submitted them to
the user's existing `test_1` batch. The UI showed one admitted transfer, all three
security checks succeeded, CSV/EML normalization succeeded and PDF extraction was
explicitly deferred. Left intake unfinalized for the user to continue testing.
No database reset, other service restart, OpenAI call, commit or push was needed.

## Late native-picker result follow-up — November 19, 2026

The guided product walkthrough exposed a remaining event-order gap: choosing
multiple files through Finder/Open lost the selection, while drag/drop worked.
The [follow-up record](evidence/xSyncrAI-054/picker-regression-2026-11-19.md)
documents the detached-input reproduction, scoped native listener correction and
verification limits. This restores the existing Supported selection requirement;
the original delivered story and archive retain their Done status and evidence.

Two additional UI event-order regressions fail against the original production
source. The candidate passes frontend typecheck/lint, **164 tests**, consumer
contracts and production build. Session revalidation and authority changes remain
enforced. The standalone browser harness could not launch Chromium in the author's
Linux environment. Hao subsequently supplied an independent review of exact head
`a84b5f09dc6505e839e8c81f6c02149ab66e2b78`: no blocking findings; all checks and
both browser-harness scenarios reproduced. Actual Finder multi-selection in Chrome
passed on the candidate while the old frontend control failed. App switching,
Cancel, explicit upload and Chrome drag handling also passed. The reviewer rebuilt
only the demo frontend; other services, existing data, policy and providers were
preserved. See the follow-up record for evidence locations, control methodology
and non-blocking observations. [PR #11](https://github.com/xSyncrAI/planning/pull/11)
is ready for merge; the author's completion update changes records only.


## Corrective follow-up — file-preparation disclosure (review complete, November 20, 2026)

A reproduced missing-PO fixture exposed an intake dead end: security-valid reference CSVs with no data rows fail normalization, yet their batch can be finalized and cannot then start analysis or accept replacement uploads. The UI now names failed/deferred files before finalization and in confirmation, explicitly explains that they cannot be removed/excluded from this batch, and describes a new batch with corrected files or supported formats. Unfinished preparation has a separate informational notice offering waiting without claiming permanent failure. Only an owner may start analysis once the new batch is ready. Finalization and exclusion authority remain unchanged; the underlying recovery and early-finalization limitations remain open.

[Scoped evidence, review and limitations](evidence/xSyncrAI-054/normalization-finalization-warning-2026-11-20.md) records Hao's supplied independent review of 30b3873 and the resulting revisions. Current checks pass 190 frontend tests (174 existing + 16 new), 3 contract checks, typecheck/lint and build; PDF, polling, both consequence sentences and dialog filenames have regression coverage. Three targeted mutations fail as intended. Only one existing production file changes. Original Done evidence above remains historical. Hao supplied independent re-review of exact b13f5ca: all five earlier findings closed, no merge blocker, 190 tests/3 contract checks and build reproduced, 16 deliberate breaks caught, polling repeated 6/6, and mixed-state desktop/390px scratch headless-Chrome layout verified. The implementation is frozen at that reviewed head; the landing update changes records only. [PR #13](https://github.com/xSyncrAI/planning/pull/13) records landing status. Four low-severity follow-ups remain in the evidence: not-started polling, persistent live regions, mobile below-fold consequence and mixed-state waiting wording. Native screen-reader/real-device/Finder and the backend reproduction were not rerun. No 053 work or retained demo deployment is claimed; batch recovery and early-finalization limitations remain open.

