# 071 verification evidence

Current status: **final real browser acceptance passed** with prompt-v2 and the
eight-call UI reader. The latest result is
[final run summary](live/citation-labels-v2-ui/run-summary.json). Earlier failures
below are retained as history, not the current acceptance result.
`offline/` contains real browser/Compose/application persistence evidence with an
injected SDK HTTP transport. The production worker has no mock-provider flag.

## Reproduce offline

From the repository root, using the existing virtual environments and Docker:

```sh
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_publication
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_business_pipeline
PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_matching_workspace.py
backend/.venv/bin/python scripts/contracts.py check
openspec validate integrate-live-agentic-matching --strict
python3 scripts/render_backlog.py --check
```

Service checks used each service's installed `.venv/bin/ruff` and
`.venv/bin/python -m pytest -q` (Poetry CLI is absent), followed by contract checks.
Workflow: 687 passed; backend: 559 passed/10 skipped. Additional supervisor
lifecycle tests after the full run: 20 passed. Frontend: `npm run typecheck`,
`npm run lint`, `npm test -- --maxWorkers=1`, `npm run contracts:check`: 218 passed.
A parallel frontend run during image builds exceeded test timeouts; the complete
single-worker run passed. Process signaling and backend test sockets require
permissions beyond the default sandbox; those checks passed with escalation.

## Browser evidence

`browser-summary.json` identifies actual current synthetic cases. INV-7101 has
verified invoice/candidate supplier-name support and a 3-call suggestion;
INV-7102 lacks supplier name/address and abstains after 3 calls. INV-7103 uses
confirmed exact relationships and makes zero calls (other deterministic checks
can still require review). Queue/outcome authority does not consume suggestions.
The test provider selects list/inspect calls over the actual parsed snapshots;
it receives no answer labels. It is not evidence of real model accuracy.

`INV-710*-assistance.png` shows focused desktop panels; matching mobile images
show the same read-only section. `historical.png` follows an owner correction;
`outage.png` shows a separate injected connection failure. Authorized citation
retrieval and missing/foreign scope denials were asserted. `provider-audit.json`
contains bounded sanitized records and conservative reservations (not billed cost).
Investigations may repeat across target results; logical calls are shared.
Historical ALIAS/ABSTAIN/EXACT images and `failure.png` retain earlier test history;
the INV-710* images and current summary are the final successful run. Earlier
fixture identifiers were replaced with opaque IDs to keep assertion labels out of
runtime inputs. No credentials, raw provider reasoning or private paths are saved.

The final browser run used the Linux TSYNC file/network-denial policy. A separate
Linux probe verified mounted-secret reads fail both in the graph thread and an
already-created executor thread, with the actual v3 graph still functional.
Cleanup removed only harness-owned services and volumes. Local image/build cache
is retained. Existing environments were not reset or migrated.

## Approved paid run

User explicitly approved the following run in this session: `gpt-6-luna`, total **$0.10**, at most **12 requests including retries**
across the suggestion/abstention/exact batch and separate outage batch. At most
one retry per transient turn, still within 4 calls/case and 6/batch; no retries
for invalid output/refusal and no rerun to force a desired suggestion. Enclosing
execution is 180 seconds, case investigation 60 seconds; input/output ceilings
are 8192/1024 tokens. An unsuccessful real trajectory remains failed acceptance.

