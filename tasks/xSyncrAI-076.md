# xSyncrAI-076 — Present reconciliation checks as prioritized outcome cards

| Field | Value |
| --- | --- |
| Status | To Do — backlog capture only |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-036, xSyncrAI-049, xSyncrAI-057, xSyncrAI-073 |
| OpenSpec change | None — proposal required before implementation |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: Open a review row: right-side Reconciliation checks panel, passed-check summary and prioritized outcome cards beneath the evidence-backed explanation.

## Scope and integration boundaries

This is the check-results presentation slice of 058. The existing 058 story continues to own full reviewer decisions, corrections, reruns and audit integration; this follow-up must not claim those actions are delivered.

Starting implementation references (inspect current behavior before proposing): frontend/src/cases/Workspace.tsx; frontend/src/cases/Analysis.tsx; tasks/xSyncrAI-058.md (backlog story; task file may not exist yet).

## Verification and next workflow

Implementation and verification are pending. Follow the story's acceptance criteria for API/component regression coverage and visual desktop/narrow review. Use synthetic evidence; mock simulations and design controls are not backend completion evidence. Preserve current security, business outcomes and passing flows.

Next workflow: `$xsyncrai-propose xSyncrAI-076`. No application code, paid provider run, OpenSpec proposal, or demo deadline commitment is included in this capture.
