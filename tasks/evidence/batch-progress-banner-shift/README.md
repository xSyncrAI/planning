# Batch-detail progress banner shift: headed Chrome evidence

Captured on 2026-11-29 with installed Google Chrome (headed) against the local demo stack:
synthetic owner `owner@alder-demo.test`, org Alder Demo Supply. Non-GET API requests were blocked.
The demo backend predates 745afcc, so the AI usage panel shows "unavailable"; that is the same
in every run.

Two batches were checked:

- **Finished:** "Jasper Knoll synthetic invoices" (`25556976…`), with an accepted analysis (2 cases).
- **Empty:** "Layout check - empty synthetic batch" (`bcc0371b…`), with no files and no analysis.

Each run opens Batches, clicks the batch's View files link, and samples the page heading, the
progress banner and Chrome `layout-shift` entries on every frame for 4 s. Each run starts with no
banner selected.

## Opening a batch from Batches

Builds:
- **main:** 745afcc.
- **fix:** this branch.
- **fix + #22:** this branch combined with the shell stability PR.

| Viewport | Batch | Heading y on main | Heading y with fix | Banner inserted on main | Banner inserted with fix | Layout shift (main / fix / fix + #22) |
| --- | --- | --- | --- | --- | --- | --- |
| 1440x900 | finished | 154, 254, 290 (136 px) | 154 | 112 px | none | 0.141 / 0.072 / 0.031 |
| 1440x900 | empty | 154 | 154 | none | none | 0.071 / 0.059 / 0.015 |
| 390x844 | finished | 132, 276, 333 (201 px) | 132 | 177 px | none | 0.544 / 0.307 / 0.191 |
| 390x844 | empty | 132 | 132 | none | none | 0.294 / 0.280 / 0.146 |

- **On main** the heading moves in two steps. The banner first appears as "Progress pending" (76 px desktop, 120 px at 390), then grows once the stored status loads.
- **With the fix,** the finished batch shifts about as much as the empty batch on the same build. What's left is the access-check hold and the page's own data load. #22 reduces the hold part.

## The banner still works

Flow on the real stack, at 1440x900 and at 390x844, on the fix build and on the fix + #22 build:

1. **Open the finished batch:** no banner is inserted. The status card shows "Execution completed · 2 cases".
2. **Click View progress:** the dialog shows the stored status, "Processing completed". Closing it leaves the banner showing "Batch 25556976 · Processing completed", linked to `/review?batch_id=25556976…`.
3. **With the banner open, go to Batches, the empty batch, then back to the finished batch:**
   - The heading stays at 290 on desktop and 333 at 390. The banner keeps its height (112 / 177 px).
   - During each access check the banner's content is withheld while its space is kept.
4. **Dismiss progress, then open the empty batch:** the heading is at 154 / 132, so no space is left behind.

Active (running) work is checked with the mocked `acceptance/progress-review.mjs`. It passes at 1440 and 390 px on both builds, covering live stage updates, navigation, reload, reconnect, focus and reduced motion. Discovery still selects active work, and the banner shows its current stage.

## Files

- `finished-batch-1440-before-after.png`: the end state of opening the finished batch, main vs fix, at 1440 px.
- `finished-batch-390-before-after.png`: the same comparison at 390 px.
- `banner-open-and-dismissed-1440.png`: the banner after View progress, and the empty batch after Dismiss.

## Review fix: the watched submission refreshes independently (e500f50)

Headed installed Chrome against the real demo API. Batch B ("test", `df171b00…`) was selected
for the banner through View progress, and every detail read for B (`/progress` and the
`/execution` fallback) was left unanswered by the probe. Then batch A (`25556976…`) was opened
from Batches.

| Build | A's status card |
| --- | --- |
| Before (a3d5c92, with #22) | still "Queued for analysis · 2 cases" after 12 s (waiting behind B) |
| After (e500f50, with #22) | "Execution completed · 2 cases" after 114 ms; B's read still outstanding |

The banner probe and banner flow above were re-run on e500f50 (with #22) at 1440 and 390 px
with the same results, and `acceptance/progress-review.mjs` passes.
