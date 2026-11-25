# Design

## Context

See [proposal](proposal.md) for motivation and story ownership. This is a cross-cutting frontend presentation change, so design is required. The current theme supplies terracotta primary/focus colors and an ivory background. `WorkspaceLayout` and `AccountLayout` hardcode navy/peach accents; Overview, intake upload areas, queue borders and placeholders contain independent neutral colors. Case components largely consume MUI palette keys, but explanations, evidence viewers, nested accordions and portaled dialogs need visual review. Existing account, session-transition, intake and case tests exercise behavior worth preserving.

The final CSS overrides in `mocks/index.html` supersede earlier rules in the same file and earlier experiments in `mocks/README.md`. The user accepted replacing the conflicting warm/terracotta requirements in workspace-navigation and owner-account-onboarding. Only change deltas are authored here; main specs are updated by a later sync/archive workflow.

## Goals / Non-Goals

**Goals:** One source for reusable surface and interaction roles, predictable MUI inheritance, and scoped visual evidence across current screens. Future pages consume the same tokens.

**Non-Goals:** Theme switching, a new component library, layout redesign, new APIs or provider calls. Do not add 074's carousel/telemetry, 075's queue filters/navigation/animations, 076's prioritized check behavior, 058 review actions or 059 evaluation content.

## Decisions

### 1. Centralize semantic roles in the existing theme module

Keep the current MUI ThemeProvider and `frontend/src/theme/theme.ts`. Define shared palette/surface roles there (typed custom theme fields where needed) and consume them through MUI keys or shared exported tokens. Retain typography, radius and the 800px navigation breakpoint. Avoid another provider or raw mock CSS: either would increase cascade and inheritance risks without helping this scoped change.

Use these final mock reference values:

| Role | Reference |
| --- | --- |
| Canvas / optional ambient gradients | `#e9eff5`; `#c9deeb80` and `#dbe4f280` |
| Content / evidence paper | `#ffffff` |
| Top bar / panel header | `#fafdff`; gradient `#f7faff` to white |
| Panel border / subtle shadow | `#d5e0e8`; `0 5px 18px #243d5610` |
| Primary / hover / tint | `#5154b8` / `#3c3f91` / `#eeedfc` |
| Keyboard focus / navigation selected edge | `#7376d4` / `#a4a8fa` |
| Navy navigation / light brand accent | `#152934` / `#b8baff` |
| Explanation surface / text | `#eef4fa` / `#405970`, heading `#496d92` |
| Source surroundings | `#edf2f7` |
| Processing dialog / header | `#edf3f9` / `#f7faff` |
| Processing information / guidance | `#e5eef8` / `#f8fbfe` |

These values are references, not proof of contrast. Measure rendered foreground/background pairs, including gradients and hover/selected states. Darken an individual foreground or add an indicator boundary when necessary to satisfy the spec while preserving the accepted hue. Keep semantic warning/success/error/info roles separate from brand colors; preserve intentional amber review states and stage colors.

### 2. Combine component defaults with explicit surface roles

Use MUI defaults for common Paper, Dialog, table header, field, button, link and selection states. Apply role-specific styling to workspace/account navigation, explanation sections, evidence surrounds and panel headers. Give existing dialogs cool headers and readable bodies; export processing-specific roles for 074, but do not create a production processing dialog just to demonstrate tokens. If absent, verify those roles with an isolated development/test rendering and label that evidence as a component preview.

Do not apply global white backgrounds to every Paper-like element: Drawer, alert, nested accordion and document paper have different roles. Likewise, a global amber-to-indigo replacement would corrupt semantic warning states. Replace known superseded literals in layouts, Overview, intake upload areas, queue borders and PlaceholderPage; audit other current components for local overrides. Account forms inherit the cool canvas with white inputs/content where present, preserving their current structure.

### 3. Preserve delivered interactions and ownership boundaries

Style current case inspection, correction/history/rerun dialogs and extraction/matching feedback as delivered in this checkout, without introducing additional workflow behavior. Maintain session checking, frame stability, focus restoration, request recovery, queue context and original evidence access. Theme the evaluation/client placeholders honestly until their stories deliver content. Source data, outcomes and payment disclaimers retain their existing authority and meaning.

### 4. Verify actual rendered states with existing behavior coverage

Run `npm run check` and `npm run build` from `frontend/` with supported Node 24. Reuse account, WorkspaceTransitions, intake, case/history/correction/rerun and source viewer regressions rather than adding tests that merely repeat hex constants. Add a focused regression only for an uncovered functional issue introduced by styling.

Review the production build at a representative desktop size (1440px) and 390px. Use synthetic owner/evidence data and the existing local environment or isolated fixtures; no paid provider execution is required. Capture account login plus validation/result states; Overview; batch upload/finalization and analysis-start feedback; Evidence library/table; queue selected/disabled controls; case explanation and original-source inspection; an available correction/history dialog; and the Evaluation placeholder. Exercise hover, keyboard focus, selected, disabled, loading and semantic alerts, checking text wrapping, table scrolling, modal focus/dismissal and absence of page overflow. Inspect long explanations and evidence comparison tables explicitly.

Retain screenshots and a short matrix under `tasks/evidence/xSyncrAI-073/`, recording viewport, route/state, real-service versus isolated fixture/preview, contrast measurements and limitations. Representative screenshots are required; a passing JSDOM suite cannot establish visual acceptance. Check reduced-motion settings do not gain new animation. All runtime feedback remains grounded in existing data.

## Risks / Trade-offs

- Global MUI overrides can affect nested or portaled components → inspect dialogs, Drawer, accordions, alerts and document viewers individually.
- Brand focus color can lose contrast against tinted backgrounds → measure adjacent colors and add a contrasting boundary when needed; retain clear non-color selection cues.
- Concurrent case-review work can introduce fresh local styles → consume shared roles and re-audit the final diff without changing that work's behavior.
- Processing and Evaluation are partly deferred → provide reusable roles and explicitly distinguish component previews/placeholders from delivered product functionality.

## Migration Plan

No data migration or API rollout is needed. Ship as a frontend build after checks and visual review. Roll back the scoped frontend styling changes/build if regressions appear; avoid reverting unrelated case-review work. Keep 073 To Do during planning, move to In Progress only for implementation, and record evidence before claiming acceptance. Historical 051/052 Done records remain intact.
