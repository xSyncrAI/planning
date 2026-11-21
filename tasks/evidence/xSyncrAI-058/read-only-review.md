# 058 read-only case review — author verification

Base: main `a03e3dd80d8d7819fdcc2c7e84a17cc2e6df1922`, November 20, 2026.
Implementation and tests ran in a separate Linux source snapshot. The snapshot is
partial: its local Git history is not repository history. The PR is constructed on
the complete GitHub base tree with an explicit changed-path list.

## Observed results

| Check | Result |
| --- | --- |
| Exact frontend baseline | Every existing file copied into the selected frontend snapshot matches its main Git blob; historical unused contract releases are not all materialized |
| `npm run check` | Typecheck and lint clean; **216 tests passed**; frontend contract manifest check and **3 Node contract tests passed** |
| Regression accounting | Base 190 tests retained, including two existing Analysis tests adapted to intentionally collapsed technical prose and readable labels; 26 additional tests |
| `npm run build` | Passed; existing nonblocking large-chunk warning remains |
| Package/lock/runtime scope | No dependency, lockfile, HTTP contract, backend, workflow, policy or database change |
| New source reads | Existing guarded GET endpoints only; no correction, decision, rerun or upload |
| Backlog and whitespace | Generated backlog matches JSON; `git diff --check` passes |
| Added local documentation links | 9 added links resolve against the complete main path inventory plus this change; the new backlog anchor is present |
| Strict OpenSpec CLI | **Not established**: automatic approval review rejected the running CLI check for contact with an additional untrusted host and unknown transmitted data/metadata; it was not retried |

The local checks use the repository's existing locked frontend dependency installation
through a workspace symlink; a fresh `npm ci` was not reproduced for this patch.

New tests exercise readable titles, receipt-vs-PO limit labels, exact long decimal
strings, null values, hidden passed/technical content, stable loaded-page ordering,
historical currency handling, duplicate candidate links and shared quantity wording.
They also cover scoped continuations, duplicate source rows, all four context-binding
fields, foreign fragment URLs, before/after quote revision checks, explicit excerpts,
401/403 handling, StrictMode attachment, late unmount responses, plain-text canaries
and clearing accepted checks after a denied technical-fragment read.

The API fixtures represent scoped response shapes and do not establish real database
authority or prove that the retained demo's six cases render this patch correctly.
No provider attempts or real credentials were used by these checks.

## Limitations and required independent verification

Local headless Chromium failed to launch in this executor. No screenshot, 390px,
screen-reader, native Finder, real-service or Docker acceptance result is claimed.
The earlier five-scenario walkthrough ran against **main**, not this patch. The
retained Mac demo has not been rebuilt or modified here.

Before approval, review the exact PR head and run a fresh frontend check/build.
On the Mac, rebuild only the separate walkthrough frontend from that head, preserve
other services/data, and inspect all six existing cases at desktop and 390px:

1. Price mismatch shows Invoice unit price 105, PO unit price 100, Total price
   variance 200; no recomputation or new source relationship is claimed.
2. Receipt shortfall shows confirmed quantity 60, eligible receipts 50 and shortfall
   10. Passing nullable shortfalls never become a claimed zero.
3. Both duplicate cases remain candidates, linked to each other; shared 30-unit
   shortfall is not summed into 60. Verify queue return context from the links.
4. Missing-PO checks stay unable to evaluate; no invented price or clearance.
5. The clean case has collapsed passes with no claim about unvisited check pages.
6. Open current line pages and source citations against actual APIs. Verify exact
   CSV row/column/value, paginated reads, excerpt labels, guarded document access,
   keyboard expansion, narrow table containment and session/foreground rechecks.

Do not use this checklist as evidence that these browser checks already passed.
Full 058 mutation/history features, 053 Overview and 069 acceptance remain separate.

## Review revision after 8f5391a

Integrated main: **6b2d0a0ec1d8ffe10bf6fc9b3994d8177adb6e77**. The original
reviewed PR head is preserved as a parent; the other parent is current main. The
complete remote main tree is used for publication, with an explicit changed-path
list, rather than the partial executor history. Main's Overview, matching-assistance
panel, intake creation intent and release 13.0.0 stay intact. No production changes
outside the case-review frontend are added by this slice.

### Independent review received

