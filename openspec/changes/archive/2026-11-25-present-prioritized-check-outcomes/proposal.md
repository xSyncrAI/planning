# Proposal

## Why

xSyncrAI-076 needs a compact, prioritized view of reconciliation outcomes matching the refreshed mock. Existing cards group results only within a loaded explanation page and lack case-wide totals and check-specific human-resolution presentation.

## What Changes

- Present reusable outcome cards with labeled icons, semantic accents, readable exact comparisons and retained technical explanations/source access.
- Supply an additive application API projection with case-wide reported-check totals and globally ordered bounded pages: review-needed, not evaluated, human-resolved, then passed.
- Show human resolution only from server-proven applicability to the individual check; preserve its deterministic result and exclude resolutions from pass counts.
- Explicitly represent pending, unsupported, failed execution, not-applicable, stale and unavailable results without inventing passes or a fixed seven-check denominator.
- Reuse this presentation in the existing case workspace; retain 058 ownership of decisions, corrections, reruns and history interactions.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `case-inspection`: Add version-bound prioritized check reads, authoritative cohort totals, resolution applicability and accessible outcome-card presentation.

## Impact

Story: [xSyncrAI-076 task](../../../../tasks/xSyncrAI-076.md); acceptance: [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.json). All listed prerequisites (036, 049, 057, 073) are Done; 058 remains In Progress.

Affected areas: `backend/src/case_models.py`, case inspection/business inspection routes and projections, existing decision-applicability helpers, published HTTP contracts; `frontend/src/cases/Analysis.tsx`, `CheckCard.tsx`, `checkPresentation.ts` and related tests. No workflow/provider calls or new dependencies are planned. Preserve existing `/checks` and `/explanation` contracts through a separate additive read representation.

Experience reference: [mock](../../../../mocks/index.html) `detailPage()` / `checks(c)` and [walkthrough](../../../../mocks/README.md), right-side Reconciliation checks panel. The fixed sample matrix and case-status-based mock resolution inference are simulations, not runtime authority.

Owning boundaries: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [HTTP contracts](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md), maintained case-inspection specification. Coordinate with active `improve-read-only-case-review`: 076 supersedes its within-page/collapsed-pass presentation in the current workspace while retaining guarded sources and navigation. Existing API consumers remain compatible.

No reconciliation policy, payment authority, decision/correction/rerun implementation, new history viewer, model invocation, evaluation claim or 058 completion is included.
