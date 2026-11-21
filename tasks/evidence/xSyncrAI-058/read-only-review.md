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