The reviewer reproduced the original 216 tests, a fresh npm install, build, contracts
and strict change validation on the Mac. They inspected six real cases at desktop
and 390px and found seven introduced presentation/test issues. Their strict validation
used the installed CLI with both opt-outs inside a sandbox denying network traffic;
aggregate validation had a workspace-navigation failure also present on base. These
are attributed reviewer observations about **8f5391a**, not author reproduction or
evidence that this revision already passes real-service review.

### Author corrections

| Review concern | Revision and verification |
| --- | --- |
| Aggregate 60 confused with invoice 30 | `scope=po_line` labels explicitly say across this PO line; the own invoice table stays 30. Quantities do not get USD. |
| Missing PO identifiers hidden | Visible PO number / PO line number validation titles and summaries use the closed canonical input-validation subject. Known Findings codes have readable labels; full prose stays under Technical details. |
| Source ambiguity and volume | Guarded batch filenames plus document IDs, document/location grouping with every original reference retained, document/field filters, ten groups per local page, previous/next controls, and at most five 100-reference pages per explicit server block. Derived lineage is an explicit separate toggle with its calculation field. |
| PO excess called shortfall | PO ceiling label is Quantity above the PO order limit. Receipt shortfall remains separate. |
| Nested headings and large summaries | Summary children are spans; one outer heading remains. Attention/pass labels have explicit 18/16px styles. |
| Broken line headers / redundant paging | No-wrap headers inside a locally scrollable table; no navigation for a single line page. |
| Test weaknesses | Full App case-route accepted-ID/revision/batch wiring; duplicate queue state; non-text quote rejection; no currency on quantities; replacement late-scope test checks request abort and new-case content after releasing old data. |
| Check-page navigation | Previous checks and a later-page warning preserve awareness of earlier exceptions. |

The review suggested joining `/checks` reason codes by explanation ID. Source inspection
shows these identifiers are not interchangeable: `/checks` returns `app.check_results.id`,
while the explanation returns `canonical_check_id`; app_0018 derives the former from
the request and canonical ID. This revision therefore does **not** guess that join.
It reads only the field token and known Findings codes in the same accepted
`check-sentences-v1` grammar; it never derives a business outcome or source/line join
from prose. Unknown grammar retains a generic title and the original technical text.

### Verification on the combined tree

| Check | Author result |
| --- | --- |
| Exact current-main frontend baseline | 237 tests passed; all inventoried frontend blobs matched main before running; required historical contract fixtures also copied |
| Final frontend check | Typecheck/lint clean; **278 tests passed**; release 13.0.0 manifest and **3 Node contract tests passed** |
| Test accounting | Main's 237 tests, including the two earlier intentional Analysis assertion adaptations, plus 41 tests. One vacuous late-unmount test removed and replaced by the new scope-switch test. |
| Production build | Passed; existing large-chunk warning remains |
| Targeted mutations | All **15** failed a targeted assertion: shared quantity label, missing-field title, document grouping, duplicate state, quote encoding, quantity currency, accepted-result binding, old-scope abort, nested heading, table header wrap, PO ceiling excess source back navigation and three late-401 callback fences. Every source file restored byte-for-byte afterwards. |
| Backlog/docs/whitespace | Generated Markdown matches JSON; main statuses preserved except authorized 058 In Progress/owner; 124 relative documentation paths resolve against the full main path inventory plus this patch; source diff has no whitespace errors |

The first wrong-ID mutation reached the test timeout rather than a query assertion.
The test's query timeout was made shorter and the mutation rerun: it now fails on the
missing bound invoice line. The header-wrap mutation fails its computed-style assertion.
No syntax-breaking mutant is counted. Late 401 responses are fenced immediately
after fetch in the source, analysis and technical-fragment readers so an ended
request scope cannot end the replacement session; three additional mutants cover
these callbacks. Dependencies were reused from the locked
workspace installation; a fresh install was not repeated in this executor.

### Remaining gates and limitations

Keep PR #14 **draft**. This revision still needs exact-head independent closure and
actual-service six-case desktop/390px review. No new Mac/browser, native Finder,
screen-reader, historical-data, role-matrix, real expiry, PostgreSQL or Docker result
is claimed here. The retained walkthrough remains on the previously reviewed build;
this executor did not rebuild it or change its data. No provider was called.

The inherited foreground session recheck still unmounts private content, resets
opened citations/details and returns scroll to the top. It is explicitly deferred;
this revision does not weaken privacy gating or retain private results across checks.
Check pagination reset is likewise expected after such a remount.

Strict OpenSpec validation of the **revised** spec was not run here: automatic approval
review previously rejected the network-contacting CLI for an additional untrusted
host and unknown transmitted metadata. That command was not retried. The reviewer's
network-isolated validation of the original head does not establish the revised head.
No merge into main, archive, provider request, correction or business review decision
is performed as part of this revision.

