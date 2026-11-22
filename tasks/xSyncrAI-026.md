# xSyncrAI-026 — Record intake audit and field provenance

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [024](xSyncrAI-024.md), [025](xSyncrAI-025.md): delivered/archived, In Review |
| OpenSpec change | [record-intake-audit-provenance](../openspec/changes/archive/2026-11-11-record-intake-audit-provenance/proposal.md) |

## Objective and confirmed scope

Deliver [026 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-026--record-intake-audit-and-field-provenance). On November 11, 2026 the user accepted the exploration recommendations: durable deterministic provenance from retained citations, distinct actor/processing context, explicit uncertainty, safe audit metadata and scoped read APIs for current owner/reviewer/viewer memberships. Future client producers retain their own story scope.

The [requirements](../openspec/changes/archive/2026-11-11-record-intake-audit-provenance/specs/intake-audit-provenance/spec.md), [design](../openspec/changes/archive/2026-11-11-record-intake-audit-provenance/design.md) and [implementation checklist](../openspec/changes/archive/2026-11-11-record-intake-audit-provenance/tasks.md) own the details. Preserve unmapped/email references and unknown historical context; no reparsing or fabricated confidence. Experience reference: [Evidence Library, source citations and history](../mocks/index.html), [walkthrough](../mocks/README.md). UI, finalization, extraction and case/business decisions remain separate.

No blocking product question remains. Prerequisites retain their pending review obligations; planning does not complete them.

## Planning verification — November 11, 2026

Proposal, one capability delta, design and implementation checklist created. CLI reports 4/4 planning artifacts complete. Strict change and all-item validation passed (27 items: this change and 26 maintained specs); generated-backlog consistency, scoped local links/anchors, artifact containment and whitespace checks passed. Runtime implementation and acceptance are pending; no service tests or persistent migration were performed. Story/task/index remain To Do, Unassigned. No commit, push, sync or archive is included.

Next workflow after plan review: `$xsyncrai-apply xSyncrAI-026` for `record-intake-audit-provenance`.

## Apply progress — November 11, 2026

Implemented `record-intake-audit-provenance`: app_0011 reference-targeted immutable provenance and typed audit lineage, atomic producer triggers with strict metadata allowlists, explicit resumable historical adoption and organization-scoped inspection APIs. Owner/reviewer/viewer reads use current transaction authority; citations require matching security and normalization identity. Bounded keyset pages preserve exact Unicode text through fragments. Missing adoption returns 503 instead of partial history. Prerequisite statuses are unchanged.

Verification:

- Backend `make check POETRY=.venv/bin/poetry`: lint/format, **352 passed**, ten Linux-only skips on macOS, application contract checks passed. Initial sandbox-only socket failures passed on the authorized rerun outside the sandbox.
- `docker build --target validation-check -f backend/Dockerfile .`: non-root Linux checks **120 passed**, one native-platform skip; upstream FastAPI TestClient/httpx deprecation warning remains.
- `backend/.venv/bin/python -m database.verify_provenance`: populated app_0010 upgrade, interrupted/resumed/idempotent adoption, exact CSV/EML/unmapped/empty citations, actor/client/request lineage, audit secret sentinels, immutable/narrow runtime authority, atomic publication and stale claims passed. Real sessions cover all read roles, foreign/missing denial, revocation, availability states, obsolete validation, equal-time audit ordering, insertion between pages, maximum serialized pages and exact large Unicode reconstruction. Guarded populated downgrade/re-upgrade and atomic downstream-reference refusal passed.
- `backend/.venv/bin/python -m scripts.verify_provenance_demo`: final disposable Linux/Compose pipeline passed real ClamAV admission/validation/normalization, source citations, valid large Unicode CSV fragments, tenant denial, malware exclusion, deferred PDF, readiness denial before adoption, interrupted/resumed backfill and restart persistence. Original-content regressions also passed. The first oversized CSV test fixture correctly failed the existing 65,536-byte cell gate; the final accepted fixture exercises multiple fragments within that bound.
- `backend/.venv/bin/python -m database.verify`: **61 acceptance groups**, 67 current business tables and final catalog/role checks passed. Focused `database.verify_normalization` and `database.verify_validation` passed lease/fence/rollback, populated downgrade/re-upgrade and preservation regressions. All targets were harness-owned and removed; no persistent developer target was migrated or reset.
- Workflow `make check` passed **65 tests**; frontend Node 24 `npm run check` passed **78 tests** plus consumer provenance; `backend/.venv/bin/python -m pytest localdev/tests -q` passed **324 tests**.
- Additive HTTP candidate **6.2.0**, synchronized consumer snapshots and `backend/.venv/bin/python scripts/contracts.py check` passed. Earlier releases are unchanged. [API examples](../backend/contracts/provenance-6.2.0.md) and [deployment/adoption guide](../backend/INTAKE.md#intake-audit-and-field-provenance-026) describe the interface and explicit upgrade.
- Strict OpenSpec validation passed **27 items**. Final generated-backlog consistency, **161** scoped local links/anchors, artifact containment, exact-story backlog isolation and whitespace checks passed. All **14/14** implementation tasks are complete.

Delivery is **In Review**, Unassigned. Backend APIs support the mock Evidence Library/source/history consumers; no frontend or manual browser review is claimed. Historical attempt context that cannot be reconstructed remains unknown. Persistent app_0011 deployment requires the documented explicit migration/backfill with consumers paused. No commit, push, spec sync or archive occurred.

Next workflow: review delivery and candidate contracts, then separately request `$xsyncrai-sync xSyncrAI-026` or `$xsyncrai-archive xSyncrAI-026` as appropriate.


## Specification sync — November 11, 2026

The user requested sync and archival of `record-intake-audit-provenance`. Created the maintained [intake-audit-provenance specification](../openspec/specs/intake-audit-provenance/spec.md), preserving the authored Purpose, all 10 requirements and every scenario. Structural and content comparison found no remaining delta differences. This sync checkpoint leaves the change active; archival follows under the same explicit request. Story/task/index remain In Review, Unassigned; prior runtime evidence and deployment limitations are unchanged.


## Archive — November 11, 2026

Archived `record-intake-audit-provenance` as `2026-11-11-record-intake-audit-provenance` under the user's explicit sync/archive request. CLI confirmed all four planning artifacts and 14/14 implementation tasks complete. The sole delta capability already matched the maintained specification, so the archive command skipped repeating the verified sync. Original metadata, artifacts and runtime evidence are preserved; relocation-sensitive artifact and task links were refreshed.

Story/task/index remain **In Review**, Unassigned; archival does not assert a separate acceptance or contract review. Persistent deployment still requires the documented explicit migration/backfill. No runtime code changed or tests were rerun for this specification/documentation operation. Final strict validation passed all 27 maintained specs. Archived comparison confirmed 10/10 requirements, every scenario and 14/14 completed tasks; original metadata, local links/anchors, empty active-change inventory, generated-backlog consistency and whitespace checks passed. No commit or push occurred. Next step is any remaining acceptance/contract review and an explicitly requested delivery-status update.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
