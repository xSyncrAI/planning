# xSyncrAI-075 — Refresh review queue cards, row navigation and pending badges

| Field | Value |
| --- | --- |
| Status | Done — accepted for archival |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-036, xSyncrAI-042, xSyncrAI-053, xSyncrAI-057, xSyncrAI-073 |
| OpenSpec change | [refresh-review-queue](../openspec/changes/archive/2026-11-25-refresh-review-queue/proposal.md) |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: Review queue summary cards, five-column invoice table, whole-row opening, hover/focus highlighting and animated pending badges.

## Scope and integration boundaries

Follow-up to completed 057/053; do not reset their Done statuses. Current backend aggregate/filter support must be checked before implementation; add compatible API behavior under this story if needed. Awaiting information remains visible and included in the pending cohort even though its dedicated tab is removed.

Starting implementation references (inspect current behavior before proposing): frontend/src/cases/Workspace.tsx; frontend/src/cases/query.ts; frontend/src/cases/api.ts; frontend/src/overview/Workspace.tsx.

## Delivered behavior

[refresh-review-queue](../openspec/changes/archive/2026-11-25-refresh-review-queue/proposal.md) implements summary-card filtering over real organization/batch aggregates, an additive combined review cohort and exact pre-cursor matching counts. Existing single-status links remain supported. Card selection retains batch/page size and clears search/supplier/type/page context. The all-case “Invoices processed” card explains created versus completed processing; Overview retains its completed-processing meaning.

Native supplier opening and guarded row clicks replace the Open column, preserving queue history, virtualized focus and scroll. Mint hover/focus, teal edges and alternating surfaces accompany rounded amber review badges with a 2.4-second halo/dot pulse. Waiting badges remain static, and reduced motion disables animation. Independent summary/table failures and current authority remain explicit. No business mutations or model calls were added. See [design](../openspec/changes/archive/2026-11-25-refresh-review-queue/design.md), [API delta](../openspec/changes/archive/2026-11-25-refresh-review-queue/specs/case-inspection/spec.md) and [tasks](../openspec/changes/archive/2026-11-25-refresh-review-queue/tasks.md).

## Verification — November 25, 2026

- `PYTHONPATH=backend backend/.venv/bin/python -m pytest backend/tests -q`: 724 passed, 10 skipped (run with local socket permission for scanner tests).
- `npm run check` in frontend under Node 24: typecheck, lint, 495 tests and consumer contract checks passed. The subsequent focused workspace rerun passed all 20 tests. `npm run build` passed. Existing React ref lint warnings and bundle-size advisory remain.
- `PYTHONPATH=backend backend/.venv/bin/python -m database.verify_cases`: disposable PostgreSQL checks passed, including exact counts on empty/later pages, cohort/cursor validation, 1,000-case query plans and a concurrent outcome change between count and rows under repeatable read. Synthetic legacy results now carry an explicit transport marker; this changes fixture construction only.
- `backend/.venv/bin/python scripts/contracts.py check`: passed. Local immutable candidate 20.0.0 includes the updated collection schema and retained backend-first rollout/frontend-first rollback plan; no schema migration is required. Count wire examples are executable in `backend/tests/test_cases.py`.
- `PYTHONPATH=backend backend/.venv/bin/python -m scripts.verify_queue_refresh`: see [browser evidence](evidence/xSyncrAI-075/browser-results.json) for persistent synthetic API parity, desktop/390-pixel interaction, read-only fingerprint and isolated cleanup. Settled [desktop](evidence/xSyncrAI-075/queue-review-1440.png), [mint hover](evidence/xSyncrAI-075/queue-hover-1440.png), [390-pixel](evidence/xSyncrAI-075/queue-review-390.png) and [narrow status columns](evidence/xSyncrAI-075/queue-status-390.png) were visually inspected. All checks passed; business fingerprints were unchanged and exclusively owned containers/volumes were removed.
- Strict OpenSpec validation, backlog consistency, affected Python formatting/lint, local task/artifact links and `git diff --check` passed.

## Review and next workflow

All 14 OpenSpec implementation tasks are complete. The user requested final sync and archival after the recorded acceptance evidence; story, index and backlog are Done. No paid provider calls, commit or push was performed. Coordinate subsequent shared case-workspace edits with 058; 076's reconciliation-check cards remain separate.

Archived November 25, 2026 as `2026-11-25-refresh-review-queue` with all artifacts and 14/14 tasks complete. Both maintained capabilities match the deltas; all 35 specs validate. Three pre-existing long-requirement warnings remain in unrelated specs. Verification evidence is preserved. No further workflow is required for this story.

## Specification sync

Synced the approved 075 deltas into [case-inspection](../openspec/specs/case-inspection/spec.md) and [exception-queue-workspace](../openspec/specs/exception-queue-workspace/spec.md). Added seven requirements and updated Honest mock adaptation, preserving existing purposes and unrelated scenarios. Archive completed under the user's explicit combined sync/archive request.

## Visual parity correction — November 26, 2026

The user's app/mock comparison identified remaining composition, density, typography and interaction-presentation gaps. This story's retained evidence verifies its delivered behavior and bounded styling scope; it does **not** establish complete visual parity of the review experience. Status and archived history remain unchanged. [xSyncrAI-077](xSyncrAI-077.md) now owns the explicit cross-cutting gap audit/correction and matched visual acceptance, coordinated with ongoing 058. Earlier broad mock-alignment wording must be read with this limitation; passing functional checks is not sufficient proof of parity.