## Follow-up after review of 4fbffbb

Parent: **4fbffbb1d9d9ed4e8885ed9da7c06b4fbf114dcf**. Main remains
6b2d0a0. The reviewer's live observations and fresh-install results apply to that
parent, not automatically to this follow-up. They closed original findings 1, 2, 5
and 6; source usability, PO wording and test strength needed the refinements below.
Their correction about storage versus canonical check IDs is preserved.

### Reproduction and changes

The new tests were first run with the reviewed production source unchanged: **8
failed and 23 passed** in the focused file. Eight of the 16 additions exposed the
search-prefix, optional-name failure, busy-control or PO-copy issue; the remaining
eight are valid-path/access/pagination/empty-value controls.

- **A — Field search:** compare actual column/header names, or the terminal field
  token when no column/header is supplied. Normalize whitespace, case and underscores.
  Never search the enclosing check name. Invoice/PO selection remains a separate
  document filter. One existing source-filter test was adapted to that deliberate
  behavior change; its document-label queries also distinguish cards from the select.
- **B — Optional names:** filename lookup 503, transport failure or malformed metadata
  yields a notice and document-ID fallback. Authorized source cards, exact quotes and
  invoice lines remain. A 401/403/409 from that lookup remains a hard failure. Citation
  context drift also clears the view even when the parallel filename lookup fails.
- **C — Keyboard:** asynchronous read buttons remain focusable with aria-disabled
  while busy. Event handling plus the existing read lock block repeat dispatch.
  Finishing a read does not steal focus if the reader already tabbed elsewhere.
- **Original 4/5/7 refinements:** PO order-limit cards no longer use receipt-shortfall
  copy in the shared note; technical headings are h5 beneath h4 card titles. Tests
  explicitly cover two forward/two backward steps for checks and grouped sources,
  and the literal Empty source value label.

### Author verification

| Check | Result |
| --- | --- |
| Full frontend check | **294 tests passed**, clean typecheck/lint; release 13.0.0 manifest and **3 Node contract tests passed** |
| Production build | Passed; existing chunk warning remains |
| New coverage | 16 additions; existing 278 tests retained, with the intentional source-filter test adaptation above |
| Targeted mutation check | **9 caught**: check-prefix search, soft-name failure becoming fatal, access failure downgraded to optional names, native busy disable, incorrect shared PO shortfall copy, technical h3 regression, empty-value label removal, and two multi-step back-stack regressions; production files restored byte-for-byte |
| Backlog and whitespace | Generated backlog still matches JSON; source diff has no whitespace errors |

Keyboard assertions use the DOM test environment, including a held request, repeat
activation, quote completion and deliberate Tab movement. They do not establish a
native-browser/screen-reader result. Optional-name tests use 503, thrown transport
failure and malformed metadata, with separate 401/403/409 and revision-drift controls.
Dependencies were reused; a fresh locked install was not repeated by the author here.

### Remaining gates

Keep the PR draft for exact-head independent review and actual-service keyboard and
field-search/filename-failure checks. The reviewer reports strict OpenSpec passing
for **4fbffbb**, using their network-blocked method. Proposal/spec requirements are
unchanged in this follow-up; local strict validation is not claimed, and the earlier
network-contacting CLI was not retried.

The reviewer updated only the walkthrough frontend to 4fbffbb; its backend remains
a03e3dd. This author follow-up did not rebuild the demo or touch any Mac service,
volume, data, or frozen worktree. It does not establish live v2 matching rendering,
a failing PO-ceiling case, historical/changed-revision data, >500 real citations,
other roles, real session expiry, native Finder, Safari or a real device. The inherited
window-focus session reset remains deferred and open. No provider, business mutation,
merge into main or archive.

## Pagination focus follow-up after review of cabd065

Parent: **cabd065f10301a6141a40a31e11f160ef2d93175**. The reviewer reports all
prior findings closed, 294 passing tests/fresh install, strict change validation and
real six-case desktop/390px checks. They identified one remaining low-severity
pagination-edge focus issue; the foreground session reset remains deferred. These
independent observations apply to the parent, not this follow-up.

