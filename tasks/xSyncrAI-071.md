# xSyncrAI-071 — Integrate live agentic matching into the owner workflow

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Priority / scope | P0 / Core for the stakeholder demo |
| Dependencies | 047 matching, 045 durable jobs, 039 dispatch/import, 050 integrated business pipeline, 057 case inspection/queue |
| OpenSpec change | [integrate-live-agentic-matching](../openspec/changes/integrate-live-agentic-matching/proposal.md) |

## Objective and demo promise

Add substantive live OpenAI matching investigation to the existing connected owner CSV/EML workflow before the weekend stakeholder demo. An authorized owner uploads supported evidence and starts analysis; the durable worker invokes a model that can choose bounded read-only evidence tools, propose a supplier/PO/line match with citations, or explicitly abstain. Persist and show the validated recommendation in the existing case inspection experience. A single fixed prompt, finding-order selection, scripted result or CLI-only example does not satisfy this story.

This task does **not** make CSV extraction model-driven. Keep direct structured parsing, exact matches, reconciliation arithmetic, required-evidence rules and outcome acceptance deterministic. Model suggestions remain unconfirmed and cannot overwrite exact/reviewer-confirmed links, narrow authoritative candidate sets, satisfy missing identity gates or create clearance/payment authority. The stakeholder description is **live agentic matching assistance**, not fully model-driven extraction or autonomous approval.

## Current implementation and reuse points

- [Matching runner](../agentic-workflow/src/workflows/matching.py): `MatchingRunner(provider=...)` and `suggest_matches` expose a suggestion hook after exact matching, with candidate validation. Inspect current contracts before extending them.
- [Integrated graph](../agentic-workflow/src/workflows/business_pipeline.py): constructs matching without a provider. Introduce explicit opt-in injection/configuration here and into the durable execution path; setting a root `.env` key alone does not enable it.
- [Matching contracts](../agentic-workflow/src/contracts/matching.py), reference resolution and existing replay checks: preserve source IDs, unresolved candidates, confirmation lineage and independent validation.
- [Pipeline guide](../agentic-workflow/PIPELINE.md), [application sync](../backend/SYNC.md), and [050 evidence](xSyncrAI-050.md): real persisted owner CSV/EML execution already exists. Keep its deterministic mode working.
- [Existing explanation adapter](../agentic-workflow/src/workflows/explanation_provider.py): reuse appropriate SDK/configuration/error-handling patterns, not its finding-selection-only behavior.
- [Mock walkthrough](../mocks/README.md) and existing case inspection guide the placement of suggestions and citations. No new full review workspace is required.

## Original engineer handoff

The following handoff is retained for context. The linked OpenSpec design, specifications and tasks now own detailed requirements, resolved planning defaults and implementation progress.

### Implementation work packages

### 1. Bounded live matching agent

Run after deterministic matching identifies unresolved supplier, PO or line candidates. Give the agent a scoped case summary and unresolved relations, not the entire database or evaluation labels. Provide at least two useful application-backed tools, for example `list_match_candidates(relation, source_id)` and `inspect_candidate_evidence(candidate_id)`. Read tools operate only over the immutable authorized request snapshot and allowed reference IDs; the model chooses which evidence to inspect. Do not expose general SQL, filesystem, arbitrary URLs, mutations or organization selectors.

Return a closed structured recommendation: source/relation, allowed target ID or abstention, evidence/citation IDs, concise evidence-grounded rationale and explicit uncertainty. Treat evidence text as untrusted data, including instruction-like text. Validate tool arguments, candidate membership, exact cited source fragments and output schema independently. Reject unsupported IDs/references and claims; label remaining interpretation as a model hypothesis. Numeric comparison facts must come from deterministic checks. Do not persist private chain-of-thought; retain only tool audit metadata and user-facing conclusions.

Reuse the current suggestion contract where sufficient. If it lacks citations/rationale/audit fields, define a versioned compatible extension and the required producer, replay, import and consumer changes. Existing accepted historical bytes must remain readable; no rewrite of published releases.

### 2. Durable integration, persistence and visibility

Add explicit server-controlled deterministic/live mode and an allowlisted configured model. Deliver the key only to the workflow process that makes calls; verify durable child-process environment/sandbox inheritance and Compose secrets/configuration. Never read keys into prompts, browser responses, logs, snapshots or fixtures. Missing live configuration must be visible and must not silently become a successful live run.

