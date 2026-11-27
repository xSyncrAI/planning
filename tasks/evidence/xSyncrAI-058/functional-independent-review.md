# Independent functional review — 058

Final independent agent review: **passed with no remaining blocking findings**.
Maintainer product acceptance remains separate. No human maintainer approval is
claimed by this record.

## Reviewed source and execution

Production-only frontend SHA256, independently recomputed before and after execution:

`8076176b58fc971ecadd1bb02dbb7e2edd5f518b06c2bd4b3cdcc2d14b99bbcb`

The reviewer independently executed:

```sh
PATH=/opt/homebrew/opt/node@24/bin:$PATH PYTHONPATH=.:backend \
  backend/.venv/bin/python -m scripts.verify_decision_workspace \
  --complete-review --evidence-label independent
```

The random owned Compose stack used real owner sessions, application API,
PostgreSQL, scanner/parser, normalization and deterministic workers. PDF extraction
used the explicit acceptance worker with `httpx.MockTransport`, not a paid provider.
The final run exited zero and removed only its owned resources; a subsequent Docker
inventory found no review containers. No source or checkbox edits were made by the reviewer.

## Actual-service result

All **15 owner scenario groups** passed, including all twenty relationship type/action
combinations, wider header fields, batch peer staleness, old/new revision and run
inspection, explicit exact JSON fragments, historical PDF submitted/original/effective
overlays, three-way decision applicability, reviewed scoped decisions, lost decision
responses, duplicates, local information requests and filtered Save & next.

The separate rerun gate is independently closed by the observed sequence: real enqueue
commit with response lost, reload, explicit identical command/body/key replay, real
worker acceptance, and peer remaining stale until its separate rerun. This is current
integrated-source evidence, not a retroactive claim about the old ddb21b7 review.

Foreground draft recovery and the previously failing source-summary focus/disclosure
restoration passed on the final source. Real viewer history reads and discovery/write
restrictions passed; actual membership deletion followed by foreground validation
removed private review/history and recovery.

- [Owner acceptance and source identity](functionality/independent/acceptance.json)
- [Viewer/revocation acceptance](functionality/independent/access-acceptance.json)
- [Independent service log, including cleanup](functionality/independent/verification.log)
- [Desktop review dialog](functionality/independent/review-1440.png)
- [390px review dialog](functionality/independent/review-390.png)
- [Desktop receipts](functionality/independent/receipts-1440.png)
- [390px receipts](functionality/independent/receipts-390.png)
- [Desktop run history](functionality/independent/history-1440.png)
- [390px run history](functionality/independent/history-390.png)
- [PDF historical run](functionality/independent/historical-pdf.png)
- [390px viewer history](functionality/independent/viewer-history-390.png)

## Independent checks and limits

Independent aggregate contracts and all five frontend contract checker tests passed.
The final recovery regression suite passed **12/12**. An earlier bounded relevant
suite had 209 passes and one load-related five-second timeout; the unchanged test
passed alone. Earlier failed/interrupted runs are not final acceptance evidence.

The reviewer inspected all eight final PNGs. Dialogs, receipts and viewer layouts
are readable. History/PDF images mainly frame run lists; exact-value bodies were
verified by real browser DOM assertions, not claimed as fully photographed.
Full [077 visual/mock comparison](../../xSyncrAI-077.md), native OS focus/screen
readers, Safari/devices and live paid-provider behavior remain unverified. These are
coverage limits, not an invented user-only blocker to this functional delivery.

A prior overlapping-stack run lost its scanner child to memory pressure and required
an owned scanner restart without bypassing readiness. That run later exposed the real
focus race, which was fixed and regression-tested. The **final successful run required
no scanner intervention** and retained the real security gate throughout.