The follow-up adds a shared, disposable pagination-focus hook. After an explicit
successful page change, it focuses the newly committed section heading. It handles
native source-page controls becoming disabled, block controls disappearing, checks
reloading and line-page controls disappearing. If the reader focuses another control
while waiting, restoration is canceled. Initial loads and non-pagination source/quote
reads do not trigger it. Failures cancel pending restoration and unmount removes the
listener/reference. Existing authority, context checks and session gating are unchanged.

### Author checks

- With the reviewed production files unchanged, the focused reproduction had **4
  failing pagination-focus tests** and **2 passing movement controls**. The Tab-away
  test was then simplified to use bounded keyboard traversal rather than assuming
  a fixed number of tabs; its DOM reference uses globalThis.document to avoid the
  existing document-fixture helper name.
- Final `npm run check`: **300 tests passed** (294 retained + 6 additions), clean
  typecheck/lint, contract 13.0.0 manifest and **3 Node contract tests passed**.
- Production build passed with the existing chunk warning. Backlog rendering matches
  JSON and source diff has no whitespace errors.
- Replacing the destination focus action with blur makes all **four** pagination
  scenario tests fail. The hook was restored byte-for-byte afterwards.
- New scenarios cover both source-page edges, two forward/back server-block steps,
  check reloads in both directions and mocked line paging. Held check/source requests
  verify that deliberate keyboard focus movement survives completion.

These are DOM/mock response tests; native keyboard behavior and actual-service review
of this head remain pending. Dependencies were reused, not freshly installed here.
No new screenshot, native/browser, accessibility-device, real database, provider or
retained-demo result is claimed. The reviewer's last demo is frontend cabd065 with
backend/workflow/workers at a03e3dd; the author did not update it. No Mac services,
data, volumes or frozen worktrees were touched. Proposal/spec requirements are
unchanged; the reviewer validated cabd065 strictly, and local strict validation of
this follow-up is not claimed. Keep the PR draft; no merge into main or archive.

## Independent closure record — exact code head 8965193

Reviewed code commit: **89651931a81c4f9d4ad1d0ef6c020cd5013f226c**. Recorded from
the independent report supplied by Hao; the author did not rerun or claim ownership
of these observations. Production code is frozen. The records-only follow-up preserves
the complete frontend tree and all other code trees byte-for-byte.

| Independent check | Reported result |
| --- | --- |
| Fresh install and checks | 300/300 tests, typecheck/lint, 3 contract tests and build pass |
| Strict change validation | Passed with the network blocked |
| Source pages | 1→5→1, including disabled first/last controls, focuses Cited source values; heading visible with a focus ring |
| Reference blocks | Four real blocks via browser-only 20-reference paging; forward/back including disappearing controls focuses the source heading |
| Check pages | Four real pages at five checks per page; forward/back by keyboard and mouse focuses Reconciliation checks |
| Focus intent | Tab away during pending check/block loads survives completion; initial loads and ordinary reads do not take section focus |
| Regression | Six cases at 1440px/390px retain correct layout, labels, reasons and hierarchy |
| Targeted mutants | 8/12 caught; two Tab guards are redundant alone, while removing both is caught; error-path cancellation lacks test coverage |

The report location supplied by the reviewer is
`~/xsyncrai-walkthrough-report-2026-11-20/pr14-8965193/REVIEW.md`.
It was not directly read or copied by this executor. Screenshots were reported to
contain no credentials. A test Enter activated Sign out; the reviewer signed back
in and reports that no demo data changed.

### Method limits and retained issues

Chrome 157 was controlled over the debugging protocol: headless at both widths and
a visible 1440px window. All runs used browser focus emulation; the visible window
had no macOS focus. Tab/Shift+Tab were simulated. No Safari, device, screen-reader
or real invoice-line paging result is established (each demo case has one line).
The earlier limits for live v2 matching, historical/revised inputs and other roles
remain; this report does not imply those were exercised.

Two **Low, nonblocking** issues remain open: (1) focus moved into content that will
be replaced can be lost when replacement removes that element; (2) pagination errors
show a warning but leave focus on the body. These are retained in story 058 for a
future scoped focus/error-handling change. They are not blockers for the reviewed
read-only slice and are not claimed fixed. The separate foreground-session reset
remains deferred/open.

The reviewer rebuilt only the walkthrough frontend to **8965193**, retaining rollback
tags; backend/workflow/workers remain **a03e3dd**. Other services/data, xsyncrai-demo
and the 046/048 worktrees are reported unchanged. The author did not update the demo.
No new test run is necessary for this records-only follow-up; remote tree comparison
must establish that only these review records/checklists changed. No merge, archive,
provider call or business mutation is authorized by recording readiness.
