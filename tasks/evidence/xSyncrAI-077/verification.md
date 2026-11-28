# 077 implementation and author verification

Change: [align-review-workspace-with-mock](../../../openspec/changes/archive/2026-11-27-align-review-workspace-with-mock/proposal.md).
This is author verification, not independent visual acceptance. No gap is silently waived.

## Implemented behavior

The queue uses compact icon summaries, combined supplier/invoice identity, authoritative
bounded result categories, secondary identifier/state disclosures, a scoped suggestion
and whole-batch strip. The strip uses the user-approved suggested review's batch on
organization-wide queues and the selected batch on batch-filtered queues. No actionable
suggestion means no arbitrary latest batch. Missing results/counts remain unavailable.

Case metadata/comparisons precede source/history and explanation/check/decision columns.
Check comparisons/provenance and raw recorded explanations remain in disclosures;
friendly primary copy uses the existing deterministic check presentation. Source types
come from stored record kinds, not filenames or guessed issue types. Original retrieval
stays guarded. Existing correction/link/rerun/decision/history/recovery components own
all commands, keys, eligibility, receipts and authority.

Contract CURRENT is synchronized at 22.0.1. The comparator requires a major for expanded
response schemas; [migration](../../../backend/contracts/migration-plans/22.0.0.md)
describes backend-first rollout, frontend-first rollback and no business-data rewrite.
22.0.0 is retained immutable; 22.0.1 adds checked projection wire examples.

## Executed checks

- [Backend suite](checks/backend-tests.log): 757 passed, 10 skipped. Five local socket
  tests were sandbox-blocked in the first attempt; the unrestricted local-socket rerun
  passed. No production scanner bypass was introduced.
- [Frontend suite](checks/frontend-tests.log): 616 tests passed with two workers.
  [Final comparison/context tests](checks/comparison-tests.log) additionally cover exact
  long decimals, wrong-revision rejection, batch binding and keyboard-scrollable region.
  The two comparison tests were added after the full suite enumerated its files.
- [Database projections and actual workflows](checks/database-projections.log): mixed
  and shared cohort parity, human-resolution applicability without extra passes,
  authorization/filter/empty/stale cases, read-only fingerprints, explicit rerun and
  scoped decision flows. A 100-row page from 1,002 cases uses one result aggregate;
  the final analyzed plan measured about 5.6 ms for that aggregate in this local run.
- [Aggregate contracts](checks/contracts.log), frontend independent contract checker,
  typecheck, build, focused Ruff checks/format, strict OpenSpec, backlog consistency and
  whitespace checks pass. Build retains the existing large-bundle advisory.

Bulk-fixture tests now explicitly ANALYZE after insertion. Earlier un-analyzed runs
hit the existing statement timeout during collection count before result enrichment.
This measurement is not an SLA or proof of arbitrary production scale.

## Browser evidence and source identity

[Baseline comparison](baseline-review.md), [expanded interaction inventory](interaction-matrix.md)
and [side-by-side review aid](visual-review.html) retain the pinned final mock reference.
Final delivery captures/manifest are under [delivery](delivery/).

The final [delivery browser run](checks/delivery-browser.log) exited zero. It checked
suggested-review batch identity against the actual context response, selected-batch empty
results, context outage with a usable grid, shared pages/menu, source selection, 42-case
summary/filter/paging parity, keyboard cards, supplier return focus, text selection,
row opening, reduced motion, waiting-state styling, filter reset and summary recovery.
Matched mock/app queue and case captures cover 1440, 1000 and 390px with no page overflow.
Sampled text/badge contrast passes the harness thresholds. Business fingerprints stayed
unchanged and all owned services were removed. Docker initially exhausted storage after
successful compilation; removing unused build cache older than 24 hours freed 7.3 GB.
The subsequent final run is the owning delivery result.

Author inspection of the initial 1000px capture found a G03 readability issue: the
four-card row split a long amount within its decimal digits. The summary now uses
two columns at intermediate widths. The refreshed 1000px capture shows intact
`4200.01 EUR` and `134400.32 USD` values; no numeric formatting/coercion changed.
Full visual acceptance remains open; an overflow assertion alone cannot establish it.

Real pipeline correction/relationship/rerun/decision/history/authority evidence is
retained separately under [077 functional captures](../xSyncrAI-058/functionality/review-parity-077-final-source/).
The historical 058 evidence and story acceptance are preserved. The functional runner
records its frontend source hash. A keyboard-scrollable comparison region, readable
decision scope labels with exact identifiers retained in disclosures, and the intermediate
summary-card breakpoint were added afterward.
[Focused presentation tests](checks/scope-presentation-tests.log) passed (22 tests), as
did typecheck and the production build. Delivery manifests record their own exact
frontend/backend source identities; these must not be substituted for the earlier
full functional run's identity. Final delivery verification is recorded separately.

Earlier browser runs exposed an accidental extra response argument in the PDF route.
It is fixed and covered by `test_pdf_route_passes_one_model_and_one_value`. A successful
historical-PDF assertion was not treated as proof that the extraction endpoint worked.
The subsequent corrected real-service run is the owning functional result. An earlier
expanded capture attempt assumed a correction dialog; its failure was in the capture
helper. The real correction review is inline and is captured as such, preserving the
existing explicit command workflow rather than inventing a dialog or combined rerun.

