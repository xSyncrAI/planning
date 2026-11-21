# Design

## Context

See [proposal](proposal.md) for motivation and [071](../../../tasks/xSyncrAI-071.md) for story mapping. Existing `MatchingRunner` has a provider hook, but `Suggestions` contains only links and citations. `suggestion_input` excludes confirmed links and retains usable permitted references; it currently lacks descriptions/rationale needed for investigation. The integrated graph instantiates matching without a provider and projects only deterministic findings. `BusinessResultV2` requires deterministic execution, null model/prompt and zero provider attempts. The durable supervisor scrubs the child environment and verifies business output by rerunning `BusinessPipeline`. `Budget.call` permits one operation per stage, two attempts, six total calls and 180 seconds. Multi-turn matching cannot simply wrap that hook or enable environment inheritance.

The application independently validates check coverage and outcome gates in `business_policy.py`. Each target request evaluates a full registry; without shared investigation identity, a batch could repeatedly pay to investigate the same case. Dependencies 047/045/057 have review work remaining; their checked interfaces can be reused without claiming their review complete.

## Goals / Non-Goals

**Goals:** one complete opt-in owner CSV/EML vertical slice, model-selected scoped tools, reproducible advisory records, conservative spend accounting, offline replay and existing read-only case display.

**Non-Goals:** see proposal exclusions. No changes to reference completeness, deterministic normalization, confirmed links, quantity candidate scope or clearance rules. No generic agent framework or new reviewer actions.

## Decisions

### 1. Freeze live configuration and introduce explicit compatible versions

Publish new `durable-business-v3` / `application-source-v3` envelopes and results with `business-pipeline-v2` and a separate `matching-investigation-v1` record. Preserve v1/v2 decoders, published releases and historical bytes. Keep deterministic `matching-v1` observations as the authoritative core; add the investigation alongside them rather than retroactively adding fields to accepted matching bytes. New envelope configuration pins mode, allowlisted model, prompt/tool/schema versions, token/call limits and authorized budget scope. Backend publication selects server configuration; browsers cannot supply provider/model settings or secrets. Old pending envelopes retain deterministic execution. No live-to-deterministic downgrade may be reported as live success.

This is preferable to widening the v2 literals and silently reinterpreting historical output. Producers, hydration/dispatch, workflow admission, supervisor, application validation, import and reads must all explicitly negotiate v3 before live activation. Deterministic default remains usable without keys.

### 2. Model chooses bounded snapshot tools

After deterministic matching, derive an immutable investigation view containing unresolved relation/source IDs, candidate completeness, bounded source facts and allowed reference IDs. Expose `list_match_candidates(relation, source_id)` and `inspect_candidate_evidence(relation, source_id, candidate_id)`. Both resolve solely against that view; no database queries, paths, URLs, organization selector or arbitrary text search. Source names/descriptions needed for alias/line hypotheses must be read from verified frozen evidence, not inferred from identifiers. Do not broaden the existing authoritative candidate sets to make an example succeed.

Use an explicit sequential tool loop: initial bounded summary, model-chosen tool calls, checked tool results, then closed final output. Multiple tool calls in a turn count individually. Reject unknown tools, duplicate/foreign call IDs and invalid arguments. Tool responses are at most 16 KiB, with explicit overflow rather than truncation. Supply only relevant CSV/EML-derived facts; general email causal investigation remains excluded.

Each unresolved relation receives suggestion or abstention with target/null, citation IDs, exact supporting excerpts, uncertainty and a short hypothesis. Render factual evidence clauses deterministically from validated sources; label the interpretive conclusion as a model hypothesis. Do not promise automatic semantic proof of arbitrary prose: restrict the persisted rationale to evidence clauses plus bounded interpretive language, rejecting unsupported numerical or authority claims. At least one verified source and candidate citation is required for a suggestion. Missing evidence permits abstention, never invented support. Store no hidden reasoning or raw provider reasoning blocks.

### 3. Keep provider credentials in a fenced supervisor broker

Use a bounded duplex child/supervisor protocol for live v3 jobs: the child chooses tools and builds validated stage requests; a supervisor-side OpenAI broker performs actual calls and durable reservations. The supervisor validates protocol identity, schema, permitted stage/model and size against the pinned job before dispatch. It never executes model tools. Retain the scrubbed child environment and legacy one-shot protocol for deterministic jobs. Only the workflow worker broker receives the OpenAI key through explicit Compose/server configuration; API, frontend, parser and validation-only processes receive none.

