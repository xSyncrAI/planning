# Integrated application business pipeline (050)

The `durable-business-v2` / `application-source-v2` executor consumes an immutable
owner CSV/EML envelope and runs the delivered extraction, exact-first matching,
reconciliation and grounded explanation stages. It makes zero provider calls;
model/prompt versions are null. Its output is advisory: only the application's
current-authority policy can accept a reconciliation outcome. No payment is
permitted. PDF/client analysis and live providers remain outside this variant.

From `agentic-workflow/`, run the synthetic application envelope without services:

```sh
.venv/bin/python -m src.integrated_worker < tests/integration/application-envelope.json
```

The example was captured from real 038 publication and 039 hydration in a
harness-owned synthetic database. It includes attributable rejection and missing
fields; successful execution produces review findings, not clearance. Failure
returns nonzero with sanitized stderr and no completed stdout.

Configured Compose runs the executor automatically after explicit app/workflow
upgrades and organization policy installation. Native opt-in processes need
`SYNCRAI_WORKFLOW_DURABLE_ENABLED=true`, `SYNCRAI_WORKFLOW_BUSINESS_ENABLED=true`,
the workflow-only private database file and (API only) internal service-secret
file. The existing durable worker receives no original-evidence mount, migration
credential, application database capability or provider key. Business readiness
requires the compatible schema and a fresh business-capable heartbeat; a skeleton
heartbeat alone is insufficient. Diagnostics and skeleton endpoints stay separate.

Mapping preserves every invoice registry member and source row, distinct document
occurrences, exact source text, correction operations, confirmed links, rejected
records and shared receipt demand. Engine row keys map reversibly to application
line UUIDs. Stable per-registry correlation is derived from snapshot/case identity;
shared check UUIDs use snapshot, rule, type and PO-line subject, independently of
the target request. Rejection excludes demand only with frozen decision authority;
duplicate detection retains rejected counterparts. Unsupported or ambiguous
mappings fail explicitly without dropping records or substituting skeleton output.

All stages and replay validation share one 180-second execution deadline and the
existing six-provider-attempt ceiling. This deterministic variant uses none. The
supervisor independently bounds/reaps its child and replays output facts before
committing under a valid lease. Three durable executions maximum and existing
transient-only retry rules remain in force; valid review/fallback is completion.

Input limits remain 16 MiB encoded, 10 MB original evidence, 100 registry cases,
16 documents, 1,000 lines/expanded rows and 256 expanded documents, with stricter
stage limits applied too. Business output is bounded to 32 MiB; skeleton output
retains its 4 MiB cap. PostgreSQL JSON storage overhead can make its effective
capacity smaller; overflow is explicit, with no truncation or shared-context split.

Retained v1 envelopes/results are immutable and never promoted by 050. An owner
explicitly reruns to create a new v2 request. The `app_0017` rejection upgrade
advances affected legacy contexts while retaining old snapshot bytes; missing
frozen rejection authority fails closed. Migration, reset and rollout commands
remain explicit. Stop consumers to disable activation; retain history and use
forward repair on populated targets.

Verification: workflow `make check POETRY=.venv/bin/poetry`, the integration tests
under `tests/integration/`, and root
`backend/.venv/bin/python -m database.verify_business_pipeline` exercise actual
stages and real authenticated HTTP/worker/application promotion on disposable
PostgreSQL. Root `backend/.venv/bin/python -m scripts.verify_business_workspace`
adds owned real Linux/Compose/browser intake, persisted outcome inspection and
correction/rerun acceptance. Neither harness is held-out evaluation or production
reliability evidence.

## Live matching integration (071, in progress)

The new `business_v3` wire types are opt-in, separate from published v2 bytes.
The application freezes `SYNCRAI_MATCHING_CONFIGURATION` (JSON) in new requests;
its default is deterministic and contains no provider model or paid-run scope.
Live configuration requires an explicit model, authorized run UUID, request and
spend limits, and input/output price ceilings. Configuration is server-owned;
the public Start analysis command accepts none of these fields. Old requests
and frozen envelopes retain their original mode and bytes.

`matching-tools-v1` offers only `list_match_candidates` and
`inspect_candidate_evidence` over the verified case snapshot. Exact/reviewer
links are excluded. Candidate evidence is exposed by model-selected inspection,
not placed wholesale in the initial summary. Tool results are capped at 16 KiB;
unknown tools, foreign sources/targets, duplicate call IDs and overflow fail
explicitly. `matching-investigation-v1` conclusions select allowed targets or
abstain, with genuine invoice/candidate citations and closed hypothesis labels.
Rationale quotes are rendered from those citations; arbitrary factual prose,
numbers and approval claims are not accepted. Replay recomputes tool outputs
without provider access. Live dispatch additionally requires the configured supervisor broker below.