Share existing execution deadlines, cancellation, attempt budgets and lease fencing. Proposed starting limits for grooming: one investigation per unresolved case, at most four model requests and six tool invocations, tool results capped at 16 KiB each, explicit input/output token caps and a 60-second investigation subdeadline within the enclosing run. Count all retries and durable re-executions; cap batch-level calls/spend, not only a single request. Reconcile these values with the current shared six-attempt ceiling and 180-second execution budget before coding. Limit demo batch size explicitly; do not silently drop cases or enlarge budgets. Disable SDK hidden retries and bound transient retries only.

Record provider, requested/returned model, prompt/tool/schema versions, call attempts, available usage, recommendation method and sanitized failure/fallback reason. Preserve immutable model output and a safe tool-call audit sufficient for replay. Downstream replay and the worker supervisor must validate recorded output without calling the model again. Hydration/import, independent application validation and case reads must accept the new supported result shape explicitly; do not assume passing local matching tests proves integration.

Persist suggestions separately from confirmed links and business outcomes, with request/input/context identities and citations. Existing stale-result, correction, tenant, policy and security fences apply. Retry/import must not duplicate findings; replay must not spend again merely to validate. On provider refusal, invalid output, outage or budget exhaustion, retain unresolved deterministic results and show the actual failure/fallback state. No failure may be labeled successful live investigation.

Use the existing read-only case inspection to show recommendation, rationale, uncertainty, source links, model participation and live/fallback/unavailable state. This story owns any additive API contract, migration and UI wiring needed for that display; no automatic implementation of 040/041/058 or manual confirmation UI is required. Preserve queue and Overview outcome semantics.

### 3. Verification and demo handoff

Offline tests first: SDK request/tool schemas, multi-turn tool dispatch, allowed/cross-case/foreign IDs, forged citations, prompt injection, abstention, fixed-match preservation, unsupported tool calls, usage/budget/time limits, refusals, malformed output, transient retries, cancellation, lost lease, replay without extra calls, duplicate import and stale correction rejection. Include independent application acceptance and browser rendering tests; use a mock provider only for these offline checks.

Then execute a separately bounded live smoke test on disposable synthetic data, through browser upload → finalization → Start analysis → durable agent execution → persisted read-only recommendation. Use two prepared ambiguous scenarios (for example a supplier alias and a PO line-description mismatch) whose candidate set is demonstrably complete. At least one scenario must require model-chosen evidence inspection and yield a supported suggestion; another must demonstrate abstention for genuinely insufficient evidence. Include an exact-match control proving deterministic links are unchanged and no unnecessary live call occurs. Fixture answer labels are assertion-only, never runtime inputs. An ambiguous recommendation may correctly leave the case awaiting review; do not promise auto-clear or fabricate a match.

Run relevant workflow/backend/frontend checks, aggregate contract verification, real disposable pipeline verification and an extension to the 069 acceptance path. Demonstrate a provider outage separately. Document exact invocation, startup/configuration, model/prompt versions, real sanitized tool/call evidence, observed latency/usage, reset/cleanup and known limits. Do not claim model accuracy or production reliability from these examples.

## Acceptance criteria

1. Explicit live mode invokes the actual configured OpenAI model from the durable integrated workflow; agent-selected evidence-tool use is demonstrated, not a static prompt or scripted result.
2. A supported ambiguous case yields a validated cited recommendation or honest abstention. Exact matches and reconciliation/outcome authority remain unchanged; suggestions never become confirmed relationships automatically.
3. Recommendations, uncertainty, actual model metadata and honest live/failure/fallback state survive persistence/import and appear in existing case inspection with working authorized source links.
4. Tool/data boundaries, retry/lease/cancellation/budget limits, immutable recorded-output replay and stale/foreign-result rejection pass meaningful offline and disposable-service tests.
5. The browser-based bounded live smoke and outage demonstration pass, with reproducible instructions and evidence suitable for 069. Mock-only evidence is insufficient for live acceptance.

## Scope exclusions and decisions before live execution

