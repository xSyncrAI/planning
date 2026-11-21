# xSyncrAI-058 — Build the case review workspace

| Field | Value |
| --- | --- |
| Status | In Progress |
| Owner | Hao Huynh |
| Scope delivered for review | Checks, sources, history, and field corrections merged; owner case rerun in review |
| Full-story dependencies | 025, 037, 040, 041, 049, 057; existing statuses are unchanged |
| OpenSpec change | [improve-read-only-case-review](../openspec/changes/improve-read-only-case-review/proposal.md) |

## Previous read-only slice — merged in PR #14

Independent review of `89651931a81c4f9d4ad1d0ef6c020cd5013f226c` closes the
pagination fix with no regression or blocking defect. The read-only slice is ready
for maintainer review. The two Low focus gaps below are recorded as nonblocking
follow-ups; full story 058 remains In Progress. Production code is frozen at that
reviewed commit. Subsequent records-only changes do not constitute another code fix.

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
is changed. Mike's completed Overview 053 and new matching-assistance panel are preserved from main. No retained Mac demo was rebuilt here.

## Verification and remaining work

Final verification is recorded in the [evidence note](evidence/xSyncrAI-058/read-only-review.md).
Independent review and real browser verification of the original `8f5391a` found
the seven findings recorded below. Focused re-review of this revised head is pending. Frontend mocks
do not establish actual database authority, scanner operation or native browser UX.

The entire story remains **In Progress**. Corrections, scoped resolve/reject/request-
more decisions, reruns and full audit/history interaction still require the remaining
040/041 APIs and later 058 implementation. This slice neither completes 069 nor
authorizes payment. Nothing is merged or archived by creating this draft.

## PR #14 review revision

