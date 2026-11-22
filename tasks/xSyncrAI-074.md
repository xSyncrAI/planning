# xSyncrAI-074 — Show durable batch progress with an animated stage carousel

| Field | Value |
| --- | --- |
| Status | To Do — backlog capture only |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-038, xSyncrAI-039, xSyncrAI-045, xSyncrAI-050, xSyncrAI-054, xSyncrAI-073 |
| OpenSpec change | None — proposal required before implementation |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: New batch animated processing dialog; centered five-icon carousel, explanatory text, floating tinted cards and View progress banner.

## Scope and integration boundaries

Reuse delivered job/dispatch infrastructure. Proposal must define a versioned scoped progress contract and how aggregate batch stages represent concurrent files. Fixed two-invoice outcomes and timing in the mock are simulation mechanics. Missing telemetry must display unavailable/pending rather than manufactured progress.

Starting implementation references (inspect current behavior before proposing): frontend/src/intake/AnalysisStart.tsx; frontend/src/cases/Analysis.tsx; backend/ANALYSIS.md; agentic-workflow/PIPELINE.md.

## Verification and next workflow

Implementation and verification are pending. Follow the story's acceptance criteria for API/component regression coverage and visual desktop/narrow review. Use synthetic evidence; mock simulations and design controls are not backend completion evidence. Preserve current security, business outcomes and passing flows.

Next workflow: `$xsyncrai-propose xSyncrAI-074`. No application code, paid provider run, OpenSpec proposal, or demo deadline commitment is included in this capture.