No integrated PDF extraction, OCR, free-form supplier-email causal investigation, live ERP/email connector, second provider, general autonomous agent, full reviewer decision workspace, policy learning or payment action. Optional Anthropic extraction story 070 is not a prerequisite. Preserve the existing deterministic demo mode.

Engineer may begin proposal and offline implementation planning without credentials. Before any paid smoke test, select a currently supported model, verify current official provider documentation/pricing, obtain the user's total test spend cap and request/retry limits, and configure explicit reservations. Existing key availability is not confirmation of worker access or authorization for unlimited spending. Do not copy prior extraction-provider spending authorizations. No model choice or live-test budget is established by this handoff.

## Status and verification — November 20, 2026

Implementation is In Progress. The opt-in v3 broker, fenced budgets, isolated Linux
child, recorded replay, independent application validation/storage and read-only
case display are implemented. Detailed completion is tracked in the
[OpenSpec checklist](../openspec/changes/integrate-live-agentic-matching/tasks.md).
CSV extraction remains deterministic; integrated field extraction is [072](xSyncrAI-072.md).

Verified offline:

- Workflow format/lint/contracts and full suite: **687 passed**; expanded
  deterministic/v3 deadline, lease, shutdown, oversized-output and invalid-output
  supervisor checks: **20 passed** (requires process-signaling permission).
- Backend format/lint/contracts and full suite: **559 passed, 10 skipped**.
- Frontend type/lint/contracts and single-worker suite: **218 passed**; aggregate
  independent contract verification passed. Candidate 10.0.0 retains prior releases.
- Disposable `database.verify_matching`, `database.verify_matching_publication`
  and `database.verify_business_pipeline` passed, including migration rollback/
  upgrade, runtime grants, shared reservations, indeterminate recovery, frozen
  publication, authoritative promotion and existing race/recovery regressions.
- Linux TSYNC probe passed: original/executor-thread file and secret reads and
  network sockets denied while the actual v3 deterministic graph completes.
- Disposable Linux browser acceptance passed with **SDK mock injection**: supported
  supplier suggestion (3 calls), insufficient-evidence abstention (3), exact-match
  control (0), separate connection outage (2), source links, reopen after start,
  historical result after correction, and missing/foreign case access. Eight calls
  were reserved across the owned run; no actual provider charge occurred.
- Strict OpenSpec, backlog consistency and whitespace/local-link checks passed.

[Evidence and commands](evidence/xSyncrAI-071/README.md) distinguish offline from
live results. The owned Compose services/volumes were removed; existing targets
were untouched. The matching child requires Linux/libseccomp; use Compose on macOS.
Prerequisite story/contract reviews are unchanged. No commit, push or archive.

The user explicitly approved GPT-6 Luna, **$0.10 total / 12 requests including
retries**, at most one retry per transient turn within stricter case/batch limits.
Task 6.3 is complete. The actual production worker issued **five successful OpenAI
Responses requests** and the model selected candidate-list/evidence-inspection
tools. Live acceptance **failed**: the supported case reached the conservative
input capacity bound, and the insufficient case exhausted shared attempt capacity
without producing final abstention. The exact-match control used zero calls.

The run reserved $0.015360; reported usage was 5,248 input/250 output tokens
(estimated standard token cost $0.0006498, not an invoice). Failed trajectories
are retained; no matching case was rerun to force success. A separate outage-only
control passed through real browser intake and production-worker connection
failure, preserving deterministic results and the main run's evidence. Total
accounted attempts were 7 (five successful provider responses plus two
connection failures); total conservative reservations were $0.021504,
within the approved 12-request/$0.10 ceiling. Both owned environments and their
volumes were removed; existing targets were untouched.

[Actual live evidence](evidence/xSyncrAI-071/live/run-summary.json) and
[approved configuration](evidence/xSyncrAI-071/live/approved-configuration.json)
record the bounded run. Task 6.4 remains pending; this is **19/20 tasks**, not a
completed live-acceptance claim. Fix bounded agent/history behavior offline and
review before any new matching trajectory. Present evidence alongside 069's gate;
no sync/archive, commit or push was performed.


### Authorized expanded rerun

