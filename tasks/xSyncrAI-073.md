# xSyncrAI-073 — Apply the refreshed blue-slate and indigo application theme

| Field | Value |
| --- | --- |
| Status | To Do — backlog capture only |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-051, xSyncrAI-052 |
| OpenSpec change | None — proposal required before implementation |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: Final light blue-slate/indigo palette, cool explanation panel, consistent dialogs and white evidence paper.

## Scope and integration boundaries

This is a follow-up to completed shell/account delivery, not a reopening of those stories. Existing review warning colors and distinct carousel colors are intentional; the rejected ivory and dark themes are not delivery targets.

Starting implementation references (inspect current behavior before proposing): frontend/src/theme/theme.ts; frontend/src/components/WorkspaceLayout.tsx; frontend/src/account/AccountLayout.tsx.

## Verification and next workflow

Implementation and verification are pending. Follow the story's acceptance criteria for API/component regression coverage and visual desktop/narrow review. Use synthetic evidence; mock simulations and design controls are not backend completion evidence. Preserve current security, business outcomes and passing flows.

Next workflow: `$xsyncrai-propose xSyncrAI-073`. No application code, paid provider run, OpenSpec proposal, or demo deadline commitment is included in this capture.