This adds a narrow protocol rather than forwarding broad worker secrets or giving children database access. Heartbeats/lease checks continue independently during broker I/O. No database transaction remains open over network waits. Cancel provider tasks and reap the child on shutdown, lost lease or deadline. Provider-side cancellation is not assumed to undo a charge. Scrub errors and record allowlisted returned metadata with length/type validation. SDK hidden retries are zero; provider request/output schemas are tested through the existing SDK's mock transport. Verify current official provider API/model compatibility before enabling a real run; no model/API capability claim is established by this plan.

### 4. Shared budgets and durable idempotent investigations

Legacy deterministic execution retains six provider attempts. V3 matching uses the frozen batch request ceiling for its execution ceiling (default six, maximum 24), 30 seconds per attempt and 180 seconds including replay. Matching is an explicit multi-turn exception to the ordinary two-attempt operation: default four/maximum eight requests per case including every turn and retry, six tool invocations, 60-second subdeadline. Each individual turn permits at most one transient retry within those caps. No retry for refusal, invalid schema, unsupported calls or bad citations. The SDK has no repair loop.

Frozen input defaults to 8,192 with an explicit maximum of 32,768 tokens including tools/history; output remains 1,024 tokens per request; 64 KiB serialized request/response bounds; maximum three registry cases in live demo mode; default six/maximum 24 total provider dispatches across that batch snapshot/configuration, including retries and all target jobs. Reject larger live batches before publication rather than dropping cases. These are implementation ceilings, not spending authorization. Use a conservative supported token counter or a documented byte-based upper bound that includes message/tool overhead; refuse dispatch when the selected model lacks a defensible input/output cost bound. SDK limits must include billed reasoning/output tokens where applicable. Unknown usage stays reserved at maximum cost.

Add workflow-owned investigation and call-reservation tables keyed by organization, snapshot, member case/input revision, context fingerprint and configuration fingerprint. Parent target-job request IDs remain attributable aliases, not part of the shared investigation key. Claim/complete using expiring ownership and existing job-lease fencing; atomically reserve count and conservative cost before each call against investigation, batch and authorized-run ledgers. Use decimal cost arithmetic and reject boolean/negative/unknown usage categories. Reuse terminal records across target jobs and durable retries. Concurrent consumers await bounded completion; they cannot independently dispatch. A crash between reservation and usable recorded output marks that call indeterminate and retains its maximum reservation; do not automatically redispatch that turn. Complete with truthful advisory failure when possible. An explicit new authorized run is needed to try an indeterminate investigation again.

Existing durable execution retry ceilings remain upper bounds; they never reset these stricter logical/batch/run budgets. Model outage completed as advisory fallback does not trigger durable retries. Outer deadline expiry still fails processing. New replay validations share remaining execution time and never reset a budget.

### 5. Separate replay, independent acceptance and outcomes

Persist sanitized structured provider output, tool names/arguments/results and hashes, call/model/version/usage metadata and closed final record before marking an investigation terminal. Store only the supported structured content needed for reproducibility, excluding private reasoning and secrets. Transport includes immutable records and fingerprint bindings, not credentials or internal storage paths.

Replace the supervisor's live rerun with deterministic-core recomputation plus offline investigation validation: rebuild permitted tools from frozen evidence; compare recorded tool results; verify citations, final output and actual call accounting; project the same authoritative checks with the recorded advisory extension. Reconciliation replay and application import perform no provider calls. Application acceptance independently derives allowed IDs, source text and relation scope from its frozen envelope rather than trusting workflow flags or importing workflow validation code. It checks state/metadata consistency and rejects modified evidence, unknown versions, duplicate identities and foreign records. It cannot prove the provider's identity from text alone; trusted broker records and real acceptance evidence establish participation.

Store recommendations in an application-owned immutable advisory collection linked to result/case/request/context, separately from confirmed relationship and check tables. Use result/investigation identity uniqueness; identical imports are no-ops and conflicting bytes fail. Apply existing current security, active request, input/context/policy and correction fences. Valid late output stays historical. Outcome evaluator consumes only deterministic checks/confirmed identities; test identical outcome/check sets with assistance on and off.

### 6. Existing case experience and acceptance

Extend bounded case reads with a matching-assistance collection and safe status/model summary. In `frontend/src/cases/Analysis.tsx` / `Workspace.tsx`, place a read-only section beside the evidence-backed explanation and existing sources. Follow the mock's case evidence/citation layout and review warning patterns; add assistance attribution/status because the mock has no live-agent panel. Do not expose its decision controls. Distinguish live suggestion, live abstention, deterministic disabled, not needed, unavailable configuration, failed investigation and deterministic fallback; preserve stale/historical banners and source access checks. No queue/Overview outcome/count change.

