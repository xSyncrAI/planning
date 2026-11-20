# 054 — warning before finalizing unusable evidence

## Scope and result

Base: main `e3ae65d1e5910a5b02f4ea81bb0defd819813e17`. Corrective follow-up to delivered story 054. A writer now sees a warning above Finalize intake and inside its confirmation dialog when included, security-validated documents have normalization state `failed`. It lists the exact filenames as inert text, distinguishes content preparation from security validation, explains that finalization closes admission while analysis remains blocked, and describes the current new-batch recovery path.

This implements disclosure only. It does not make the underlying batch recoverable, broaden exclusion authority, change finalization eligibility/payloads, or guarantee that newly supplied files will normalize. Deferred/pending/running/retry states do not trigger this terminal-failure message. Existing security-failure exclusion and owner/reviewer/viewer behavior remain authoritative.

Experience reference: the mock's Batches/evidence flow, adapted by delivered 054 to real create/upload/monitor/finalize actions. The existing distinct-validation/interpretation and finalization-disclosure requirements in `openspec/specs/owner-intake-workspace/spec.md` remain the governing scope. No new business, HTTP or session policy is proposed; maintained specifications, backlog and 053 are unchanged. No new OpenSpec proposal or archive is claimed for this small corrective follow-up.

## Underlying issue reproduced before the UI change

Using exact v0.1 development DB2 CSV bytes on a fresh harness-owned PostgreSQL 18.6 Linux/x86_64 target with standard app_0018 upgrades/catalog checks:

| Operation | Four original CSVs | Invoice + supplier only |
| --- | --- | --- |
| Normalization through the real isolated parser | Empty PO and receipt files fail invalid_mapping | Both succeed |
| Exclude only normalization-failed files | 409 batch_not_ready | Not applicable |
| Finalize all security-validated files | 201 | 201 |
| Analysis readiness | Blocked: evidence_not_ready, interpretation_not_ready | Allowed |
| POST /batches/{id}/analysis | 409 batch_not_ready, zero cases/requests | 202, exactly one case/request |
| New upload after finalization | 409 | 409 |

The control also passed actual frozen-source hydration, the unchanged integrated pipeline (16 checks, zero provider attempts), and independent application policy validation returning awaiting_review for the missing PO. No durable result promotion or browser pass is implied. Raw sanitized evidence: [normalization-finalization-http.json](normalization-finalization-http.json).

Security-success attestations were controlled fixture setup; antivirus scanning was not exercised. Routes ran through FastAPI TestClient against real PostgreSQL, not a network-hosted browser deployment. Temporary clusters, profiles and source staging were removed. The normalization/finalization behavior and intake workspace predate 050/042; this is not attributed as a new defect in those commits.

## Frontend verification

- Base: `npm run check` passes typecheck/lint, **174 tests** and **3 contract-check tests**.
- Candidate: `npm run check` passes typecheck/lint, **186 tests** (174 existing + 12 new) and **3 contract-check tests**.
- `npm run build` passes; existing large-chunk advisory remains.
- New tests cover warning placement before and during confirmation for owners/reviewers; unchanged finalization payload and explicit one-click dispatch; Cancel preserving selected files without a mutation; nonfailed normalization controls; separate required security exclusions; viewer restrictions; refreshed status clearing the warning; and untrusted filenames remaining inert text.
- Base control: retain the new tests and restore only Workspace.tsx to base. **5 tests fail and 7 controls pass.** Candidate bytes are restored in a finally block. This demonstrates that the new warning cases detect the missing behavior.
- Only one existing production frontend file changes; existing tests, dependencies, selection/session code and contract snapshots retain their base hashes. The other added code file is the 12-test regression suite.

## Review and limits

Independent review and an updated native desktop/390px visual check are pending. The Mac demo was not rebuilt. The file-picker acceptance scripts and real Finder flow were not rerun for this patch; their existing component/session regressions are included in the full suite. No provider call, retained database change, merge or archive is part of this follow-up. The underlying removal/recovery-policy question remains open; do not mark it closed based on a warning alone.