Official [model documentation](https://developers.openai.com/api/docs/models/gpt-6-luna)
checked November 20, 2026 lists Responses function calling/structured outputs and
standard text prices $0.10 input/$0.50 output per million tokens. Propose
conservative reservation rates $0.25/$1.00 per million, covering these rates with
headroom, $0.05 per batch/$0.10 total. Twelve maximum-size dispatch reservations
at those ceilings total $0.036864; unknown usage stays fully reserved. Reverify
pricing and account/model access immediately before execution. Tool schemas follow
the [official strict function-calling guide](https://developers.openai.com/api/docs/guides/function-calling).
The user approved these total limits and retry policy. The validated run identity
and configuration are retained in `live/approved-configuration.json`.

For execution, use the fresh authorized-run UUID and validated
`MatchingConfiguration` JSON, mount the existing private key only into the worker,
and invoke the same harness with `--live-config <approved-json> --key-file <private-file>`.
The live harness uses the production entrypoint, actual OpenAI calls and a separate
owned worker DNS outage. It captures sanitized audit/usage/reservations and execution
latency under `live/`, then removes its own services/volumes. Do not pass a key in
command-line arguments or check credentials into evidence. The real three-case run completed with truthful fallback, but the browser
acceptance failed at the supported-suggestion assertion. Five completed OpenAI
requests used 5,248 input and 250 output tokens. Model-selected supplier list and
evidence inspection were recorded. The supported case reached the conservative
8,192-byte-plus-framing input bound as tool history grew; no overflow call was
sent. The insufficient case exhausted the shared local attempt budget (which
also conservatively counted a rejected preflight), without producing final
abstention. Exact relationships remained deterministic with zero calls.

The five dispatches reserved $0.015360; standard token-price calculation is
$0.0006498 before cache/account-specific billing adjustments. This is an estimate,
not an invoice. Target-job execution durations were 13.329, 5.509 and 3.462 seconds,
including cached replay; these are execution latencies, not per-provider timings.
No matching case was re-executed to seek a preferred outcome. The main audit,
failure screenshot and approved configuration are preserved. A separate outage-only
continuation uses the same approved run scope with a reduced 7-request/$0.084640
ceiling, so separate disposable ledgers cannot reset the original total allowance. Present real 071 evidence alongside [069](../../xSyncrAI-069.md), without
claiming its prerequisite reviews or broader connected-demo gate are complete.


The separate outage control **passed**: `live/outage-control/` contains the
browser summary, outage screenshot and sanitized call ledger. The owned worker's
OpenAI hostname was redirected to loopback before its new case started, producing
two actual connection failures, one permitted transient retry, and visible
`matching_provider_unavailable` fallback. This is a controlled worker connectivity
outage, not an assertion that OpenAI's service was down. Across both disposable
environments, seven attempts reserved **$0.021504**; five actual successful
provider responses reported the usage above. Remaining five requests were not
used. Both environments and volumes were removed and temporary private key files
were deleted. Overall live recommendation acceptance remains **failed**, task
6.4 stays unchecked, and 071 remains In Progress. No commit/push/archive.


## Authorized expanded rerun ($2)

The user explicitly requested increased call capacity and a $2 total rerun ceiling.
`live/expanded-2usd/approved-configuration.json` pins a fresh run identity,
eight requests/case, 24/batch/execution, 48/run, $1/batch and $2 total, 32,768 input
and unchanged 1,024 output, six tools, 60/180-second deadlines and one transient
retry/turn. The model, evidence fixtures and matching authority remain unchanged.
The byte-based conservative input guard was also raised because it independently
blocked the first trajectory; all bounds remain enforced before dispatch.

Use the same command with the new config and `--run-label expanded-2usd` to retain
the original evidence (a new paid run requires authorization; do not blindly
repeat this invocation). wf_0005 and contract candidate 12.0.0 are required for
expanded profiles; old published releases and migrations are unchanged. Defaults
still select four/six/8,192. SDK seven-turn/default-limit and shared 24th/25th-attempt
checks passed. Full backend 560 passed/10 skipped, workflow 695 passed,
format/lint, aggregate contracts and frontend contract checks passed, as did
expanded ledger/migration rollback and frozen application publication checks.

The real expanded run completed with **14 successful requests**, 25,415 input/
2,091 output tokens, $0.003587 estimated standard token cost (not an invoice) and
$0.129024 conservative reservations. Both investigations completed seven turns;
the larger call/input ceilings were not exhausted. One final recommendation had
a mistyped candidate citation hash and was correctly rejected. The other had
supported PO/line suggestions and supplier abstention, passing independent Python
advice validation. Exact matching used zero calls.

Browser acceptance **failed** before case inspection: app.business_complete still
had an old six-dispatch admission ceiling. Added **app_0020**; workflow and
independent application replay of the recorded provider records pass without
provider calls, and disposable SQL checks demonstrate old rejection/new acceptance
at 14, overflow rejection at 25, and rollback/re-upgrade safety. Reproduce:

```sh
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_expanded
```

`frozen-replay-envelope.json` contains only the synthetic frozen source envelope;
`offline-replayed-result.json` is explicitly a deterministic reconstruction from
the actual sanitized provider records, not a second live result.
`application-boundary-replay.json` records the zero-call SQL test. `run-summary.json`
and `failure.png` retain the actual failed expanded browser run. No additional
model trajectory was run to replace the invalid-citation outcome. The prior
outage evidence remains separate; expanded browser acceptance has not passed.
Both environments were removed and temporary private key files deleted. Remaining
34 requests were unused. No commit, push or archive.


## Citation-selection fix and remaining-budget continuation

Within 071 the user approved replacing copied hashes with short citation handles.
`matching-prompt-v2` exposes case-local S/C labels and a closed enum of evidence
visible at each turn. Exact hashes remain in the canonical decision and audit;
closed provider label output and the mapping are retained for independent replay.
Unknown/duplicate labels and altered mappings fail permanently without repair
calls. Prompt-v1 bytes/defaults remain unchanged. app_0021 and candidate 13.0.0
carry the new prompt identity; no separate story is created.

The corrected insufficient fixture omits PO, item and line references as well as
supplier name/remit. The older fixture's PO-1/ITEM-1 allowed legitimate PO/line
hypotheses, so it did not require a whole-case abstention. Fixture expected labels
remain assertion-only. In the first offline v2 browser attempt, empty original
fields exposed a source-handle reconstruction mismatch: extraction offers no
original citation for an empty cell. The independent label validator now derives
source handles from nonempty original fields, while preserving full source and
candidate citation checks. A new missing-identity replay fixture covers this.

Checks: workflow **703 passed**, backend full suite **564 passed/10 skipped**;
after the empty-source fix, focused independent acceptance/contracts **47 passed**.
Format/lint, aggregate independent contracts, frontend contract checks and
app_0021 isolated catalog/migration passed. Offline browser evidence under
`offline/citation-labels-v2-verified/` passed supported suggestion, genuine
whole-case abstention, exact zero-call control, source links, reopen/historical
state, foreign access and outage. The earlier failed offline attempt is retained
under `offline/citation-labels-v2/`.

The live continuation is stored under `live/citation-labels-v2/`. Its approved
configuration and `budget-continuation.json` deduct the expanded run's 14 requests
and $0.129024 reservations: **34 requests / $1.870976 remain**, using the same
$2/48-request authorization and a fresh identity for the changed frozen prompt.
The run is in progress; no live acceptance result is inferred yet. The harness
now retains synthetic frozen workflow input/result pairs for zero-call diagnosis
as well as the bounded sanitized provider audit. No secrets/private reasoning
are present in those artifacts.


The first real v2 run successfully validated/imported all three cases (suggestion
7 calls, genuine whole-case abstention 7, exact control 0). The browser found the
React response guard's stale four-call cap. That guard now supports the already
approved maximum of eight, with explicit seven/eight success and nine rejection
tests. Those 14 focused UI tests plus type/lint passed. The prior 14-request
trajectory remains recorded under `live/citation-labels-v2/`.

The UI retest under `live/citation-labels-v2-ui/` is in progress and caps itself at
**20 requests/$1.741952** after deducting both prior 14-request runs' reservations.
It does not increase the original $2/48-request authorization. Browser/source/
historical/outage acceptance must still pass; citation/provider results from the
preceding run are not used to declare the rendering test passed.


## Final real acceptance — passed

`live/citation-labels-v2-ui/` is the authoritative final browser/provider evidence.
The browser verified real upload/finalization/Start analysis, a supported cited
suggestion (7 requests), genuine whole-case abstention (7), exact-match zero-call
control, persisted/reopened display, guarded source download, historical advice
after correction and foreign/missing case denials. A separate owned-worker
OpenAI-hostname outage produced two actual connection failures and visible
fallback, without claiming OpenAI's public service was down. Screenshots include
desktop/mobile assistance, historical state and outage. All model suggestions
remain unconfirmed; deterministic outcome/payment authority is unchanged.

The final run made 16 attempts and reported 18,222 input/1,522 output tokens;
standard input/output token-rate estimate **$0.0025832**, not an invoice. Full
reservations including unknown outage usage were **$0.147456**. Across all runs
under the $2 scope, **44/48 attempts** reserved **$0.405504**. The original separate
$0.10 test remains separate history. Final execution durations were 30.142126,
3.356459, 2.79029 and 4.593815 seconds, including recorded replay/outage. These
are job-execution latencies, not provider-only measurements.

The final frontend suite passed **221 tests**, type/lint and contracts; workflow
703 passed; backend 564 full-suite passes/10 skips plus 47 focused tests following
the empty-source correction. Migration/recorded-output replay and aggregate
contracts passed. Owned services/volumes and temporary keys were cleaned up; no
ordinary environment was reset. OpenSpec is **20/20**, story **In Review**.
No sync/archive, commit or push was performed. Review the evidence alongside
069's gate; this does not approve inherited prerequisite contracts or 072.