Reuse `database/verify_business_pipeline.py`, `frontend/acceptance/business-pipeline.mjs`, integration/matching/durable suites and 060's disposable lifecycle. Offline SDK/tool, application acceptance, migration/role and browser tests precede a real run. Prepare supported CSV fixtures whose actual parsed fields and permitted candidates permit model-chosen inspection: one ambiguity with supporting evidence, another genuinely insufficient case for abstention, and an exact-match control. Prove fixture feasibility against current normalization and candidate building offline; labels remain assertion-only. If the model abstains on the supported case, record it honestly and do not claim the suggestion criterion passed. Demonstrate actual provider outage separately with sanitized evidence; injected offline failures alone do not establish live outage behavior.

## Risks / Trade-offs

- Model-selected tool trajectories vary → closed tools, conservative caps and honest incomplete acceptance; no scripted results to force success.
- Strict batch limits may leave later investigations budget-exhausted → explicit status and small demo fixtures; do not silently increase limits.
- Reservation/response crashes sacrifice availability → retain maximum reservation and indeterminate failure rather than risk duplicate charges.
- New protocol and contracts span both services → implement the offline vertical slice first, then guarded real execution; all historical decoder regressions remain required.
- Returned metadata and rationale can contain untrusted content → allowlisted sanitized fields, bounded strings, deterministic evidence clauses and no raw prompt/tool transcript in browser APIs.

## Migration Plan

1. Add reversible additive workflow ledger and application advisory tables, scoped service grants and versioned contracts; preserve published releases. Run migration/role and historical replay checks.
2. Deploy compatible readers/validators before selecting v3 live envelopes. Configure deterministic default with no new credentials required.
3. Enable live mode only for a bounded disposable synthetic run with chosen allowlisted model and explicit reservations. Record exact environment/model/prompt/tool versions and commands.
4. Roll back by disabling new live publication; retain records/reservations and historical reads. Existing frozen live requests must complete under supported workers or expose unavailable state, never be silently downgraded. Do not drop audit/ledger tables to roll back.

## Open Questions

- Which supported OpenAI model and provider API settings will be used for the real run? Verify official documentation/pricing at execution time and pin the selected allowlist entry.
- What total paid-test spend cap, request cap and retry authorization does the user approve? No live calls are authorized by the proposal. These values configure stricter ceilings without changing the architecture or offline tasks.


## Authorized rerun revision

After the first real trajectory reached conservative input/attempt limits, the
user requested increased calls and a $2 rerun cap. Preserve that failed evidence.
The new run explicitly selects eight calls/case, 24/batch and execution, 48 across
the entire test including retries, 32,768 conservative input bound, $1/batch and
$2 total. One transient retry/turn, six tools, 60/180-second deadlines and all
business authority boundaries remain. Old frozen configurations/defaults keep
four/six/8,192. Add wf_0005 and immutable 11.0.0/12.0.0 contract candidates (12.0.0 includes the expanded case reader) rather than
editing published migration/release bytes. Maximum reservations at the chosen
$0.25/$1.00 per-million rates are $0.442368 for 48 full-size calls. This revision
explicitly authorizes a new trajectory; it does not rewrite the earlier failure.

The expanded run also exposed application SQL's original six-dispatch guard.
app_0020 replaces it with the frozen execution ceiling capped at 24, preserving
historical six-call requests. Recorded real 14-call projections pass zero-call
workflow/application/SQL replay; wrong citation IDs remain permanent failures.
Expanded browser acceptance remains pending, not implied by the migration fix.

## Citation selection refinement within 071

The user approved fixing citation selection within this story. New explicitly
selected `matching-prompt-v2` renders only short case-local S/C citation labels
and constrains the final schema to visible labels. The broker resolves exact
labels to original immutable citation hashes; unknown/duplicate labels fail.
The audit retains the closed provider label output, exact label mapping and
normalized output. Offline replay and independent application acceptance rebuild
the label map from frozen source evidence and the tool prefix visible at each
turn, rejecting swapped/foreign maps or altered selections. Prior v1 prompts,
recorded bytes and citation validation remain unchanged. app_0021 admits the
frozen prompt identity; compatible contract candidate 13.0.0 adds the v2 identity.
No fuzzy matching, invented support or citation repair calls are introduced.

The insufficient fixture must actually omit supplier name/remit, PO and item/line
references. The earlier fixture still supplied PO-1/ITEM-1, allowing legitimate
PO/line hypotheses alongside supplier abstention. The revised fixture removes
those business references; no expected decision labels are sent to the model.
A separately recorded corrected-profile live test uses the unused $2 authorization
allowance after deducting all 14 previous dispatch reservations and requests.
