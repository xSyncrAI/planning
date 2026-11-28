# 077 review interaction matrix

Baseline owner: 077 implementer (Unassigned). Functional coordination: 058/Hao Huynh.
All rows remain OPEN for independent acceptance. Author verification is linked in
[verification.md](verification.md); capture targets below do not themselves establish acceptance.
Pinned reference/hash and structural G01–G14 matrix live in the change design.

| Interaction / state | Gaps | Existing behavior / dependency | Verification target |
| --- | --- | --- | --- |
| Workspace destinations, selected nav, menu open/close/Escape, account context, membership switch, sign-out | G01/G14 | WorkspaceLayout/session; actual roles only | shell desktop/390; keyboard, expired/revoked account; shared-page regression |
| Procurement heading and New batch | G02 | Existing Batches authorized flow; read-only Browse batches retained | queue header + actual navigation by role |
| All/clear/review/amount cards, paired selected review cards | G03 | Summary and combined server cohort; separate live observations | all/selected + keyboard and card-reset tests |
| Large/exact/negative/multi-currency/null values and coverage | G03/G07 | Exact string summary/row APIs; no numeric coercion | long/multi-currency cards and rows, scope disclosure |
| Search, exception type, supplier/batch identifier deep links, reset | G04 | Existing debounce/query/cursor validation | filtered deep links + single search/type row, keyboard; identifier inputs removed by user direction |
| Supplier action, ordinary row click, text selection, embedded/modified clicks | G05/G07 | DataGrid + return-context recovery | first/later-page round trip, return focus/scroll |
| Result labels and mixed/human/stale/unsupported findings | G06 | NEW bounded row projection, persisted checks/shared applicability | actual-database projection tests + mixed rows |
| Page size/next/previous/refresh/browser back/forward | G04/G07 | Bounded server paging and exact total_count | multi-page keyboard/filter-count parity |
| Review/waiting/completed/rejected/pending badges, hover/focus, reduced motion | G07 | Existing status semantics; no new outcome inference | mixed-state captures, contrast/motion assertions |
| A closer look / suggested-next-review / Review evidence | G08 | NEW context read; deterministic actionable candidate under effective filters | candidate/no-actionable/empty/outage/conflict; real links |
| Supporting evidence and processing context | G08 | NEW bounded context; existing guarded content/provenance | real missing/multiple/revoked sources; pack/version truthful |
| Batch strip/View batch; multi-batch/selected-batch/no-candidate | G09 | User-approved suggested review's batch when organization-wide; selected batch when filtered; actual whole-batch summary | scoped strip/nav and failed-context observations |
| Invoice/supplier/status/meta; date/issue/revision/run | G10 | Existing detail/history; unavailable stays unknown | normal/no-run/stale/multiple-issue header |
| Invoice/PO/receipt/difference comparisons | G11 | Existing accepted checks/comparisons, no browser arithmetic | multi-line/shared/unknown exact measures |
| Duplicate-peer opening and independent decisions | G11/G13 | Existing DuplicateComparison, peer staleness and explicit reruns | duplicate candidate/peer/rejected/retained views |
| Invoice/PO/Receipt/Email tabs and actual source selection | G12 | Existing sources/links; type grouping may require presentation work | multiple/missing/unsupported and keyboard source tabs |
| Citation/location/quoted value/original retrieval | G12/G13 | Existing bounded guarded source APIs | exact provenance, correction overlay, denied original |
| Explanation/source controls/technical detail | G13 | Accepted grounded findings; MatchingAssistance remains advisory | pale-blue explanation with source controls and no invented joins |
| Check summary/cards/details/pages/current versus historical | G13 | 076 global priorities/totals; human resolutions distinct | mixed/no-result/stale/human-resolved and paging/error focus |
| Prepare correction/field/line/evidence/rationale/review/save/no-op | G13 | 058/037 owner/version-bound commands | correction dialogs, batch-wide stale, no automatic rerun |
| Relationship discovery/candidate/confirm/reject/remove | G13 | 058 bounded target/citation discovery and explicit commands | all supported relation/actions with real eligibility |
| Explicit rerun/review/uncertain retry | G13 | 058/038 submission keys; worker retries separate | unchanged/changed/lost-response/reload/exact replay |
| Decision scope/eligibility/rationale/authority/review/save | G13 | 058/040 authoritative owner-only eligibility | partial resolution, blocked resolve, local request-more, reject |
| Uncertain save/exact retry/abandon/receipt/current refresh | G13/G14 | Existing immutable receipt and recovery | response loss, failed refresh, explicit retry without rebasing |
| Save & next, exhaustion, paused bounded search, return queue | G13/G14 | Existing server-filtered discovery skipping waiting/current | filtered no-candidate/next/error preserving receipt |
| Activity/corrections/receipts history and paging | G12/G14 | Existing immutable history and separate current applicability | history desktop/390; busy/removed/error focus |
| Revision/run selection and exact fragments | G12/G14 | Existing pinned historical interpretation/findings | old/current currency, long Unicode values, unknown membership |
| Loading/empty/error/denied/version conflict/retry | G14 | Existing scoped lifecycle and added context read | per-section independent failures, no successful empty fallback |
| Foreground recovery, role/org/session change, expiry | G01/G14 | Existing bounded in-memory recovery and fresh authority gating | drafts/scroll/focus/exact retry preserved only under same authority |
| Dialog dismissal/return focus/pending write/long content | G14 | Existing focus/recovery semantics | desktop/390/intermediate keyboard, safe async error focus |

## Prototype boundaries (not silent dispositions)

The maintained security/product scope already excludes sample identity/login bypass,
reset-data/session-expiry shortcuts, UI-concept claims, fictional policy/provider labels,
mock paper/source contents, sending information requests, animation designer controls,
and combined correction/rerun/automatic-clear behavior. Production equivalents retain
real intake/session controls, separately authorized corrections/reruns and recorded
information requests. These boundaries do not remove any in-scope visual/interaction
requirement. Any additional deviation requires explicit approved disposition and owner.

## Baseline limits

The owned baseline uses persisted synthetic 075 fixture cases with legacy price results;
the mock uses its native synthetic sample. Empty compared values/source differences
must be identified separately from layout gaps. These captures are structural baseline
evidence, not complete business-pipeline or final parity acceptance. Acceptance must
add current pipeline scenarios, all states above and independent direct mock comparison.
