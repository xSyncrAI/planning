# Design

## Context

See [proposal](proposal.md) for motivation and the [original brief](../../../../tasks/xSyncrAI-077.md) for the retained detailed targets. Baseline source is `0815f61b064e33c33f726c0441b6e3f01182680d` (clean before this plan). No matching active change existed. 057/073/075/076 are Done; 058 is In Review with archived `complete-case-review-functionality`, not the older In Progress baseline described in the original brief.

Pinned reference at this revision:
- `mocks/index.html` SHA256 `c362172193c31fafc6d450163985fbf093fd87b55c35968d7d920f5f82ff75e9`.
- `mocks/README.md` SHA256 `69e7698f53b8786a10a3f494a00c0a7288002566acb4f0640f6b620755191972`.

Source audit confirms queue columns in `Workspace.tsx` split Supplier from Invoice/PO, omit result, use fixed 118px rows and expose identifier fields by default. `QueueCards.tsx` lacks reference icons and puts observation/coverage prose in the primary composition. Case rendering stacks independent components. `CaseRow` has identity, amounts and state but no display-result projection; `case_inspection.py` already owns persisted rule-category mapping, effective state and guarded exact price discrepancy. Extend those semantics rather than inventing browser outcomes.

The mock's final cascade retains 224px navigation, 76px desktop/64px narrow topbar, page padding 34px/38px desktop, max-width 1660px, 29px heading, 15px stat gaps, 290px desktop aside (320px above 1500px), 22px layout gaps, stacking at 1200px and mobile navigation at 800px. Later blue-slate/white/pale-blue and indigo overrides win over original terracotta/ivory experiments. Accessibility contrast requirements outrank low-contrast literal sample colors; record any approved visual adjustment.

Saved 075 desktop/390px queue and 058 independent desktop decision captures were visually inspected: oversized cards/filters, dense technical state and vertically stacked case panels are observable. These are earlier data/builds, not fresh matched app/mock captures. A complete fresh baseline visual audit is still pending; it must be completed and this matrix extended before layout implementation. No planning screenshot or functional evidence here establishes parity. Prior evidence is retained under `tasks/evidence/xSyncrAI-075/` and `tasks/evidence/xSyncrAI-058/`.

## Goals / Non-Goals

**Goals:** Compose delivered behavior into the reference hierarchy, supply missing bounded data, preserve authority and reading intent, and make every gap independently reviewable.

**Non-Goals:** New policy/rules/provider execution, messaging, payment, acceptance of 058, unrelated-page redesign, replacement of functional history/mutation protocols, or mock sample claims in runtime.

## Decisions

### 1. Preserve functional components and use shared layout tokens

Keep React/Material UI and DataGrid initially. Extract composition boundaries in `Workspace.tsx` while preserving keyed scope, response fences, recovery registration and focus IDs. Reuse delivered `CaseSources`, `CaseHistory`, `CaseRunHistory`, `CaseCorrection`, `CaseRelationships`, `CaseRerun`, `CaseDecisions`, `Analysis` and check cards. Separate presentation wrappers from read/write state; do not remount draft-bearing controls merely when rearranging panels. Retain same-authority foreground recovery and clear it on authority changes.

A native table rewrite would increase keyboard/virtualization/return-focus risk; it is not planned. Style compact rows with bounded wrapping and explicit detail disclosure for exceptional long content. Confirm density against real mixed cases, not only the sample. If DataGrid cannot meet the reference, revise this design with explicit widget rationale and preserved interaction tests before replacement.

Shared tokens should describe dimensions/spacing/type alongside palette. Scope review-specific rules locally. Align the real organization selector and sign-out rather than copying the mock account identity. Shared-shell checks include Overview, accounts and intake.

### 2. Supply result summaries with the collection

Add a bounded `reconciliation_result` object to collection rows: availability/reason, accepted-result identity, current/historical basis, bounded ordered category labels, exact issue count and explicit additional-items indication. Use the existing deterministic persisted issue/check mapping, including shared participation and proven resolution applicability. Mixed cases show multiple categories/count rather than one invented dominant exception. Unknown coverage remains unavailable; a pass label requires supported completed deterministic results. Do not repurpose the existing price-only discrepancy into general exposure or calculate money in the browser.

Compute summaries under the same authorized transaction/observation as row/count selection. Use bounded aggregates over the selected page; measure representative large-result query plans. No per-row HTTP detail requests and no full browser traversal. Keep old consumers and existing cursors compatible. Version schemas/examples and update strict frontend parsers. An old API missing the field produces explicit capability unavailability, not fabricated results or final acceptance.

### 3. Add one scoped context read

