# xSyncrAI-037 — Implement validated corrections and evidence links

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [025](xSyncrAI-025.md), [036](xSyncrAI-036.md); both remain In Review |
| OpenSpec change | [implement-validated-case-corrections](../openspec/changes/archive/2026-11-19-implement-validated-case-corrections/proposal.md) |

## Objective and confirmed scope

Deliver the [037 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-037--implement-validated-corrections-and-evidence-links). The user accepted owner-only allowlisted header/existing-line corrections, explicit evidence relationships, immutable revision membership, exact validation, atomic provenance/history, expected-version/idempotency handling and immediate stale-analysis marking. No-op commands preserve revisions; rejected cases cannot be edited; reference-master and line-structure edits are excluded.

The [specification](../openspec/changes/archive/2026-11-19-implement-validated-case-corrections/specs/case-corrections/spec.md), [design](../openspec/changes/archive/2026-11-19-implement-validated-case-corrections/design.md) and [implementation tasks](../openspec/changes/archive/2026-11-19-implement-validated-case-corrections/tasks.md) own the detailed plan. Experience reference: [mock correction/history walkthrough](../mocks/README.md) and [Harbor Packaging case](../mocks/index.html). Rerun, result import, clearance and correction UI remain separate. Use disposable persisted cases until 038 supplies initial case creation. No blocking product questions remain.

## Planning verification

All four planning artifacts are complete with 14 unchecked implementation tasks. Strict change validation, generated-backlog consistency, 15 local links/anchors, artifact containment and whitespace checks passed. Repository-wide strict validation passed 33 items and failed the existing unrelated `workspace-navigation` requirement-length warning; that spec was not edited.

At proposal completion, implementation and runtime checks were pending; no code, maintained specs or backlog status had changed. Delivery evidence follows below. Prerequisite review obligations remain unchanged.

Next workflow after review: `$xsyncrai-apply xSyncrAI-037` for `implement-validated-case-corrections`.

## Delivery and verification — November 19, 2026

Implemented the [correction API](../backend/CORRECTIONS.md) and forward migration app_0013: owner-only closed commands, exact header/existing-line values, immutable effective link membership, correction provenance/history, scoped retry/no-op receipts and bounded inspection. The user approved the shared-context plan revision: material corrections lock batch before cases, advance context generation and invalidate accepted analyses across all non-rejected batch cases. Rejected peers and historical results/decisions are preserved; no request/rerun is dispatched. Details and the 038/039 fencing handoff live in the design/API guide.

Verification on macOS, Python 3.13, Node 24 and disposable PostgreSQL 18.6:

- Backend `make check POETRY=.venv/bin/poetry`: format/lint, **412 passed**, **10 existing Linux-only skips**, application contracts passed. Includes 25 focused correction model/contract tests.
- `backend/.venv/bin/python -m database.verify_corrections`: populated adoption and unknown historical membership, catalog parity, harness downgrade/re-upgrade, retained-history downgrade refusal, exact large decimals, atomic edits/peer invalidation, no-op/replay, expected-version races, all five typed relationships, candidate reject/remove, ambiguous/foreign/unsafe/excluded evidence denial, original/current history, role/CSRF/forged-actor denial, direct restricted-role isolation, lock-observed validation fence and injected rollback passed. Original immutable evidence/revision/result row fingerprints were preserved. Harness resources were cleaned up.
- Existing `database.verify_cases`, `database.verify_content` and `database.verify_provenance` passed real HTTP/tenant/session, effective case reads, integrity and provenance regressions. Full `database.verify` passed **61 acceptance groups** with finalized app_0013 catalog; all targets were harness-owned disposable databases.
- Frontend Node 24 `npm run check`: typecheck/lint, **138 passed**, contracts passed. An earlier combined run had one intake loading timeout; its isolated file passed 10/10 and the full rerun passed 138/138 without application changes. Consumer tooling now also tests missing/invalid correction examples.
- Workflow `make check POETRY=.venv/bin/poetry`: format/lint, **373 passed**, independent contract consumption passed. No workflow business behavior changed.
- Candidate **8.0.0** and synchronized consumers were published after preserving intermediate 7.4.0; the replacement declares already-enforced Origin/CSRF headers and removes collection-query metadata from detail routes under the comparator’s major-version rules. See the [migration note](../backend/contracts/migration-plans/8.0.0.md). `backend/.venv/bin/python scripts/contracts.py check` passed. Existing releases remain unchanged. Review of the candidate is pending.

All **14/14** implementation tasks are complete. Strict change validation, generated-backlog consistency, **153** local links/anchors, artifact containment, exact-story isolation, prior-release immutability and whitespace checks passed. Repository-wide strict validation passed 33 items and retained the existing unrelated `workspace-navigation` requirement-length warning. Delivery is **In Review**, Unassigned. No persistent developer database was migrated, no model credentials or labels were used, and no correction UI/browser acceptance is claimed. Initial case creation and analysis submission/import remain 038/039; UI remains 058. Prerequisite 025/036 reviews are unchanged. No commit, push, spec sync or archive occurred.

Next step: review the implementation and candidate 8.0.0; request sync/archive separately when appropriate.

## Specification sync — November 19, 2026

Under the explicit sync/archive request, created the maintained [case-corrections specification](../openspec/specs/case-corrections/spec.md) from all ten added requirements, preserving the authored Purpose and every scenario. Exact block comparison and canonical structure checks passed. This sync checkpoint leaves the change active; authorized archival follows. Status remains In Review, Unassigned; candidate 8.0.0 review and deployment limitations remain unchanged.

## Archive — November 19, 2026

Archived `implement-validated-case-corrections` as [2026-11-19-implement-validated-case-corrections](../openspec/changes/archive/2026-11-19-implement-validated-case-corrections/proposal.md) under the user’s explicit sync/archive authorization. All four artifacts and 14/14 implementation tasks were complete. The ten-requirement, twenty-scenario delta already matched the maintained specification exactly, so the archive command skipped repeating that verified sync. Metadata, implementation verification evidence and historical artifacts are retained; relocation-sensitive links were refreshed.

All 32 maintained specs passed standard validation; the new spec and change passed strict validation before archival. The existing unrelated workspace-navigation requirement-length warning remains. Post-archive exact spec/Purpose comparison, 19 local links/anchors, metadata preservation, selected-change removal from the active inventory, task/backlog consistency and whitespace checks passed. Status stays In Review, Unassigned, with candidate 8.0.0 review and explicit app_0013 deployment still pending. Archival is not a separate contract approval. No runtime code changed or service tests were rerun for this documentation operation. No commit or push occurred. Next step is the remaining contract/delivery review and deployment when explicitly requested.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