The user requested higher call limits and a **$2 total budget** after reviewing
the first real failure. The new frozen profile selects eight calls/case,
24/batch/execution, 48 total requests including retries, $1 per batch and $2
per run, and a 32,768 conservative input bound. Six tools, 1,024 output tokens,
one transient retry/turn and 60/180-second deadlines remain. Old defaults and
frozen profiles retain four/six/8,192. The new run is separate from the first
failure and is stored under `live/expanded-2usd/`; no earlier evidence is erased.

Expanded-profile verification: backend **560 passed/10 skipped**, workflow
**695 passed**, format/lint and independent contracts passed; frontend contract
checks passed. wf_0005 catalog/upgrade and disposable rollback/re-upgrade passed.
Database verification proved eight allowed case ordinals/ninth rejected and an
explicit ten-call shared boundary; application frozen-publication checks passed.
The SDK test exercises seven turns under expanded limits while the default call
profile still stops at four. A workflow supervisor cleanup race found during
regression is handled only after proving its child exited. Contract candidate
12.0.0 includes the expanded reader; 11.0.0 and earlier releases remain immutable.

Expanded live rerun completed: **14 successful requests**, 25,415 input and
2,091 output tokens, estimated standard token cost **$0.003587** (not an invoice),
**$0.129024 reserved** against the $2/48-request scope. Neither case reached the
new capacity ceilings. The first case completed seven turns but its proposed
supplier citation mistyped a hash; validation correctly rejected the entire
recommendation. The other case completed seven turns and produced PO/line
hypotheses with a genuine supplier abstention. Exact matching used zero calls.

The browser acceptance still **failed**: the application SQL admission function
retained a hard-coded six-dispatch ceiling, so the first execution's 14-dispatch
projection was rejected while two cached zero-call projections were accepted.
Added app_0020 to honor the frozen profile capped at 24. A credential-free replay
of the real records passes workflow and independent application validation;
disposable SQL verification proves app_0019 rejects 14, app_0020 accepts it and
rejects 25, with empty rollback/re-upgrade preserved. No new provider calls were
used for that diagnosis/fix, and no citation checks were relaxed.

[Expanded results](evidence/xSyncrAI-071/live/expanded-2usd/run-summary.json),
[boundary replay](evidence/xSyncrAI-071/live/expanded-2usd/application-boundary-replay.json)
and prior failed evidence are retained. Added backend case-reader boundary test
and independent acceptance suite: **43 passed**. Both controlled environments
were cleaned up; the expanded run did not repeat the outage/historical/source-link
browser assertions. The earlier real outage control remains evidence for that
unchanged path. Task 6.4 remains pending (**19/20**). The remaining work is robust
model citation selection and a completed browser acceptance trajectory; increasing
spend does not establish live acceptance.


### Citation-selection fix within 071

The user approved completing the citation fix in this same task. Added explicitly
selected prompt-v2: case-local S/C handles with a closed per-turn enum, lossless
resolution to original hashes, and audit of the original supported label output,
exact mapping and normalized output. Both workflow replay and independent
application validation reconstruct and verify the mapping against evidence visible
at that turn; unknown, duplicate or remapped labels fail without repair calls.
Prompt-v1 defaults and frozen records remain unchanged. app_0021 and contract
candidate 13.0.0 carry the new identity. This is not a new backlog story.

The insufficient-evidence fixture now also omits PO/item/line references; the
older fixture supplied PO-1/ITEM-1 and legitimately permitted PO/line hypotheses
alongside supplier abstention. The new case tests genuine missing matching
support without supplying expected-output labels to the model. Offline SDK,
producer/replay and independent application tests pass; full checks and the
new disposable offline browser acceptance are running. A corrected live run will
use only the unused portion of the approved $2/48-request scope, retaining all
prior failed evidence. No paid requests have been made during this fix yet.


Citation-fix checks completed: **703 workflow tests**, **564 backend tests with
10 skips**, and **47 focused backend acceptance/contract tests** after fixing
source-handle reconstruction for empty original cells. New regression evidence
covers genuine absent supplier/PO/item identifiers, altered label maps, unknown/
duplicate handles and historical v1 replay. Offline browser acceptance passed
under [citation-labels-v2-verified](evidence/xSyncrAI-071/offline/citation-labels-v2-verified/).

