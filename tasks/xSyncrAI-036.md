# xSyncrAI-036 — Implement case list and detail APIs

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [008](xSyncrAI-008.md), [013](xSyncrAI-013.md), [024](xSyncrAI-024.md), [026](xSyncrAI-026.md); existing review obligations preserved |
| OpenSpec change | [implement-case-read-apis](../openspec/changes/archive/2026-11-12-implement-case-read-apis/proposal.md) |

## Objective and confirmed decisions

Plan the [036 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-036--implement-case-list-and-detail-apis). On November 12, 2026 the user accepted organization-scoped bounded case reads, explicit unknown/pending/stale states, existing content/provenance boundaries and real PostgreSQL verification. GETs have no business side effects; initial case/revision creation belongs to 038's explicit Start analysis lifecycle. 036 acceptance uses disposable synthetic persisted cases until that producer exists. No OpenAI key is required.

The [requirements](../openspec/changes/archive/2026-11-12-implement-case-read-apis/specs/case-inspection/spec.md), [design](../openspec/changes/archive/2026-11-12-implement-case-read-apis/design.md) and [implementation checklist](../openspec/changes/archive/2026-11-12-implement-case-read-apis/tasks.md) own details. Experience references: mock [review queue, search, amounts/exposure and case workspace](../mocks/index.html), [walkthrough](../mocks/README.md). Corrections, decisions, reruns, frontend delivery and case producers remain separate stories. No blocking product question remains.

## Planning verification — November 12, 2026

All four planning artifacts are complete; strict change validation, generated-backlog consistency, 18 scoped local file links and whitespace checks passed. Repository-wide strict validation passed 28 items and failed the pre-existing `workspace-navigation` requirement-length warning; that unrelated spec was not edited. Runtime implementation and acceptance remain pending. No service tests or persistent migration performed. Story/task/index remain To Do, Unassigned. No commit, push, spec sync or archive is included.

Next workflow after plan review: `$xsyncrai-apply xSyncrAI-036` for `implement-case-read-apis`.


## Delivery and verification — November 12, 2026

Implemented `implement-case-read-apis`: organization-scoped filtered case reads, repeatable-read detail snapshots, bounded lines/checks/evidence/history/participations/citations, and exact Unicode text/JSON fragments. Current authority uses the existing OwnerRouter/RLS boundary. Separate processing/freshness/outcome state, decimal strings, unknown values and accepted/shared-check context are preserved. Incomplete checks remain processing issues. GETs never create cases or dispatch analysis; 038 retains the initial-case producer obligation.

Verification:

- Backend `make check POETRY=.venv/bin/poetry`: format/lint, **387 passed**, ten existing platform-specific skips on macOS, application contract checks passed; includes **26** focused case tests. An earlier check ran before the additive candidate existed and reported expected OpenAPI drift; the final full run and aggregate check passed after publication.
- `backend/.venv/bin/python -m database.verify_cases`: real restricted-role HTTP owner/reviewer/viewer access, revoked/foreign/missing denial, combined filters/literal search, insertion between pages, 1,000-case queue query plan, exact decimals, accepted/shared checks, large lines/history, cross-namespace UUID tie-breakers, exact Unicode fragments, nested private-key rejection, concurrent revision/result snapshot consistency, stale cursor conflicts and outcome semantics passed. Real finalization leaves an empty case list before fixture case production. Per-request business-row fingerprints prove reads preserve records, excluding the explicitly injected concurrent fixture writer. All databases were harness-owned disposable PostgreSQL 18.6 targets and removed.
- Existing `database.verify`: **61 acceptance groups** passed, including current authorization and intake/normalization regressions. `database.verify_content` and `database.verify_provenance` passed real session/tenant/evidence integrity, authority races, exact provenance fragments and populated migration rollback/re-upgrade regressions. No persistent developer target was migrated or reset.
- Workflow `make check`: **65 passed**, format/lint and independent contracts passed. Frontend Node 24 `npm run check`: typecheck/lint, **94 passed**, contract provenance checks passed. No model credentials or live analysis calls were used.
- Additive contract candidate **7.2.0**, synchronized consumer snapshots and `backend/.venv/bin/python scripts/contracts.py check` passed; earlier releases remain unchanged. [API and rollout guide](../backend/CASES.md) documents wire/state mappings, continuation, availability and lifecycle boundaries.

