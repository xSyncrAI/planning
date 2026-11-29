# Implementation and verification

Implemented `support-large-csv-analysis-batches`. The app can admit and analyze
one four-CSV batch containing up to 100 invoices and 1,000 invoice lines, retaining
complete duplicate/shared-demand context and the existing provider authority and
spending/request ceilings. The local demo launcher enables the lane on restart,
honors an explicit disable flag and preserves its saved authorization exactly.

No backlog story ID has been allocated to this separate functional scope. This
does not expand xSyncrAI-064 or 069, and does not resume their independent heldout
work. Tracking completion here refers to this OpenSpec change's implementation
checklist, not a new backlog delivery assertion. No commit, push, archive or main
spec synchronization was performed.

## Delivered behavior

- Explicit CSV parent, bounded matching task/receipt and case-result contracts;
  compact versioned stages retain all source/correction/reference evidence.
- Additive `app_0032`/`wf_0009` migrations, tenant roles, immutable parents and
  receipts, fenced leases/recovery and shared provider reservation accounting.
- At most three matching targets per task; global reconciliation requires the
  complete registry. Failed/unknown siblings cannot become unsafe local clearance.
- One retained application parent, independently validated case projections,
  current/historical publication, stable shared findings, complete explanations
  and scoped history. Legacy/PDF transports retain their interpretation.
- Capacity-consistent readiness/admission and actionable invoice, line, reference,
  byte and availability feedback. 101/1,000 invoices do not dispatch analysis.
- CSV-specific progress supports more than three leased observations, with an
  immutable lane guard and exact current-generation fencing. CSV application
  observation is 60 minutes; legacy remains 30 minutes and generations 1–3.
  Workflow execution remains 180 seconds with existing leases/attempt ceilings.
- Exact immutable canonical sections/completeness proofs are reused; mutable
  currentness and reviewer decisions remain checked. Explanation data is
  materialized once per case read. Transport selection stays pinned on reruns.

## Real-service acceptance and its limits

Evidence: `output/large-csv-acceptance/af4ba9a0/verification.json`, browser/restart/
recovery/resource/replay reports and desktop/mobile/history/boundary screenshots.
The source set was the user's generated `large-100-invoices` four-CSV folder.

| Observation | Result |
| --- | --- |
| Original analysis requests / accepted results | 100 / 100 |
| Auto-cleared / price differences awaiting review | 90 / 10 |
| Retained application parents | 1 |
| Completed matching tasks / global reconciliation | 34 / 1 |
| Actual provider calls | 0 |
| Maximum observed CSV progress generation | 24 |
| 101 and 1,000 invoices | Readiness disabled Start; forced POST refused with no extra requests |
| Two workflow workers restarted | Four completed receipt hashes retained unchanged |
| Readback | Complete case explanation coverage, desktop/mobile without overflow, retained run inputs |
| Cleanup | Owned containers, volumes and networks removed |

Platform: Linux Docker/Compose services (eight CPUs, 3.825 GiB allocation), macOS
Chromium/Node 24 host. A resource sample was recorded during matching; it is not
claimed as a measured peak. Child resource limits remained enforced.

This was an iterative recovery rehearsal, not an uninterrupted benchmark. It
exposed the inherited three-generation progress constraint, the observation
window, repeated proof work and repeated explanation unpacking. After applying
those fixes in the owned stack, 37 unimported requests were recovered without
changing accepted results, completed matching receipts, provider attempts or
spending. Recovery occurred in steps of 36 and one pending old-window retry.
Observed analysis time was **2,330.37 seconds including recovery**. The original
runner was retained for fresh-browser continuation and resumed only for owned
cleanup. Fresh uninterrupted 100-case execution was **not repeated**; fresh
migration and targeted behavior checks were run separately below.

The actual retained 100-case source/receipts were replayed twice in independent,
network-disabled, read-only Linux children using the final hash-reuse code.
Results were exactly equal: **24.23 s and 22.30 s** (46.53 s combined), below the
unchanged 180-second execution allowance. No key or paid provider was used.

## Executed verification

- Fresh `verify_large_csv_application --small --stale`: passed real intake,
  normalization, same-finalization capability admission, configuration/capability
  races without orphan requests, generation-four progress and forged-generation
  denial, 60-minute CSV observation, canonical SQL/Python fingerprint equality,
  wrong-lease refusal, idempotent import, all case promotions, exact immutable
  proof reuse/missing-check denial, active-policy revocation/restore, disabled
  admission with retained history, and a corrected case-only rerun retained
  historically while the accepted result remains stale.
- `verify_large_csv_queue`: passed real 100-member/34-task admission, concurrency,
  scope/role denial, fenced recovery, immutable receipts and legacy readiness.
- `verify_large_csv_budgets`: passed last-call arbitration, unchanged run/batch
  ceilings, retained uncertain reservations, lease denial and completed-work reuse.
- Final `verify_large_csv_worker`: passed real queue, isolated Linux child,
  mocked SDK, lost-lease restart and durable reservation reuse: **one mocked SDK
  request, zero real calls**. The earlier 100-case exact-reference worker run also
  completed all tasks and global reconciliation with zero SDK dispatches.
- `database.verify_pdf_analysis_requests`: passed independent PDF clearance,
  unknown/arithmetic/shared-demand/duplicate denial, interpretation adoption,
  tamper/revocation checks, owner HTTP reads/corrections and late historical output.
- `database.verify_progress`: passed existing owner admission/normalization/
  finalization/races and persisted progress/pagination, including explicit legacy
  generation-four and forged-CSV-lane denial and the 30-minute legacy window.
  Its 1,000-request metadata fixture is not 1,000-invoice analysis acceptance.
- `database.verify_check_outcomes --projection-only`: passed 109-check totals,
  global priority, shared deduplication, unknown coverage, authorization and
  unchanged read fingerprints. The full connected check initially timed out
  under concurrent verification load. Unchanged HEAD passed as an isolated native
  control; the modified full connected verifier then passed alone, including
  actual legacy execution, accepted/historical reruns, decisions, correction,
  scope/tenant/CSRF gates and multiple human resolutions.
- Final targeted backend suite: **96 passed** (CSV contracts, capacity/commands,
  sync success/failed-sibling semantics, projection, history, check outcomes and
  contract release). Earlier broad backend run: 838 passed, ten skipped and five
  local-server tests requiring loopback permission; those five passed separately.
- Final frontend: **636 tests / 42 files passed**, using `--maxWorkers=1`;
  typecheck passed; consumer manifest and **five contract checks passed**.
  Lint exited successfully with existing warnings in unchanged case components.
- Demo launcher: **ten tests passed**, including unchanged saved authorization
  and explicit rollback preference. No actual demo launcher/live worker was
  started against the user's retained data during implementation.
- Relevant workflow stage/legacy extraction/matching regression set: **100 passed**;
  includes 100 invoices, one 1,000-line invoice, corruption/corrections, cross-group
  duplicates/shared shortfalls and unchanged legacy overflow rejection.
- Both additive migrations applied on fresh owned targets and final catalogs
  captured. All **56 changed Python files** passed Ruff; strict OpenSpec validation
  and `git diff --check` passed. Mirrored service contracts remain identical.

No result above establishes live-provider acceptance. No independent heldout
labels, evaluator reports or 064 evidence were consulted or represented as this
feature's acceptance. The next workflow is review; archive/spec synchronization
requires a separate request.
