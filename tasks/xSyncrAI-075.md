# xSyncrAI-075 — Refresh review queue cards, row navigation and pending badges

| Field | Value |
| --- | --- |
| Status | To Do — backlog capture only |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-036, xSyncrAI-042, xSyncrAI-053, xSyncrAI-057, xSyncrAI-073 |
| OpenSpec change | None — proposal required before implementation |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: Review queue summary cards, five-column invoice table, whole-row opening, hover/focus highlighting and animated pending badges.

## Scope and integration boundaries

Follow-up to completed 057/053; do not reset their Done statuses. Current backend aggregate/filter support must be checked before implementation; add compatible API behavior under this story if needed. Awaiting information remains visible and included in the pending cohort even though its dedicated tab is removed.

Starting implementation references (inspect current behavior before proposing): frontend/src/cases/Workspace.tsx; frontend/src/cases/query.ts; frontend/src/cases/api.ts; frontend/src/overview/Workspace.tsx.

## Verification and next workflow

Implementation and verification are pending. Follow the story's acceptance criteria for API/component regression coverage and visual desktop/narrow review. Use synthetic evidence; mock simulations and design controls are not backend completion evidence. Preserve current security, business outcomes and passing flows.

Next workflow: `$xsyncrai-propose xSyncrAI-075`. No application code, paid provider run, OpenSpec proposal, or demo deadline commitment is included in this capture.
