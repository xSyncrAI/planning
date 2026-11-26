# xSyncrAI-076 — Present reconciliation checks as prioritized outcome cards

| Field | Value |
| --- | --- |
| Status | Done — acceptance verified; archived at user request |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-036, xSyncrAI-049, xSyncrAI-057, xSyncrAI-073 |
| OpenSpec change | [present-prioritized-check-outcomes](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/proposal.md) |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: Open a review row: right-side Reconciliation checks panel, passed-check summary and prioritized outcome cards beneath the evidence-backed explanation.

## Scope and integration boundaries

This is the check-results presentation slice of 058. The existing 058 story continues to own full reviewer decisions, corrections, reruns and audit integration; this follow-up must not claim those actions are delivered.

Proposal confirmed November 25, 2026 after read-only exploration: case-wide reported-check totals and global priority, reusable cards, and server-proven check-specific human resolution. Human resolutions retain deterministic failures and do not increase pass counts. Pending/failed/unsupported results remain explicit; not-applicable checks are separately excluded from the denominator.

Planning artifacts: [proposal](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/proposal.md), [design](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/design.md), [case-inspection delta](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/specs/case-inspection/spec.md), [implementation tasks](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/tasks.md). The additive application read preserves existing checks/explanation/history APIs. No blocking product questions remain. Native OS focus and native screen readers were not exercised; browser keyboard behavior and accessible labels were verified.

All four listed prerequisites are Done. Coordinate component integration with active `improve-read-only-case-review` and other 058 slices; 058 remains In Progress.

## Verification and next workflow

Delivered the additive `check-outcomes-v1` read and reusable prioritized cards. Case-wide totals use reported checks, with explicit exclusions/unavailability; global server order and observation-bound cursors preserve consistency. Canonical explanations and current semantic resolution applicability remain server-owned. Public card IDs distinguish local/shared storage namespaces. Contract candidate [21.0.0](../backend/contracts/releases/21.0.0/migration-plan.md) preserves existing endpoints; the earlier local 20.1.0 candidate remains immutable.

Verification on November 25, 2026:

- Frontend: all 512 tests passed with `npm --prefix frontend run test -- --maxWorkers=4`; two subsequently added boundary tests passed in the 24-test targeted run. Typecheck/lint, production build and frontend contract checks passed. Existing ref-access lint warnings and bundle-size guidance remain. An initial default-worker run timed out in an unrelated login test during concurrent Docker builds; the four-worker run passed.
- Backend: full suite had 722 passes, 10 skips and five localhost-socket sandbox failures. Rerunning the scanner file with localhost permission passed all 38 tests (five skips). Targeted case/history/decision/contract coverage passed 83 tests. Aggregate contracts and Ruff checks passed.
- [Database acceptance](evidence/xSyncrAI-076/database-acceptance.log): real authorized PostgreSQL reads over 109 synthetic checks, exact totals, shared identity collisions/deduplication, missing explanation/identity coverage, stale/conflict/access denial and unchanged business fingerprints; real durable deterministic workflow, partial/multiple human resolutions, scoped receipts and correction/rerun recovery passed. A competing-load rerun timed out once; the clean retry passed. [Projection boundaries](evidence/xSyncrAI-076/projection-boundaries.log) additionally exercise database timeout, oversized values, missing capability and cross-case cursors.
- [Browser acceptance](evidence/xSyncrAI-076/browser-acceptance.log) and [summary](evidence/xSyncrAI-076/acceptance.json): real sessions/API/database at 1440px and 390px, stable case-wide totals across pages, exact long decimals, technical expansion, keyboard/focus, responsive containment and unchanged business fingerprint passed. [Desktop](evidence/xSyncrAI-076/check-cards-1440.png), [narrow](evidence/xSyncrAI-076/check-cards-390.png) and passed-card screenshots are retained. Visual inspection passed; [color calculations](evidence/xSyncrAI-076/contrast.json) exceed 4.5:1 for the seven checked text/state pairs.
- Strict OpenSpec validation, backlog consistency, local links and diff checks passed. All test containers/volumes were cleaned up. No paid provider calls, production-data changes, commit or push occurred during verification; archival is recorded below.

Limits: browser fixtures are explicitly persisted synthetic checks, not a claim of production reconciliation accuracy. Human-resolution authority is exercised through the real workflow/decision database harness and component tests; native assistive technology remains unverified. 076 supersedes the older 058 slice's within-page/collapsed-pass presentation while preserving its source/navigation and existing write controls. 058 remains In Progress.

Next: no further workflow is required for 076. Future changes should use a separate story/change; 058 remains outside this completion.

Sync event (November 25, 2026): merged six requirements into the maintained [case-inspection specification](../openspec/specs/case-inspection/spec.md), preserving its original Purpose and scenarios. `openspec validate --specs` passed all 35 capabilities; three existing long-requirement warnings remain in unrelated analysis-persistence/workspace-navigation specs. Strict validation of this change passed. Story status remained In Review during sync.

Archival event (November 25, 2026): the user requested sync and archive after the completed acceptance handoff. Verified all four schema artifacts and all 12 CLI-counted tasks complete, verified the spec merge, then archived to [2026-11-25-present-prioritized-check-outcomes](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/proposal.md). This request supplies archival acceptance; no separate independent reviewer sign-off is claimed. Marked only xSyncrAI-076 Done based on the retained implementation/acceptance evidence. Native assistive-technology limits and unrelated spec warnings remain recorded. Archive links, active inventory, backlog consistency and diff checks passed. No commit or push performed.
