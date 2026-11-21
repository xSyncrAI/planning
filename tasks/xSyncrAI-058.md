# xSyncrAI-058 — Build the case review workspace

| Field | Value |
| --- | --- |
| Status | In Progress |
| Owner | Hao Huynh |
| Scope delivered for review | Read-only presentation, current invoice lines and case-level citations |
| Full-story dependencies | 025, 037, 040, 041, 049, 057; existing statuses are unchanged |
| OpenSpec change | [improve-read-only-case-review](../openspec/changes/improve-read-only-case-review/proposal.md) |

## Authorized preparatory slice

Full acceptance: [058 backlog](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-058--build-the-case-review-workspace).

On November 20, 2026 Hao requested clearer case inspection after walking through
the five-scenario synthetic owner demo: readable and capitalized English labels,
attention checks before collapsed passes, human-readable comparisons, invoice lines
and source references. This slice follows the [case workspace mock](../mocks/index.html)
and its [walkthrough](../mocks/README.md), with the data limitations recorded in the
[design](../openspec/changes/improve-read-only-case-review/design.md).

Known technical check/comparison codes have business labels. Original sentences stay
under Technical details. Exact decimal strings, missing values, accepted-result status,
shared findings and candidate-only duplicate semantics are preserved. Existing GETs
provide bounded current lines and case-level source row/column/value inspection.
No calculation, policy, contract, backend, dependency, provider or business mutation
is changed. Mike's Overview 053 is separate. No retained Mac demo was rebuilt here.

## Verification and remaining work

Final verification is recorded in the [evidence note](evidence/xSyncrAI-058/read-only-review.md).
Independent review and real browser verification are still pending. Frontend mocks
do not establish actual database authority, scanner operation or native browser UX.

The entire story remains **In Progress**. Corrections, scoped resolve/reject/request-
more decisions, reruns and full audit/history interaction still require the remaining
040/041 APIs and later 058 implementation. This slice neither completes 069 nor
authorizes payment. Nothing is merged or archived by creating this draft.