Plan `GET /api/v1/organizations/{org}/cases/review-context` with the same validated organization/status-or-cohort/search/type/supplier/batch filters as the queue, excluding page cursor and page size. Register its static route before case-ID routes. Return explicit availability, observation time, effective scope, selection basis, at most one candidate bound to case/version/result, at most four evidence references with additional-source indication, and bounded pack/batch context. Evidence links retain independent current content security checks.

Select the first awaiting-review case in existing server order intersected with the effective filters; sidebar text states this ordering, not AI recommendation. Query selection on the server; no browser scanning through many pages. All/waiting/cleared/filtered-empty views distinguish no actionable match from global completion. Sidebar and table remain independent live observations; a version conflict requires context refresh. No user rationale, model explanation or pricing-notice assertion is inferred from category labels.

Pack/version appears only from stored authorized identity. Do not call pack version a policy version without proof. Mixed context is explicitly mixed; unavailable metadata is labeled. Evidence-navigation items are real scoped references, never a fabricated paper preview. New reads obey role authority, denial clearing, timeout and correlation conventions; no provider calls or side effects.

### 4. Recompose case content without changing business meaning

Use invoice/supplier h1, adjacent status and compact metadata; date comes from current effective fields and absent date stays unknown. Input revision and selected logical request identity remain separate; retries are not run counters. Comparison/duplicate regions precede the columns and retain multi-line/shared findings, exact values and citations. Avoid client arithmetic and the fixed one-line mock formula.

Left: real source selection/inspection plus activity, corrections, decision receipts and revision/run discovery. Right: grounded accepted explanation, prioritized reusable checks and existing decision preparation. Keep correction, relationship and rerun paths reachable through clear actions/disclosures; they remain separate explicit commands. Matching suggestions retain an advisory heading. Technical IDs are available as secondary detail, while friendly scope names require proven joins. Unsupported original previews use explicit format/unavailable content instead of simulated invoice paper. Do not lose bounded pages, exact fragments, historical currency or recorded/current applicability.

At 1200px and below, stack in deliberate reading order; at 390px keep controls and exact values readable, with contained comparison/grid scrolling. Do not copy the mock's mobile hiding of necessary processing context without an equivalent accessible disclosure.

### 5. Trace every gap to implementation and evidence

The matrix below is the initial source/saved-image audit, not closure evidence. Owner for all rows is the future 077 implementer (currently Unassigned); functional coordination owner is 058/Hao Huynh. Every row remains OPEN until matched visual and behavior evidence or explicit approved disposition is linked. Extend it for any newly discovered gap and visible mock interaction; do not delete rows.

| Gap | Reference/current observation | Components and dependency | Planned result | Validation |
| --- | --- | --- | --- | --- |
| G01 | shell/topbar/account/page/footer proportions differ; saved images and source | WorkspaceLayout/theme, real session context | final mock geometry, identity/menu/selection retained | matched shell captures; shared account/Overview/intake keyboard checks |
| G02 | mock exception h1; app Review queue h1 | Workspace heading, batch route | mock heading/eyebrow/copy/action hierarchy with accessible route names | desktop/390 heading/action captures and role navigation |
| G03 | compact icon stats vs large purple cards/prose | QueueCards, summary API unchanged | icons/semantic values/concise copy, scope/coverage disclosure, both review selected | mixed currency/large/null values, keyboard/reset tests and captures |
| G04 | compact filterbar vs expanded UUID form | Workspace/query | search icon/type row only; identifier inputs removed by user direction, deep links retained | debounce/reset/deep-link/cursor tests; compact filterbar captures |
| G05 | combined supplier/invoice with initials absent | grid columns, existing identity fields | five-column identity grouping and PO detail | long/unknown/duplicate identities, row click/text selection/return focus |
| G06 | result column absent | CaseRow/case_inspection/contracts | authoritative bounded result object | mixed/stale/resolved/unknown/shared API and rendering checks |
| G07 | compact rows vs fixed 118px and repeated state | DataGrid/States/queue.css | reference density, compact badges and secondary processing/freshness | exact amounts, wrapping, hover/focus/pulse/reduced-motion captures |
| G08 | sidebar absent | review-context projection | ordered candidate, real evidence/context, honest absence/failure | filtered/multi-batch/no-actionable/denial/outage tests and captures |
| G09 | batch strip absent | context plus batch summary/navigation | explicitly scoped batch strip with distinct review/processing | batch scope decision, counts/version/navigation and empty/error captures |
| G10 | generic heading/large card vs invoice identity/meta | CaseSummary/current detail/history | compact real metadata with unknown/multi-issue/run distinctions | current/stale/no-run/date-null and long identity captures |
| G11 | comparison/duplicate hierarchy differs | Analysis/CheckCard/DuplicateComparison | prominent grounded comparison with participant/source links | price/quantity/multi-line/shared/duplicate candidate inspection |
| G12 | sources/history stacked after analysis | CaseSources/SourceQuickLook/history/recovery | source/history column; real type selection and format-aware content | multi/missing/unsupported sources, denial, original access and citations |
| G13 | checks/advice/actions separated into large panels | Analysis/checks/matching/correction/relationships/rerun/decisions | grouped explanation/check/decision column, existing explicit protocols | scoped review/partial decisions/retries/Save & next and dialog captures |
| G14 | no complete interaction/state comparison | history/run history/all review controls | complete state and interaction coverage with independent visual acceptance | desktop/390/intermediate, focus/errors/long/pending/reduced-motion/contrast |

