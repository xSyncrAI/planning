# 054 — explain file-preparation risks before finalizing intake

## Current corrective scope

Base: main `e3ae65d1e5910a5b02f4ea81bb0defd819813e17`. Corrective follow-up to delivered story 054. One existing production file changes, `frontend/src/intake/Workspace.tsx`; the other code file is a new regression suite. Existing finalization eligibility, complete included/excluded payloads, security-failure exclusions, server authority, sessions and upload selection remain authoritative.

A writer now sees the following above Finalize intake and inside its confirmation:

- **Failed or deferred preparation:** names each security-validated file, distinguishes its failed/deferred state, and says this batch cannot currently be analyzed. This includes a deferred PDF alongside an otherwise supported CSV invoice. The copy explicitly says those files cannot be removed/excluded from this batch and directs the user to a new batch with corrected files or supported formats. Only an owner can start analysis once that new batch is ready; there is no promise that all remaining files are usable.
- **Unfinished preparation:** names security-validated files whose normalization is not started, pending, running or retry_wait. This is a separate informational notice: the outcome is unknown and may succeed, fail or be deferred. It offers waiting before finalization and does not label these files permanently unusable.
- Both notices use `role="status"` and `aria-live="polite"`. The admission-closure consequence is stated once in the finalization section and once in the dialog, rather than duplicated inside the warning.

This is disclosure only. It neither fixes the underlying batch recovery limitation nor forces finalization to wait for normalization. Normal processing may still fail after early finalization. The server remains authoritative for races and readiness. There is no new removal control, unsupported-file conversion, implicit mutation, business outcome, or expanded role authority.

Experience reference: the mock's Batches/evidence flow as adapted by delivered 054 to real create/upload/monitor/finalize actions. The existing distinct-validation/interpretation and finalization-disclosure requirements in `openspec/specs/owner-intake-workspace/spec.md` govern this correction. Maintained specifications, backlog, 053 and the deferred session-transition work are unchanged. No new OpenSpec proposal or archive is claimed for this small corrective follow-up.

## Underlying issue reproduced before the UI change

Using exact v0.1 development DB2 CSV bytes on a fresh harness-owned PostgreSQL 18.6 Linux/x86_64 target with standard app_0018 upgrades/catalog checks:

| Operation | Four original CSVs | Invoice + supplier only |
| --- | --- | --- |
| Real isolated normalization | Empty PO and receipt fail invalid_mapping | Both succeed |
| Exclude only normalization-failed files | 409 batch_not_ready | Not applicable |
| Finalize all security-validated files | 201 | 201 |
| Analysis readiness | Blocked: evidence_not_ready, interpretation_not_ready | Allowed |
| POST /batches/{id}/analysis | 409 batch_not_ready, zero cases/requests | 202, exactly one case/request |
| New upload after finalization | 409 | 409 |

The control also passed actual frozen-source hydration, the unchanged integrated pipeline (16 checks, zero provider attempts), and independent application-policy validation returning awaiting_review for the missing PO. No durable promotion or browser acceptance is implied. Raw sanitized evidence: [normalization-finalization-http.json](normalization-finalization-http.json).

Security-success attestations were controlled fixture setup, not an antivirus scan. Routes ran through FastAPI TestClient against real PostgreSQL, not a browser deployment. Temporary clusters/profiles were removed. This behavior predates 050/042. That DB reproduction was not rerun for these frontend-only revisions and does not independently reproduce the PDF variant; deferred-PDF readiness is supported by the unchanged parser/readiness contract and the new component regression.

## Independent review of original head 30b3873

Hao supplied an independent review of exact head `30b3873f6841a4c69eac7cb802b1aaefe89feb8d`. The reviewer found no introduced logic defect or changed authority/payload behavior, but identified incomplete PDF/unfinished-state disclosure, inaccurate removal/recovery wording, missing consequence/dialog-filename/polling assertions and assertive/duplicated copy.

As reported by the reviewer: fresh npm ci; 186 tests and 3 contract checks, typecheck/lint/build and the 5-failure/7-control base run were reproduced. Eleven of twelve deliberate mutations were caught; deleting the closure consequence survived. Scratch headless Chrome at 1440px and 390px showed no overflow, clean long-filename wrapping and visible dialog actions. This was not native Safari or real-device verification. Their PostgreSQL reproduction was not rerun, and no GitHub posting or retained-demo deployment was performed. These are supplied review results, not checks independently rerun here.

The current revision addresses the disclosed copy/coverage/test/accessibility issues; its new implementation still requires focused independent re-review. In particular, unfinished-state disclosure mitigates the surprise but does not close the early-finalization/recovery limitation.

## Verification of current revision

- Baseline main: 174 frontend tests and 3 contract-check tests pass, with typecheck/lint.
- Current `npm run check`: **190 frontend tests** (174 existing + 16 in this PR), **3 contract-check tests**, typecheck and lint pass.
- `npm run build`: passes; existing large-chunk advisory remains.
- The 16 scoped cases cover owner/reviewer disclosure at both decision points, explicit unchanged finalization payloads, Cancel preserving selected files, failed and deferred-PDF state, not-started/pending/running/retry_wait information, mixed blocked/in-progress files, successful controls, independent security exclusions, viewer restrictions, refreshed recovery, all-files-failed wording and inert filenames.
- A real two-second component poll changes pending to failed while the confirmation remains open. The test checks the new message and both filenames in that same dialog, then Cancel returns to the updated section without mutation.
- Both decision-point tests assert the closure consequence and filenames inside the dialog. The closure sentence appears exactly once per finalization section/dialog.
- Three targeted code mutations were run independently: remove deferred from blocked states; delete the page closure consequence; delete the dialog closure consequence. Each causes its targeted test to fail. Candidate bytes are restored in a finally block between mutations and afterwards. This closes the previously surviving consequence-deletion test gap.
- All existing frontend source/test/dependency/contract snapshots in the pinned validation snapshot retain their base hashes except Workspace.tsx. No existing main test was rewritten; the expanded suite is the new PR test file.

The original 30b3873 candidate had 12 new tests and a 5-failure/7-control base check; those numbers remain historical, not the current revision's counts.

## Review and operational limits

No updated native desktop/390px visual pass or screenshot is claimed for the current revision. The longer mixed-state dialog should be checked again on a narrow viewport. The retained Mac demo was not rebuilt. File-picker acceptance scripts and real Finder were not rerun; existing component/session regressions pass in the full suite. No provider call, retained database change, merge or archive occurred. The underlying removal/recovery policy remains open; do not mark it closed because the UI explains it.

