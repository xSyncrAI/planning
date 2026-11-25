# xSyncrAI-040 — Implement scoped reviewer decisions

| Field | Value |
| --- | --- |
| Status | In Review |
| Owner | Unassigned |
| Dependencies | [036](xSyncrAI-036.md), [037](xSyncrAI-037.md) — Done |
| OpenSpec change | [implement-scoped-reviewer-decisions](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/proposal.md) |

## Objective and confirmed scope

Deliver the [040 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-040--implement-scoped-reviewer-decisions). On November 24, 2026 the user confirmed owner-only authority and requested this proposal. Resolve explicitly selected current business issues, reject a case, or record a local information request, with rationale, attributable authority, durable retries and atomic history. Other blockers and stale analysis prevent human closure.

The [design](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/design.md) records database scope-trigger constraints, semantic resolution applicability, authoritative rejection/context invalidation and integration boundaries. The [delta spec](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/specs/evidence-case-storage/spec.md) owns scenarios; the [implementation checklist](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/tasks.md) owns detailed work.

Relevant [mock flows](../mocks/README.md): Review workspace decision dialog, missing-input refusal, duplicate comparison/rejection, request-information waiting state and Case history. Decision UI/Save & next remain 058; general rerun/history expansion remains 041. Decisions confer no payment authority and information requests send no messages.

## Delivery — November 24, 2026

Implemented owner-only decision commands, version-bound paginated eligibility and receipt reads with atomic scope/evidence/history publication, exact retries and current-analysis closure guards. Application migration `app_0028` preserves immutable history and restricted runtime authority. [API/deployment guide](../backend/DECISIONS.md); [18.1.0 contract candidate](../backend/contracts/releases/18.1.0/migration-plan.md).

Retained resolutions are compared by semantic evidence scope at acceptance. Changed inputs require renewed review; older results stay historical. Acceptance event and effective case outcomes agree. The immutable issue keeps its original category while the selected observation controls current eligibility and inspection. Scope and implementation details remain in OpenSpec.

## Verification and limitations

- `backend/.venv/bin/python -m pytest backend/tests -q`: **672 passed, 10 skipped**. Focused decision model/policy/transport/inspection checks: **41 passed**. The ten skipped checks do not substitute for the separate database acceptance below.
- `backend/.venv/bin/python -m database.verify_decisions`: passed on disposable PostgreSQL 18.6 with real owner/API/046–049 workflow processing. Covers complete price/quantity/duplicate and missing-PO evidence, targeted and stale information requests, partial/full human closure, selected citations, input-to-business observation transition, stable semantic basis, unchanged reruns, changed-price renewed review, queued correction/rejection races, current queue/summary parity, rollback injection, concurrent/new-key and exact retries, API restart receipts, roles/revocation/CSRF/tenant denial, populated prior-head preservation, empty migration round trips, catalog/grant checks and populated downgrade refusal. No paid providers or retained targets were used.
- `backend/.venv/bin/python scripts/contracts.py check` and frontend `npm run contracts:check`: passed; the local 18.1.0 candidate is synchronized across consumers and still requires review.
- Focused Ruff lint/format, strict OpenSpec validation, backlog consistency, local links and whitespace checks passed.

Status is **In Review**, owner Unassigned; independent implementation/contract review and explicit retained-environment deployment remain pending. Browser decision controls/Save & next remain 058; general rerun/history expansion remains 041. V3/V4 contract/admission regressions pass in the backend suite; the new full decision acceptance flow uses deterministic V2, not paid matching/PDF calls. Implementation did not commit, push or migrate a retained database.

## Next workflow

Independent implementation/contract review remains next. Deploy `app_0028` explicitly with the compatible API when authorized; application startup never migrates. The requested spec synchronization and archival are recorded below.

## Specification sync — November 24, 2026

Under the user's explicit sync/archive request, synchronized nine requirements and eighteen scenarios into the maintained [evidence-case-storage capability](../openspec/specs/evidence-case-storage/spec.md), preserving its Purpose and all twelve prior requirement blocks/scenarios. Exact post-sync comparison found no remaining delta; repeating the semantic merge is a no-op. All 35 maintained specs passed standard validation; the affected capability and selected change passed strict validation. Existing requirement-length warnings in analysis-persistence and workspace-navigation remain outside this scope. Status remains In Review, Unassigned; synchronization does not establish independent review or deployment.

## Archive — November 24, 2026

Archived `implement-scoped-reviewer-decisions` as [2026-11-24-implement-scoped-reviewer-decisions](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/proposal.md) under the user's explicit sync/archive authorization. The CLI confirmed four completed artifacts and 15/15 completed tasks before archival. The nine-requirement delta had already been synchronized and verified, so archive used `--skip-specs` to avoid repeating that merge. Metadata and implementation evidence remain intact; relocation-sensitive links were refreshed.

Post-archive checks verify exact delta/main requirement agreement, preservation of the original Purpose and requirements, archive metadata, active inventory removal, local links, backlog/task/index consistency and whitespace. All 35 maintained specs pass standard validation; the affected capability passes strict validation. The three pre-existing length warnings remain in analysis-persistence/workspace-navigation. Status stays **In Review**, Unassigned; archival does not claim independent review, contract acceptance or deployment. No runtime code changed or service tests were rerun for this documentation operation; prior 672-test and disposable workflow evidence above remains the implementation record. No commit or push occurred.
