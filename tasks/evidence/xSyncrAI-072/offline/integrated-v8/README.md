# Integrated offline acceptance — passed

Run on 2026-11-23 using `scripts/verify_extraction_workspace.py --run-label integrated-v8`
with Node 24 and an acceptance-only AsyncOpenAI SDK mock. No paid calls occurred.
The actual browser, scanner, Linux PDF parser, API, sync/workflow workers and
PostgreSQL ran in an owned disposable project. Cleanup succeeded.

## Verified behavior

- Mixed PDF/CSV upload, security validation, finalization and one Start action.
- Lost successful Start response plus reload recovers one durable command.
- Pending stable case/line identities expose unknown invoice fields.
- Supported invoice reaches independently guarded automatic clearance.
- Keyboard quote activation resolves exact page 1 text; original PDF preview opens.
- Worker restart and unchanged rerun reuse extraction and preserve input revision.
- Five-line PDF with genuinely missing tax retains all lines, null tax and review.
- Injected SDK 503 is shown as temporary failure with unknown invoice values.
- Explicit owner rerun recovers after the mock outage is removed; failure retained.
- SIGKILL after dispatch, lease recovery and owner rerun retain the same
  indeterminate record without redispatch.

See [browser summary](browser-summary.json), [provider audit](provider-audit.json)
and [workflow replay](workflow-replay.json). Eight completed workflow results
produced exactly six durable reservations: three successful responses, two known
server-failure attempts and one unrecorded crash-held call. Mock reservations
were USD 0.170304000 against a USD 0.50 configured test ceiling; these are ledger
reservations at synthetic prices, not actual OpenAI charges. Five immutable
interpretations remain: three completed, one transient failure and one
indeterminate. Both cached and indeterminate reruns added zero calls.

Screenshots: [pending](pending.png), [completed](completed.png),
[missing tax](missing-tax.png), [outage](outage.png),
[indeterminate](indeterminate.png). The indeterminate state additionally passed an explicit
visible-warning assertion before screenshot capture. Visual inspection confirmed
the indeterminate warning/unknown fields and the completed and
missing-tax layouts: original/current values are separate, unknown tax is shown
as missing, and outcomes remain distinct from extraction completion.

Mock design coverage maps to New batch/Batches, Evidence processing and case
field/source inspection, including quote dialog and original evidence access.
Existing correction/source/version behavior is additionally covered by database
and UI tests. This does not establish the 074 processing carousel, full review
decisions, live-provider acceptance, large-batch throughput or held-out evaluation.
Earlier integrated-v1–v5 failures, the deliberately interrupted v6 and the v7
passing data audit with incomplete final screenshot remain
separate evidence; they are not counted as acceptance.