## G01–G14 evidence map

Every row is implemented for author review; final independent visual disposition is pending.

| Gap | Implementation / evidence |
| --- | --- |
| G01 | Shared shell geometry/context/type; delivery shared Overview/Batches/Evidence/login and mobile menu captures; existing authority/nav tests |
| G02 | Exception h1/eyebrow/copy/action; delivery mock/app queue desktop/390 |
| G03 | Icon summary cards, exact multi-currency values, paired selection and coverage disclosure; queue regression and component checks |
| G04 | Compact single search/type row; identifier inputs removed by explicit user direction, deep links retained; real query/count/page/debounce/reset checks |
| G05 | Initials, supplier/invoice grouping with PO context; real row/supplier keyboard/selection/return checks |
| G06 | Bounded persisted result projection; database mixed/shared/resolved/unknown/stale tests; real normal case issue categories |
| G07 | Compact auto-measured rows, secondary state, semantic static waiting/review pulse and reduced motion; queue regression/contrast |
| G08 | Authorized first-actionable suggestion, typed real sources, truthful absence/errors and processing context; delivery context-error/filter states |
| G09 | Approved suggested/selected batch strip and whole-batch counts; actual-service projection and browser tests |
| G10 | Invoice/supplier heading, current issue/date/revision/accepted-run metadata; normal/stale/missing/waiting/rejected captures |
| G11 | Exact accepted Invoice/PO/Receipt/Difference and duplicate inspection; real normal/shared/duplicate captures, exact-value component tests |
| G12 | Source/history column, typed tabs, guarded source values/original links, unsupported/missing states; source capture plus functional source/revision history tests |
| G13 | Grouped explanation/check/command column, compact disclosures, original text/provenance and reused command owners; real correction/decision/receipt/rerun flows |
| G14 | Full interaction inventory, desktop/390 state captures, narrow keyboard/focus and foreground recovery; independent visual review still required |

## Remaining acceptance limits

Independent direct comparison with the pinned mock has not occurred. No approved visual
exception or transfer of scope is recorded. Native OS focus, screen readers, Safari/real
devices and paid providers are not claimed from headless Chromium or offline SDK fixtures.
The retained demo at port 5183 was subsequently identified and updated in the follow-up
below. Independent review and the complete visual state/dialog audit still prevent a Done claim.

## Retained-demo follow-up — November 27, 2026

The user requested removal of the extra supplier/batch identifier fields, more compact
cards and mock-like column proportions. Those inputs are removed, while the reference's
single search and exception selector remain. Existing URL filtering stays supported.
The five columns now grow in 25/21/16/22/16 proportions with bounded minimum widths.
Cards have compact padding; measured desktop height is about 128px.

Rebuilt frontend and API using the retained live-demo's existing configuration, then
recreated only those services with `--no-deps`. API was already current; frontend image
changed. No reset, budget renewal, worker restart or analysis submission occurred.
[Retained captures](retained-demo/), [measurements](retained-demo/observations.json) and
[source/image identities](retained-demo/manifest.json) cover the actual port 5183 app.
Read-only owner browser checks pass at 1440/1000/390px: no identifier inputs, exactly one
search field, five reference columns, suggestion loaded and no page overflow. Queue
tests pass (20), production build and strict OpenSpec validation pass. Workflow/worker
images were not recreated; queue verification does not assert their source parity.

### Comparison table styling follow-up

The user's next comparison targets the case table. Fixed reference column proportions
(12/22/19/22/25), uppercase muted headers, shaded measure cells, readable measure labels,
consistent row padding/separators and rounded frame are now served by the retained demo.
Two comparison tests and production build pass. Read-only browser checks and
`retained-demo/comparison-{1440,1000,390}.png` captures pass with no page overflow;
measurements and the distinct source/image identity are in `comparison-observations.json`
and `comparison-manifest.json`. Row count and values follow the actual accepted checks,
so the app does not fabricate the mock's three-row sample. Other case-view layout gaps
and independent acceptance remain open.

### Visible reviewer actions follow-up

Added owner-only Resolve exception / Request information / Reject / Save & next entry
buttons using the existing fresh-context preparation flow. Requested kinds are selected
explicitly; rationale, authority basis, scope, eligibility and confirmation remain required.
Initial Save & next is preparation, not a write. The generic entry and receipt inspection
remain available. Existing uncertain recovery does not offer new-command shortcuts.
All 24 decision tests pass, including requested-kind selection and no-write checks;
production build passes. A test-only unsupported matcher option initially blocked Docker
compilation and was fixed. The retained frontend was rebuilt and became healthy, but only
that container was running at browser verification; the demo API/database/workers were
absent. No signed-in visual pass or new button captures are claimed for this update.
`retained-demo/reviewer-actions-manifest.json` records the image and this limitation.

### User manual acceptance

After testing the updated running app, the user confirmed: “everything that I could
check manually looks to be working.” Record this as passing independent user review
of the exercised queue/case experience. No further visual or functional discrepancy
was reported. The exact unexercised state matrix is not inferred from that confirmation;
final evidence coverage and retained-build identity reconciliation remain open.