The independent reviewer requested keeping `8f5391a` draft: read-only/access behavior
was sound, but aggregate labels, missing-PO summaries, sources, headings, narrow line
headers and several test gaps needed correction. The author revised those seven
areas and added check-page back navigation. This is an author fix claim, not an
independent closure decision. See the [revision evidence](evidence/xSyncrAI-058/read-only-review.md#review-revision-after-8f5391a).

Main `6b2d0a0` is integrated with both histories preserved. Main's Overview and
MatchingAssistance code, intake creation intent, dependencies and contract 13.0.0
remain intact. Only 058's backlog status/owner change is carried forward.

The existing focus-triggered session check still resets private-page UI state and
scroll; it is not fixed by this revision. Keep the PR draft for the actual-service
six-case, desktop/390px re-review. No provider, demo service, database, policy,
correction or review decision was exercised here; no merge into main or archive.

## Follow-up after independent review of 4fbffbb

The reviewer independently closed findings 1, 2, 5 and 6, partially closed source
usability and PO wording, and mostly closed test strength. They corrected their
earlier same-ID suggestion for `/checks`, and validated strict OpenSpec plus fresh
frontend checks on 4fbffbb. They found field search matching check-name prefixes,
filename lookup failures clearing the entire source view, and busy read buttons
losing keyboard focus.

The follow-up narrows field search to actual fields, makes filename-only service
failures nonblocking with document-ID fallback, preserves hard access/revision
failures, and keeps busy read controls focusable without duplicate dispatch. It also
corrects the shared PO note and technical heading hierarchy, with regression tests
for multi-step back navigation and empty source values. These remain author fix
claims pending exact-head independent verification.

The reviewer rebuilt only the walkthrough frontend to 4fbffbb. Their demo is mixed
version (frontend includes main 6b2d0a0; backend remains a03e3dd). This follow-up does
not update that demo or establish live v2 matching-panel or failing PO-ceiling coverage.
The inherited session-reset issue remains open. PR #14 stays draft; no merge/archive.

## Pagination focus follow-up after review of cabd065

The independent reviewer reported no blocking defects at cabd065 and closed all
remaining presentation/source findings. They found one low-severity pagination focus
issue: edge controls disable/disappear and check reloads leave focus on the body.
This follow-up addresses that issue rather than treating it as accepted. Successful
page changes focus their section heading, unless the reader has already moved focus.
The same behavior is covered for mocked invoice-line pages, which the real demo
could not exercise because every case has a single line.

The reviewer independently reproduced 294 tests, strict change validation, all six
real cases at desktop/390px, and the earlier source/access fixes. Those observations
apply to cabd065. Author checks and the remaining exact-head/native verification gate
are in the [evidence note](evidence/xSyncrAI-058/read-only-review.md). PR stays draft.
No merge, archive, provider request or retained-demo update is performed here.

## Independent closure of 8965193

The reviewer reports fresh locked installation, **300 tests**, typecheck/lint, three
contract tests, build and network-isolated strict change validation all passing.
Installed Chrome 157 was driven over CDP in headless 1440px/390px and a visible
1440px window. Successful source-page/block and check pagination now focuses the
on-screen section heading with a visible ring; ordinary reads do not move focus,
and Tab movement during pending loads is preserved. Six cases showed no regression.

This is Chrome/CDP evidence with browser focus emulation and simulated keys; the
visible window did not have macOS focus. It is not native OS-focus or screen-reader
verification. The walkthrough frontend is now 8965193; backend/workflow/workers remain
a03e3dd. The reviewer reports other services/data and frozen worktrees unchanged.

### Nonblocking follow-ups retained in 058

1. **Low — replacement of the newly focused content:** Shift+Tab into a Reference
   details control while a previous block is loading; the replacement removes it and
   focus falls to the body. Future handling should preserve the user's reading intent
   without unconditionally stealing focus from surviving controls.
2. **Low — failed pagination:** source/check pagination errors show the safe warning
   but remove the focused control without focusing that warning. Future handling
   should provide a safe error destination and test error-path focus cancellation.

These two narrow UX gaps are accepted as follow-ups for this read-only PR, not marked
fixed. The inherited foreground session reset remains separately deferred and open.
No business decisions, provider calls, demo changes, merge or archive are performed by
this documentation update. The author recommendation is to stop iterative code changes
and hand the reviewed slice to the maintainer; marking ready is not merging.

## Current follow-up — activity and recorded corrections

Main `10da8b5` includes merged PR #14. Hao's instruction to keep working continues
058 with the existing read-only activity and correction-history APIs. 040/041 remain
To Do; no decision, rerun or correction-submission controls are added. Status stays
**In Progress**, owner Hao.

Current change: [inspect-case-activity-and-corrections](../openspec/changes/inspect-case-activity-and-corrections/proposal.md).
The [design](../openspec/changes/inspect-case-activity-and-corrections/design.md) records
the mock's Case history/Harbor Packaging references, current API shapes and scope.
Readers explicitly inspect activity, correction/no-op receipts, historical before/after
values, actor identifiers and rationale, with bounded pages and retained lineage IDs.
Names, current currency, sources, business outcomes and automatic reruns are not inferred.

Author checks and limitations: [history evidence](evidence/xSyncrAI-058/case-history-review.md).
Independent code, actual-service historical data and desktop/390px review remain
pending; the follow-up PR stays draft. Existing foreground-session reset and both
nonblocking focus follow-ups remain open. No provider call, business mutation,
retained-demo update, merge or archive is performed for this follow-up.

## PR #15 review follow-up — recorded missing values

The independent reviewer reproduced 339 tests, fresh install, build/contracts and
strict change validation, plus the real owner pipeline and synthetic corrections in
a disposable stack. Context/access/revision fences, actors, paging and keyboard use
worked. They found one Medium wording issue: a null value said Not recorded even when
a correction had explicitly cleared the PO.

The author changes that label to **No value (missing)**, preserving Actor not recorded
for unknown actor identity. Additional tests cover both PO directions and the three
Low test gaps: non-invented actor names, revision-only resets and multi-step change-page
back navigation. The shared Low replacement-focus gap remains open. See the
[history evidence](evidence/xSyncrAI-058/case-history-review.md) for results and limits.

The PR stays draft for focused re-review of this delta; no provider, demo or disposable
stack was started/changed by the author, and no merge or archive occurred.

## PR #15 focused independent closure

The independent re-review of **a0e29fce19beed221677ec93f5404a8270600a52**
closes the Medium missing-value label defect with no regressions or blocking findings.
Fresh install, **345 tests**, typecheck, contract checks, build and network-blocked
strict change validation passed. Lint passed with no errors and **7 existing
react(refs) warnings**; earlier references to clean lint meant no errors.

The reviewer caught 13/15 targeted mutants. Remaining nits concern independent
context-field reset coverage and null wording for relationship history. The Low
replacement-focus gap and foreground-session reset remain open; real link history
and native accessibility/browser checks remain unverified. See the
[closure evidence](evidence/xSyncrAI-058/case-history-review.md#independent-closure-at-a0e29fc).

The read-only slice is ready for maintainer review/merge consideration; this supersedes
the focused re-review gate above. Production/tests are unchanged from the reviewed
head. Full 058 remains In Progress, and no merge or archive is performed here.

## PR #15 merged; current field-correction follow-up

After Hao requested continuation, PR #15 was marked ready and merged as
**358f9d5636d2ba234603b9c7b701c3a9c964e0d1**. Its merged tree equals the reviewed
branch plus its two records-only files. No archive or full-story completion occurred.

The next bounded 058 slice connects existing owner-only 037 field corrections to the
case UI: PO number/invoice total and line PO number/quantity/unit price/line amount,
one operation with a selected direct citation and rationale, review then explicit
save, unchanged-body idempotent retry after an uncertain outcome, and fresh case
inspection after a receipt. No automatic recalculation, rerun, link confirmation or
review decision. Main's Overview/matching work is preserved.

Plan: [correct-case-fields-in-workspace](../openspec/changes/correct-case-fields-in-workspace/proposal.md).
Author checks and limitations: [field-correction evidence](evidence/xSyncrAI-058/field-correction-review.md).
The follow-up stays draft for independent actual-service/browser review. Full 058
remains In Progress; backlog scope/ownership/dependencies are unchanged. No providers
or retained demos/data/frozen worktrees were used, and this candidate is not merged.

### PR #16 citation review follow-up

Independent review at d6f01e2 found a Medium citation relevance defect. The
picker now loads original source cells for the selected invoice field and line,
and the backend enforces that scope before accepting a fresh correction. The
[follow-up evidence](evidence/xSyncrAI-058/field-correction-review.md#follow-up-after-independent-review-at-d6f01e2)
records the regression tests, source lookup and contract candidate 14.0.0 rollout.
Keep the PR draft pending re-review of the backend/frontend combination.

### Owner case rerun follow-up

PR #16 merged as [b0db730](https://github.com/xSyncrAI/planning/commit/b0db730eb2204fe78213a6396816d219c1aca022)
following exact-head independent Chrome and API review. The
[rerun change](../openspec/changes/rerun-case-in-workspace/proposal.md) exposes
explicit single-case reruns over the existing owner analysis API. A fresh case
read and readiness check precede confirmation. A matching receipt indicates
queueing, and current outcomes come from the case API. Retry preserves the
original version-bound command and idempotency key.

The author ran 421 frontend tests, typecheck, lint, build, and frontend contract
checks. The existing 038 runtime harness passed against disposable PostgreSQL
18.6. A supplemental synthetic two-invoice run exercised correction, refusal
of the old command, fresh readiness, one-case enqueue, and exact retry. The
new request pinned the corrected PO and input revision, and the peer case
remained stale with the same detail. Browser acceptance of the rerun UI and
worker execution of that queued case remain for independent review. Full 058
remains In Progress.

### Analysis retry after reload

A same-tab reload discarded the saved Start analysis or Rerun checks retry: the runtime's
`pagehide` reset triggered the recovery cleanup meant for sign-out and organization changes.
The [fix](../openspec/changes/preserve-analysis-retry-on-reload/proposal.md) keeps scoped
commands through a page teardown and prunes them to the verified owner scope after the next
session check. Reload never submits; a retry still needs an explicit click and fresh CSRF proof.