The actual prompt-v2 browser test is running under
[live continuation](evidence/xSyncrAI-071/live/citation-labels-v2/budget-continuation.json),
with the previous run's 14 requests/$0.129024 reservations deducted. No new
paid-test budget was added: the continuation is capped at 34 requests/$1.870976.
Task 6.4 remains pending until that browser test actually passes.


The first corrected live trajectory **passed citation validation and application
import**: seven calls for a valid suggestion, seven for genuine whole-case
abstention, exact control zero; all three persisted as accepted results. Its
browser failed only because the React reader still rejected call_count above
four. Updated that guard to the already-supported eight; tests cover rendering
seven/eight calls with source links and rejection at nine. Targeted UI tests
(14) plus type/lint passed. Evidence is preserved under
[live citation-labels-v2](evidence/xSyncrAI-071/live/citation-labels-v2/run-summary.json).

The final UI retest uses only the remaining $2 scope after deducting both prior
14-request runs: **20 requests / $1.741952** maximum. Its
[continuation ledger](evidence/xSyncrAI-071/live/citation-labels-v2-ui/budget-continuation.json)
records that deduction. This repeats a test after an application rendering fix,
not a model retry to obtain a preferred conclusion. It remains in progress.


## Final delivery and review readiness

**20/20 implementation tasks complete; In Review.** The final real OpenAI
browser run passed upload/finalize/Start analysis, supported cited suggestion
(7 calls), genuine whole-case abstention (7), exact-match zero-call control,
authorized source download, reopen/persisted display, historical advice after
correction, foreign/missing scope denial, and separate actual worker connectivity
outage (2 attempts, one permitted retry). Model `gpt-6-luna`, prompt-v2,
matching-tools-v1 and matching-investigation-v1 are retained with sanitized
provider label output, exact mappings, original citations, usage and reservations.
No suggestions became confirmed relationships or changed payment authority.

[Final browser/provider summary](evidence/xSyncrAI-071/live/citation-labels-v2-ui/run-summary.json)
and [browser report](evidence/xSyncrAI-071/live/citation-labels-v2-ui/browser-summary.json)
are the acceptance evidence. Final run: **16 attempts**, 18,222 input/1,522 output
tokens, estimated standard token cost **$0.0025832** (not an invoice), **$0.147456
reserved**. The cumulative $2 authorization used **44/48 attempts** and
**$0.405504 reservations**; the remaining four requests were not used. Target execution
latencies were 30.142, 3.356, 2.790 and 4.594 seconds (including replay/outage;
not per-provider latency). Prior failed trajectories remain intact.

Final checks: workflow **703 passed**; backend full suite **564 passed/10 skipped**
plus **47 focused acceptance/contract tests** after the empty-source regression
fix; frontend **221 passed**, type/lint and contracts passed. app_0021 catalog/
upgrade, app_0020 recorded real-output boundary replay, aggregate contracts,
strict OpenSpec, backlog consistency and maintained local links passed. The
Linux child secret/network policy remains enforced. Final owned services and
volumes were removed, temporary mounted key deleted, existing environments left
untouched. Synthetic bounded acceptance is not a general model-accuracy or
production-reliability claim. Prerequisite story/contract reviews remain unchanged.

This completes the citation fix **inside 071**. Ordinary `./scripts/compose.sh`
still defaults to deterministic mode; live matching needs the explicit matching
override/config/key, finalization and Start analysis. Integrated invoice-field
extraction remains 072. Next step: review 071's evidence before separately
requested sync/archive. No archive, commit or push was performed.

### Manual presenter setup

Added [manual OpenAI demo instructions](../localdev/README.md#manual-openai-ui-demo)
and `scripts/openai-demo.sh` so the presenter can launch the real UI flow with
explicit fresh spend/request limits. It reuses the protected demo account/
migration workflow, installs Alder's analysis policy, starts the matching/sync
workers and prepares the four previously verified CSV shapes. Setup submits no upload/analysis; existing queued live work can resume when
workers start. Run identity and budgets persist across restarts;
key/config files stay private and ignored. Eight launcher tests cover explicit
limits, stable identity, target refusal, meaningful fixture missingness and
absence of upload/provider dispatch or secret output; shell syntax and lint pass.
The launcher itself has not been started against a retained environment by the
assistant; the presenter explicitly authorizes/configures the new manual run by
executing the documented command. Core 071 acceptance evidence/status is unchanged.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