The `matching-prompt-v1` adapter uses the existing OpenAI Responses SDK with
explicit strict function schemas and closed final decisions. See the official
[function-calling guide](https://developers.openai.com/api/docs/guides/function-calling).
It sends quoted spans keyed by citation identity while retaining full local
citation records for validation. Tool turns and transient retries all consume
shared attempts; an input byte upper bound includes schemas/history plus framing,
and overflow fails before reservation/dispatch. Hidden retries and repair calls
are disabled. The SDK transport requires explicit reservation and record-commit
callbacks; there is no unmetered default transport. Current evidence is offline
SDK mock evidence only; model/profile compatibility and a real call remain pending.

The durable v3 path now uses a bounded duplex child/supervisor protocol. The
supervisor independently rebuilds the frozen view, checks the child's provider
context, reserves each call atomically and performs SDK I/O; the child receives
neither provider credentials nor database capabilities. Heartbeat renewal and
cancellation remain independent. Supervisor and downstream replay reconstruct
recorded tool outputs and conclusions without new provider calls.

`wf_0004` adds fenced investigation, call, batch and authorized-run ledgers. A
logical investigation is shared across target jobs for the same frozen case,
context and configuration. Maximum cost reservations are retained conservatively,
including unknown usage and interrupted dispatches. An unrecorded dispatch becomes
an explicit indeterminate failure; automatic recovery does not dispatch it again.
Terminal records are immutable and reused. SDK hidden retries are disabled; only
bounded transient retries are permitted. Per-case request/tool/time limits and
frozen call limits and the shared 180-second execution deadline remain enforced; batch/run budgets
survive durable re-execution. Permanent failures and completed deterministic
fallback do not retry to seek a match.

For Linux workers enable `SYNCRAI_WORKFLOW_MATCHING_ENABLED=true` alongside durable
and business execution, set `SYNCRAI_WORKFLOW_MATCHING_ALLOWED_MODELS` to an explicit
JSON array, and provide `SYNCRAI_WORKFLOW_MATCHING_KEY_FILE` privately to that worker
alone. Missing broker configuration yields visible unavailable assistance; it
never claims successful live participation. A root `.env` API key alone enables
nothing. Select and verify the actual model/API settings and prices before a
separately authorized paid run. Earlier extraction budgets do not carry over.

Offline verification (no paid provider calls):

```sh
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_publication
PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_matching_workspace.py
```

The browser harness defaults to an SDK mock injected only by a mounted test-worker
entrypoint. Production worker entrypoints have no mock-provider setting. The same
harness accepts `--live-config <approved-json> --key-file <private-key-file>` only
for an explicitly authorized live test. The JSON is a validated
`MatchingConfiguration` with model, authorized run UUID, finite request/spend caps
and input/output price ceilings. Real model behavior may abstain or exhaust a cap;
that is reported as failed acceptance, never replaced by a scripted success.
Artifacts separate `tasks/evidence/xSyncrAI-071/offline/` from `live/`.


Native v3 children require Linux `libseccomp` with thread-synchronized filters.
Trusted graph modules, event loop and stdin executor load before the filter;
subsequent file opens, network sockets, process inspection and executable launches
are denied in every child thread. Mounted worker secrets remain inaccessible.
Unsupported platforms or unavailable filters fail closed; use the Linux Compose
worker for matching. Legacy deterministic children keep their existing protocol.
The Linux probe checks both the original and already-created executor thread.

Stateless reasoning-model continuation, when returned, stays opaque in parent
memory and is supplied only to the next provider turn. It is excluded from child
messages, stored audit and browser reads; see the official
[reasoning tool guidance](https://developers.openai.com/api/docs/guides/reasoning).
Reservations are maximum exposure, not billed totals: even known usage does not
release capacity during the authorized run. Interrupted/unknown calls retain the
full reservation. Inspect the sanitized ledgers; do not clear them or retry with a
new run identity without a new authorized budget.


The user-authorized $2 rerun profile selects eight calls/case, 24/batch and
execution, 48/run and a 32,768 conservative input ceiling. Defaults remain four,
six and 8,192; old frozen profiles are not enlarged. Six tools, 1,024 output,
60-second case/180-second execution and one transient retry/turn remain unchanged.
Install `wf_0005` and compatible contract candidate 12.0.0 readers before selecting
expanded limits. Intermediate 11.0.0 and previous candidates remain immutable.
The test reserves $0.009216 maximum/call using $0.25/$1.00 input/output rates per
million tokens; 48 maximum-size calls reserve at most $0.442368. This bound is
separate from billed usage. Use `--run-label expanded-2usd` with the browser
harness to retain failed first-run evidence in its original directory.

Expanded matching also requires **app_0020**: its result-admission function
honors the frozen batch/execution ceiling (at most 24) instead of the old six.
Real 14-request output is verified by zero-provider-call replay using
`PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_expanded`.
The expanded live run remains failed acceptance due to a model citation typo;
no evidence/authority validation is weakened. See the 071 task/evidence status.

`matching-prompt-v2` fixes citation selection using short, case-local S/C labels
and a per-turn closed enum of already-visible evidence. Exact hashes and source
support remain authoritative. The audit retains the closed provider label output,
label mapping and normalized output; replay and application acceptance rebuild
that mapping independently. Prompt-v1 keeps its existing renderer and decoder.
Install app_0021 and compatible contract candidate 13.0.0 before selecting v2.
Private reasoning is still excluded from audit and browser responses. Unknown or
duplicate labels fail permanently, with no fuzzy substitution or model repair.

## Durable PDF variant (072)

`PdfPipeline` uses the same LangGraph stage sequence and deterministic
matching/reconciliation/explanation rules over v4 frozen input. `PdfMapping`
keeps technical PDF rows separate from normalized CSV business records. It
builds the complete shared extraction set, sorted by immutable document identity,
before matching any registry member. Failed/indeterminate siblings remain in the
registry with unknown fields and blockers. Shared receipt demand and duplicate
checks therefore see both CSV and PDF invoices. An authoritative frozen rejection
removes demand while preserving duplicate evidence. Shared check identity remains
bound to snapshot/rule/key and the complete immutable extraction set, rather
than target request. A successful cached rerun keeps check IDs; a known-transient
recovery with a new record receives a distinct scope so earlier unknown checks
remain historical instead of conflicting with recovered evidence.

Durable proposals quote exact complete prepared regions. Local 046 value checks
compute typed values, classifications and findings; frozen owner corrections are
overlaid with explicit operation authority. Pending original revisions stay
unknown and immutable. PDF line paths use technical ordinals internally and are
mapped to stable application line UUIDs per case, including multiple PDFs whose
printed/technical line numbers coincide. Projected citations translate the
standalone PDF source identity to the real immutable application source anchor.

The child obtains records over bounded supervisor IPC; it receives no SDK key or
DB capability. The supervisor compares the complete returned extraction set with
its saved broker records and independently reruns the v4 graph with
`RecordedExtractor`. Replay checks document/occurrence/hash, preparation/parser,
semantic configuration, exact field/span support, corrections and every derived
check/blocker. A provider is never invoked during replay. The durable top-level
extraction audit is authoritative; v4 does not invent standalone legacy
`ExtractionAttempt` timings or pretend cached calls are new dispatches. Historical
call metadata stays in the immutable record; `provider_attempts` counts only new
SDK dispatches in the current execution. Existing standalone and v2/v3 replay
paths retain their original attribution rules.

## Observational stage telemetry (074)

`wf_0008` adds lease-fenced per-job/per-attempt snapshots (bounded by the existing
three-attempt limit). Business children invoked with `--progress` stream closed
allowlisted frames alongside their single terminal result. The supervisor checks
stage order, member/cohort identities, monotonic sequence/counters and size; it
persists stage transitions and throttles same-stage counter flushes to one per
second. Renewal remains independent and cannot fabricate stage advancement.
Skeleton one-shot output and immutable business envelopes/results are unchanged.

The credential-owning supervisor observes PDF extraction/replay from validated
broker records. Failed extractions remain failed observations; replay is not a
new provider call. Pipeline replay validation supplies no new extraction events.
Authenticated `GET /internal/v1/business-runs/{request_id}/progress` returns a
closed `stage-observation-v1` snapshot with job/request/tenant/case/fingerprint,
attempt generation, sequence and actual progress timestamp, or 404 without stage
support/data. Application sync can continue using legacy business status while
stage detail is unavailable. Progress is never proof of correct business output.
Deploy explicitly and retain additive snapshots when rolling back workers.
