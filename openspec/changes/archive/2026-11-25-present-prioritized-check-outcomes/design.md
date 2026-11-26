# Design

## Context

See [proposal](proposal.md) for motivation and [case-inspection delta](specs/case-inspection/spec.md) for behavior. This cross-module API/UI change requires a design because identity joins, current decision applicability and pagination affect correctness.

Observed: `Analysis.tsx` reads bounded `/explanation` pages, validates analysis identity, chooses Review next from the first page and collapses passes. `checkPresentation.ts` sorts by type; `CheckCard.tsx` preserves exact compared strings and expandable backend prose. `/explanation` exposes canonical IDs and only pass/fail/unable-to-evaluate. `/checks` exposes storage IDs and broader execution/result states. They cannot be joined by equal IDs. Existing history reads and decision policy retain semantic-basis applicability; only completed failed business checks are resolvable. The mock's fixed seven checks and case-wide resolved inference cannot be copied.

## Goals / Non-Goals

**Goals:** One bounded read supplies truthful case-wide coverage, priority, accepted-result values and proven resolution metadata. Reuse current presentation and guarded source/history readers.

**Non-Goals:** Alter deterministic evaluation or eligibility, create write actions, add provider calls, build a replacement history viewer or infer missing rule execution. No full-result browser fan-out or workflow-service changes.

## Decisions

### Add a separate prioritized read representation

Plan `GET /api/v1/organizations/{org}/cases/{case}/check-outcomes` with the existing bounded limit/cursor convention (maximum 100 items). Keep existing `/checks` and `/explanation` unchanged. A separate endpoint avoids silently changing ordering or widening enums for existing consumers. Publish a projection version, organization/case/analysis IDs, input revision, case version, current flag and resolution observation token.

Each item carries a deterministic case-scoped public identity (local/shared namespace UUID), its separate `storage_check_id`, optional explicitly mapped canonical explanation identity, scope/line/shared context, execution state, raw result, reason/category, display state, exact compared strings, available explanation/fragment links, scoped citation links and optional applicable decision/receipt identity. Missing explanation is explicit. Join canonical explanations through the persisted canonical-check mapping, never check type, prose or coincident UUIDs. Shared projections count once by canonical identity within the selected case; contradictory/missing identity mappings make coverage unavailable rather than silently dropping checks.

### Define totals over reported checks

The source cohort is all retained checks associated with the case's accepted result, including shared participation projections, irrespective of whether an explanation exists. Return exact nonnegative integer strings: reported, applicable, passed, review_needed, not_evaluated, human_resolved and not_applicable, plus coverage availability/reason. Applicable equals reported minus explicit not-applicable. The four main state counts partition applicable; passed requires completed/pass. A completed/not-applicable check is excluded and displayed separately. Noncompleted states, null/unknown results and unsupported evaluation are not evaluated, never passed. Unknown future semantics degrade to explicit unavailability rather than optimistic parsing.

The heading says “X of Y reported checks passed”; supporting text clarifies exclusions and that this is reported coverage, not a guarantee every possible policy rule executed. Zero applicable is “No applicable reported checks,” never “All passed.” Missing/legacy cohort authority yields unavailable totals; dependency failures return safe service unavailability. Historical totals remain explicitly historical.

### Compute resolution applicability on the server

Reuse the established semantic-basis/decision-applicability evaluation and persisted issue/check mapping used by current decision/history paths. Only a completed failed business check with a currently applicable explicit resolve receipt becomes human-resolved. Retain raw fail and display “Recorded result: failed; human resolution recorded.” Unknown/unprovable mappings retain review-needed with applicability unknown. Case status, rejection and request-information never supply resolution. Stale accepted results do not receive current resolution authority; existing history retains prior receipt applicability. Do not call policy code that writes or promotes outcomes during reads.

### Order and fence the complete projection

Compute states before pagination; order review-needed, not-evaluated, human-resolved, passed, then not-applicable, followed by stable check type/scope/identity keys. Aggregate and select rows in one authorized consistent database snapshot. Bind continuations to org/case/result/input revision/case version/projection version and a deterministic observation of relevant resolution receipts/applicability. Recompute that observation on continuation; changes return 409. Use existing query timeouts and response budgets; avoid per-item history requests or loading all items in the browser. No database migration is planned; persisted identities and existing applicability records are the source. Missing legacy proof remains unknown.

### Reuse cards and integrate Review next

Adapt `Analysis`, `CheckCard` and presentation helpers to validated outcome projection data. Review next uses the first globally prioritized actionable result from the same observation. Keep each check once in the check list and make Review next a short linked summary rather than removing its card or duplicating full details. Show case-wide totals above cards; bounded Previous/More controls preserve established pagination focus. Use static check/alert/clock/shield icons, visible labels and shared theme success/warning/neutral/info accents; not-applicable is separately labeled. Match mock density without clipping long values. Retain exact comparisons, shared-finding notes, technical prose, existing source/citation inspection and history navigation. Do not claim case-level citations belong to a particular check without an explicit mapping.

Client reads validate all context, totals, enums, identity uniqueness, same-case continuations and schema version, abort old scopes and discard late results. 401 follows session handoff; 403 clears private results; 409 discards the invalid observation and offers refresh. Stale analysis is visibly historical and does not borrow current currency or resolution authority. Existing correction/rerun/decision components remain outside the reusable cards.

## Risks / Trade-offs

- Applicability evaluation adds read cost -> batch existing joins/evaluation, bounded timeouts and large synthetic-cohort tests; fail unavailable rather than partial totals.
- Legacy canonical identity or resolution proof is absent -> explicit coverage/applicability limitations, no guessed joins or human resolution.
- Active 058 changes touch the same components -> preserve current Review next, source readers, controls and focus behavior in integration regressions; this proposal adds requirements without rewriting that change's artifacts.
- Global priority can change after a decision -> observation-bound 409 and explicit refresh instead of unstable traversal.
- Compact styling can reduce readability -> desktop/narrow screenshots, long values and actual keyboard checks before completion.

## Migration Plan

Deploy the additive backend read and published contracts first, then the frontend consumer. Run existing case/history/decision contracts alongside the new projection tests. No business-data rewrite or workflow rollout is required. Rollback the frontend consumer to existing readers and remove/disable the new route only after no consumer depends on it; stored outcomes and receipts are untouched. Update backend/frontend owning docs and contract examples during implementation.

## Open Questions

No blocking product decisions remain. Exact theme spacing and icon sizing can be settled during visual verification without changing the contract. Native screen-reader verification availability must be recorded honestly in acceptance evidence.

## Implementation contract note

The finalized candidate is 21.0.0, with a migration plan preserving the earlier local 20.1.0 candidate. Local and shared storage UUIDs can legally collide; explicit storage identity plus a namespaced public card identity prevents accidental omission or duplicate React keys. No persisted business identity is rewritten.