Interaction inventory to expand during baseline audit: shell navigation/menu/sign-out/membership, all four cards, search/type filters, row and supplier activation, table paging/refresh/return, New batch, sidebar evidence/candidate, View batch, comparison and duplicate-peer links, source tabs/citations/originals, check paging/details, correction field/line/evidence review/save/retry, relationship commands, explicit rerun/retry, decision selection/review/save/retry/receipt/Save & next, history tabs/pages/revision/run/exact fragments, disclosure/dismissal and error recovery. Mock designer animation controls, sample reset/login shortcuts, simulated messages/sources and combined correction/automatic-clear behavior retain the documented production boundaries; this does not waive any in-scope interaction.

### 6. Evidence is a release gate

Before layout work, create fresh comparable app/mock baselines at 1440px and 390px, zoom 100%, recorded fonts/browser/viewport height, equivalent scenario and scroll positions; settle animations and record motion preference. Identify actual app build rather than trusting a local port. Preserve mock content hashes, frontend/backend/workflow images/source and fixture identities. Store comparison artifacts under `tasks/evidence/xSyncrAI-077/` during apply. No synthetic fixture labels enter runtime data.

Repeat matched views after implementation for all matrix states. Capture real body content and controls, not only headings or offscreen history. Record differences with annotations or side-by-side images and separate legitimate data differences from layout differences. Independent review compares the app directly with the pinned mock and full interaction inventory. Every gap requires evidence or explicit approved exception plus owning work/acceptance consequence. Retained environment manifests must identify running source/build versions and any mixed-version limits. Native OS-focus/screen-reader limits remain explicit, not claimed from DOM assertions.

## Risks / Trade-offs

- Missing fresh baseline captures → complete the specific capture/matrix gate before layout implementation; the source audit is not a visual acceptance substitute.
- Added projections could become expensive → bounded server-side aggregates, selected-row plans and large synthetic dataset checks; no HTTP fan-out.
- Layout refactoring could lose drafts/focus/recovery → preserve stable component identity and recovery registration, test actual foreground validation and asynchronous removal/error paths.
- Mock contains unsupported claims → authoritative fields, explicit unavailability and separately approved dispositions; no silent placeholder waiver.
- Compact UI can hide needed detail → named keyboard-accessible disclosures, exact values and source/history navigation remain inspectable.
- Shared theme changes can disturb delivered pages → focused screenshot/keyboard regressions across account/Overview/intake, keeping review rules local.

## Migration Plan

Deploy additive backend projection/contracts first, then frontend. Reuse existing persistence; add an index only if measured plans justify it and document its lifecycle checks. No business-data rewrite. Rollback frontend layout independently, then stop using additive reads; retain immutable corrections, decisions and histories. Older APIs produce explicit missing-capability states and cannot satisfy final acceptance. Rebuild a retained environment only when authorized by apply scope and record its actual version identity.


## Apply baseline audit — November 27, 2026

Fresh real-session app and pinned mock queue/case captures now exist at 1440x1100 and 390x1100. See [baseline audit](../../../../tasks/evidence/xSyncrAI-077/baseline-review.md), [manifest](../../../../tasks/evidence/xSyncrAI-077/baseline/manifest.json) and [expanded interaction matrix](../../../../tasks/evidence/xSyncrAI-077/interaction-matrix.md). These supersede the earlier missing-baseline statement above. Same browser, zoom, computed font stack, settled reads, reduced motion and top scroll are recorded. Legacy persisted price fixtures and native mock price scenarios have explicitly different source/comparison richness; this is baseline structural evidence, not final current-pipeline acceptance.

All G01–G14 remain open for implementation/acceptance; observed differences and data limitations are recorded per group. The pending multi-batch scope choice remains unresolved and is not inferred from the apply invocation.

## Confirmed batch scope — November 27, 2026

The user selected the suggested review's batch, clearly labeled, for organization-wide queues. Batch-filtered queues retain their selected batch even when no actionable candidate exists. The strip describes that whole batch (not the filtered row subset); organization-wide queues with no actionable candidate show explicit batch-context unavailability rather than arbitrarily choosing a latest batch. Tests cover these states under task 2.3.
