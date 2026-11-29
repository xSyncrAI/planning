# Large CSV batch analysis

The CSV lane supports one logical batch with the following maximums. A lower
operator-selected invoice or line limit still applies.

| Data | Limit |
| --- | ---: |
| Included CSV documents | Exactly 4: invoices, suppliers, purchase orders, receipts |
| Invoices | 100 |
| Invoice lines across the batch | 1,000 |
| Supplier rows | 10 |
| Purchase order rows | 100 |
| Receipt rows | 100 |
| Original source bytes in total | 10 MB |
| Frozen parent input | 16 MiB |
| Stage/result output | 32 MiB |

Upload admission remains separate: ten files per request, ten MB per file and
fifty MB per request do not establish analysis support. In particular, the
1,000-invoice fixture is an over-capacity test. One invoice with 1,000 lines
is a different workload and retains all repeated field observations.

## Use the local demo

The `localdev.openai_demo` launcher enables both CSV flags by default and keeps
its existing saved matching configuration, authorized run ID, request limits,
spending limits and key path. It honors an explicit false flag for rollback.
Ordinary Compose defaults remain disabled.

1. Restart the demo with your existing `localdev.openai_demo up` command and the
   same authorized budget arguments. The launcher rejects changed limits.
2. Open an existing supported finalized batch and refresh analysis readiness,
   or upload the four CSV files from `output/openai-demo/large-100-invoices` into
   one new batch. Exclude the README and do not combine test folders.
3. Finalize intake, wait for preparation, refresh readiness and start analysis.
   Progress and accepted outcomes remain available after closing the page.

A previously finalized 100-invoice batch rejected solely for capacity does not
need another upload. New admission also requires a fresh authenticated CSV
worker capability. The UI displays the active invoice/line limits and specific
reference-row or source-byte reasons. Submission repeats these checks under the
existing ownership locks; stale readiness does not authorize dispatch.

Existing legacy batches stay on their original transport on rerun. Disabling
CSV admission blocks new requests for CSV batches rather than interpreting them
as legacy requests. It does not remove accepted history.

## Execution and trust boundary

`durable-csv-batch-v1` freezes the complete source, member, configuration and
request registry once. Matching tasks contain at most three targets, including
a lower frozen matching limit. They do not create independent business batches.
Global reconciliation starts only after every matching receipt is complete.
Duplicates, shared receipt demand, rejected members and uncertainty retain the
complete context; a failed sibling cannot disappear into local clearance.

The compact `csv-evidence-v2`, `csv-extraction-v2` and `csv-reconciliation-v2`
stages share verified references instead of repeating them for every invoice.
They retain up to 20,000 repeated fields and every original provenance dependency.
The isolated child and supervisor independently replay source semantics. A hash
alone never establishes business facts.

The application stores one immutable parent with `durable-csv-case-v1` frames
and imports explicit `durable-csv-case-result-v1` projections. Application-local
source, identity, matching, policy and sentence validation remains authoritative.
Case-only reruns freeze comparison descriptors for siblings without publishing
sibling requests. Corrections racing a result retain it historically and leave
the previous accepted result stale.

Canonical result sections and published completeness proofs are reused only
under exact immutable payload/frame identity. Mutable currentness, evidence,
policy selection and reviewer decisions still receive their existing checks.
Explanation reads materialize the case's global finding source once instead of
unpacking it separately for every displayed check. Legacy/PDF schemas and
interpretation remain unchanged.

## Finite resources, provider limits and recovery

- Matching/reconciliation jobs retain 180-second execution deadlines, 60-second
  renewable leases and at most three attempts. Linux children retain 1 GiB address
  space, 170/180-second CPU limits, bounded IPC and no network/filesystem authority.
- CSV application requests have a 60-minute observation window from first claim;
  legacy requests retain 30 minutes. CSV exchange, SQL statement and database I/O
  bounds are 60, 25 and 30 seconds respectively. Legacy bounds are unchanged.
- CSV progress can span up to 1,000,000 fenced generations. The internal lane is
  checked against immutable request membership. Legacy progress retains its
  three-generation bound; a caller cannot forge the CSV lane or generation.
- Worker container probes run every 20 seconds with a 15-second timeout. Capability
  still requires fresh service/database heartbeats.

Provider reservations share the existing authorized-run and snapshot budget
rows. No limit, run identity or reservation is reset or increased. Completed
investigations survive lease loss; uncertain dispatch keeps its reservation.
Oversized ambiguous provider views remain explicitly unavailable under the
existing provider-view bound. Such work is not presented as a successful live
investigation. Starting analysis still does not authorize payment.

For rollback, set `SYNCRAI_LARGE_CSV_ENABLED=false` and keep
`SYNCRAI_WORKFLOW_CSV_ENABLED=true` until accepted work drains. Retain immutable
parents, receipts and history; downgrading away CSV history is refused. A separate
live smoke needs explicit provider authorization and remaining allowances.

## Verification

The real-service rehearsal in `output/large-csv-acceptance/af4ba9a0` accounted for
all 100 invoices: 90 auto-cleared and ten awaiting review for the authored price
differences. Desktop/mobile case explanations and retained history passed;
101/1,000-invoice readiness and forced submissions were refused with no extra
analysis requests. Two workflow workers were restarted after four completed
receipts, which remained unchanged. Actual provider calls: zero. Owned containers,
volumes and networks were removed.

This rehearsal included an in-flight progress/window fix, controlled recovery of
37 unimported requests and subsequent readback fixes. Its observed analysis time
was 2,330.37 seconds including recovery; it is not an uninterrupted performance
benchmark. A fresh uninterrupted 100-case run was not repeated. Fresh migration,
generation-four, rollback, exact-proof/current-policy and stale-correction checks
passed separately. Two independent isolated Linux replays of the actual 100-case
inputs took 24.23 and 22.30 seconds with exact result equality.

From the repository root, the owned-resource checks make no paid calls:

```sh
backend/.venv/bin/python -m scripts.verify_large_csv_queue
backend/.venv/bin/python -m scripts.verify_large_csv_budgets
backend/.venv/bin/python -m scripts.verify_large_csv_application --small --stale
agentic-workflow/.venv/bin/python -m scripts.verify_large_csv_worker
agentic-workflow/.venv/bin/python -m scripts.verify_large_csv_worker --hundred
backend/.venv/bin/python -m scripts.verify_large_csv_browser
```

The application verifier uses real normalization/admission/import/publication
with an offline source-replayed producer. The browser verifier exercises the
actual services and retains evidence; a script's existence is not a passing run.
Its finite 60-minute browser/80-minute command wait is separate from application
execution limits. `verify_large_csv_replay` accepts explicit retained synthetic
snapshot/receipt/outcome paths for independent no-network replay. Do not run a
second full Compose stack on the four-GB Docker allocation.