All **12/12** implementation tasks are complete. Strict change validation, generated-backlog consistency, scoped local links/anchors, artifact containment, exact-story isolation and whitespace checks passed. Repository-wide strict validation passed 28 items and retained the pre-existing unrelated `workspace-navigation` requirement-length warning; that spec was not changed.

Delivery is **In Review**, Unassigned. The API supplies the mock queue/detail read needs; no frontend or manual browser review is claimed. Discrepancy aggregates remain explicitly unknown, and production queues remain empty until 038 creates cases. Responses exceeding the serialized cap return safe unavailability; smaller pages are supported. Ten existing Linux-only parser/scanner checks were skipped on macOS. No new migration, commit, push, spec sync or archive occurred.

Next step: review the case API and additive contract candidate; separately request `$xsyncrai-sync xSyncrAI-036` or `$xsyncrai-archive xSyncrAI-036` when appropriate.


## Specification sync — November 12, 2026

Under the explicit sync/archive request, created the maintained [case-inspection specification](../openspec/specs/case-inspection/spec.md) from all eight added requirements. Preserved the authored Purpose and every scenario; structural/content comparison found no remaining delta differences. This sync checkpoint leaves the change active; archival follows under the same authorization. Status remains In Review, Unassigned; contract-candidate review and prior runtime limitations remain unchanged.


## Archive — November 12, 2026

Archived `implement-case-read-apis` as [2026-11-12-implement-case-read-apis](../openspec/changes/archive/2026-11-12-implement-case-read-apis/proposal.md) under the explicit sync/archive request. All four artifacts and 12/12 implementation tasks were complete. The eight-requirement delta already matched the maintained specification, so the archive command skipped repeating the verified sync. Original metadata and delivery evidence remain available; relocation-sensitive artifact/task links were refreshed.

All 29 maintained specs passed standard validation; case-inspection and the change passed strict validation before the move. The existing unrelated workspace-navigation requirement-length warning remains. Post-archive content/scenario comparison, links/anchors, empty active-change inventory, generated-backlog consistency and whitespace checks passed. Status remains In Review, Unassigned, with contract candidate 7.2.0 review still pending; archival is not a separate contract approval. No runtime code changed or service tests were rerun for this sync/archive operation. No commit or push occurred. Next step is the remaining contract/delivery review and any explicitly requested status update.

## Technical prerequisite review for 038 — November 19, 2026

Reviewed the current case route registry, OwnerRouter authorization/snapshot transaction boundary, case read/projection/pagination service, public models, focused tests and existing 036 acceptance evidence. The initial-case producer remains correctly absent from GET/normalization/finalization and belongs to 038. No blocking case-read integration defect was identified in this scoped review. This is technical readiness evidence, not final user acceptance or approval of every inherited contract release.

Fresh verification:

- `backend/.venv/bin/python -m pytest backend/tests/test_cases.py -q`: **26 passed**.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate exporters, immutable releases and consumer provenance passed against current **8.0.0**, which carries the case-read interface.
- `backend/.venv/bin/python -m database.verify_cases`: passed real HTTP owner/reviewer/viewer access, tenant denial, filters/literal search, keyset pages, exact values, accepted/shared checks, evidence, Unicode fragments, revision conflicts, state and read-only business tables. The first sandboxed attempt could not start Docker; the approved rerun passed using the harness-owned disposable database and cleanup.

036 remains **In Review**. Its implemented and technically verified interfaces can be used by 038 without waiting for a Done label; final user acceptance, browser acceptance outside this API story, and any unrelated release reviews remain pending. Recheck compatibility as 038 adds its producer.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
