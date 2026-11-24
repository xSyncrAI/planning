# Application dispatch and result storage (039)

Explicitly upgrade the selected target to `app_0015` before enabling sync. API and
worker startup never migrate. The independent `xs_sync` runtime can claim work and
call guarded helpers; it cannot call the baseline outcome-import helper, write
case outcomes, or access workflow tables. Existing 038 snapshots stay immutable.

Configured Compose starts `sync-worker` from the backend image. For an explicitly
configured process, set `SYNCRAI_SYNC_ENABLED=true`, `SYNCRAI_SYNC_DATABASE_FILE`
to its sync-only JSON capability, `SYNCRAI_SYNC_SERVICE_SECRET_FILE` to the private
workflow service secret, `SYNCRAI_INTAKE_QUARANTINE_ROOT` to a private read-only
original-evidence root, and `SYNCRAI_WORKFLOW_BASE_URL` to the trusted workflow
origin. Then run `python -m src.sync_worker` from backend. Never mount administrative
or application-owner credentials. The browser only calls the application API.

## Source hydration and transport

The source bundle is assembled from the frozen request/context and immutable
source rows, normalization references, stable line identities and correction
command authority pinned to those revisions. Current business values are not
substituted. Original UTF-8 CSV/EML bytes are read with no-follow descriptors,
verified against the frozen SHA-256 and current admission/security authority,
and embedded in one canonical immutable envelope. Storage paths and credentials
never enter that envelope. Every retry rechecks authority before HTTP.

`durable-business-v1`, mapping `application-source-v1`, carries the full registry
and reference context for each target request. Limits: 100 cases, 16 documents,
1,000 lines, 1,000 expanded source rows, 256 expanded documents, 10,000,000 original
bytes and 16 MiB encoded envelope; responses are capped at 32 MiB. Expanded counts
include the complete repeated registry context. The supported intersection can
be smaller than 038 publication capacity. No evidence is silently dropped or
shared demand split to fit. Capacity errors retain the original request.

The workflow exposes authenticated `/internal/v1/business-capability` and
`/internal/v1/business-runs` contracts. Before the explicit 050 upgrades or with business execution disabled, capability
is unavailable and requests fail safely with `business_pipeline_unavailable`.
The integrated v2 path is described below. Existing `/internal/v1/runs` skeleton and
synchronous diagnostics remain independent. A contract peer used by verification
is synthetic infrastructure evidence, not real reconciliation.

## Recovery and authority

Claims use a 60-second lease, renewed independently every 20 seconds. Every write
checks token, generation and actual expiry after acquiring its locks. Claims and
HTTP exchanges use separate transactions. Five submission attempts use 5/15/30/60
second backoff; polling uses five-second intervals and a persisted 30-minute
observation deadline. Lost acceptance reuses the exact request UUID/envelope.
HTTP uses 5-second connect and 20-second I/O timeouts, disables redirects and proxy
environment variables, and constructs status paths from the configured origin.

Safe errors include `workflow_unavailable`, `business_pipeline_unavailable`,
`workflow_capacity_exceeded`, `evidence_unavailable`, `invalid_workflow_mapping`,
`workflow_payload_conflict` and observation/submission budget exhaustion. Failed
attempts do not invent business-check failures or invalidate earlier accepted
outcomes. An explicit new owner rerun uses 038; there is no automatic new identity.

Validated transport results are immutable and unique per request. Shared check
identity/content is deduplicated within snapshot/rule context. PO-line check IDs
use the published `shared_check_id` UUIDv5 function over snapshot, rule, check type
and subject; a second identifier cannot duplicate the same shared scope. Current eligibility
is rechecked under organization/batch/case locks. Late output stays historical;
039 stores current output as `stored_unpromoted` without updating the accepted
analysis pointer, freshness or business outcome. Processing completion alone is
not clearance or payment authority. `sync_pending_promotion(limit)` is the bounded
handoff inventory for 050; its policy adapter must recheck all current authority
before promotion and must not treat this inventory as permission to accept.

## Owner inspection and operation

GET the existing organization/batch submission's `/execution` for accurate counts,
superseded requests, outcome-pending results and sync-process heartbeat status.
The additive paginated `/execution/requests` metadata contains safe processing/error/import
state; the original `/requests` contract stays unchanged. The Batches Analysis panel polls this application projection, retains
View cases batch navigation, and distinguishes processing from accepted outcomes.
The mock's fixed Processing complete badge is simulation; real pending, mixed and
failed states must be displayed. API liveness is independent of sync readiness.
`python -m src.sync_readiness` checks process/schema readiness; workflow business
capability is separately reported as unavailable until 050.

Stop sync before resetting an owned demo target. Ordinary stop/start retains
requests, mapped envelopes and results. Disable sync to roll back activation;
never delete populated history or downgrade it. Only a harness-owned empty schema
may downgrade/re-upgrade; retained targets use forward repair.

## Verification

From the root, `backend/.venv/bin/python -m database.verify_sync` creates only its
own disposable PostgreSQL target, runs the real 038 producer regression and 039
hydration/import/lease checks against an explicitly synthetic HTTP contract peer,
then removes its target. It does not deploy to developer/demo databases. Service
unit tests and aggregate contracts complement that integration harness. Connected
046–049 execution and accepted business outcome verification belong to 050/069.


Browser acceptance: `backend/.venv/bin/python -m scripts.verify_sync_workspace`
creates and removes its own Compose project, tests real CSV intake and unavailable
business capability, then uses a harness-only contract peer for lost acceptance,
worker/peer restart, browser-close independence, mixed terminal states and corrupt
output rejection. Synthetic desktop/mobile evidence is under
[`tasks/evidence/xSyncrAI-039`](../tasks/evidence/xSyncrAI-039/). The peer target is
absent from ordinary Compose and cannot authorize business outcomes.

## Integrated business execution and promotion (050)

With the explicit `app_0017`/`app_0018` and `wf_0003` upgrades, new unfrozen
requests use `durable-business-v2` / `application-source-v2`. The real
[046–049 executor](../agentic-workflow/PIPELINE.md) runs automatically in configured
Compose; no contract peer or skeleton result can establish an accepted outcome.
Existing frozen v1 envelopes and transport results retain their bytes and stay
ineligible for promotion. Explicit owner rerun creates a fresh logical request.

The application independently checks complete required-check coverage, input and
policy identities, source/correction authority, acyclic provenance, participants
and deterministic sentences before storage or promotion. Empty or partial
all-pass lists are invalid. Valid complete blocked findings become awaiting_review;
only current evidence and every required passing gate permit auto_cleared.
Neither result grants payment authority. The supported variant uses no provider;
model/prompt versions are explicitly null, with actual stage/renderer versions.

A separate bounded loop in sync recovers stored results awaiting promotion even
when no HTTP deliveries remain. Promotion claims have independently renewed leases
and every transition checks current ownership after locks. Narrow helpers recheck
organization, batch, case/input/context versions, selected policy, security
validation, active request and decisions, then commit accepted result/checks,
shared participation, issues, citations, explanations, case outcome and history
atomically. Shared checks use snapshot/rule/type/subject identity; case projections
use request-specific identities without multiplying the canonical shared finding.
Late output remains historical. Failed unchanged reruns preserve prior accepted
outcomes and freshness. Sync still cannot call the old generic outcome helper or
write case outcomes directly.

Accepted explanations are available through the scoped case `explanation` page;
long sentences use bounded text fragments. Queue types derive from actual rule
codes. Existing case/evidence access controls still govern source navigation.
Execution metadata distinguishes completed, outcome-pending, accepted, historical
and invalid results. Browser closure does not interrupt any worker.

Runtime startup never migrates or installs policy. Stop/fence consumers to disable
activation; retain populated history and use forward repair. Do not downgrade a
populated target. `backend/.venv/bin/python -m database.verify_business_pipeline`
uses disposable PostgreSQL and real loopback API/worker processes; the scoped
Compose/browser harness separately verifies actual upload/security/normalization.

## Advisory live matching (071)

New live requests freeze server-owned `SYNCRAI_MATCHING_CONFIGURATION` into the
application request before dispatch. Public commands cannot select providers,
models or credentials. The default remains deterministic v2; saved envelopes are
reused byte-for-byte, including when server configuration changes. Live batches
are capped at three registry members before case/request publication.

Negotiated `durable-business-v3` / `application-source-v3` results carry
`business-pipeline-v2` and separate `matching-investigation-v1` advisory records.
Independent application validation checks frozen case/source/candidate scope,
exact citation support and tool observations. Import and promotion retain their
existing tenant, security, revision, context, policy and idempotency fences.
Recommendations are immutable in `app.matching_recommendations`, separate from
confirmed links and check results. They cannot satisfy identity or clearance gates.

Case GET `/matching-assistance` returns safe status/model metadata and bounded
recommendations with guarded source links, never prompts, private reasoning or
tool transcripts. The page limit is 25; cursor identity is bound to the case and
accepted result/version. Quotes are explicit excerpts with complete original
source access. Historical suggestions remain historical after corrections.

Install app_0019 and wf_0004 explicitly before selecting v3. Keep historical
v1/v2 readers and releases. Disabling new live publication is the rollback;
retained requests, advice, audits and cost reservations must not be erased.
See the [071 design](../openspec/changes/integrate-live-agentic-matching/design.md)
and [workflow setup](../agentic-workflow/PIPELINE.md#live-matching-integration-071-in-progress).

Expanded 071 profiles require wf_0005 and compatible 12.0.0 consumers. Limits
are frozen per request: four/six/8,192 defaults remain; explicitly selected
profiles can use eight calls/case, 24/batch/execution and 32,768 input. Independent
acceptance rejects records beyond their own frozen limits, even when the new
schema permits a larger profile. Public matching reads support up to eight calls.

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

## Frozen PDF transport (072)

Explicit `app_0025` adds a separate PDF-aware authority/hydration path while
retaining historical CSV/EML helpers and envelope bytes. It rechecks admission,
current security hashes/policy, finalization inclusion, owner origins and exact
immutable preparation ID/fingerprint before returning either source descriptors
or an already frozen envelope. A reset/revocation cannot bypass these checks by
replaying stored bytes. Hydration uses the same no-follow private admitted-byte
reader and SHA-256 verification; PDF bytes use canonical base64. Preparation
payload/fingerprint and technical line anchors travel beside the bytes. Storage
keys, private paths and credentials are removed before freezing.

Requests with server-owned extraction configuration select `durable-business-v4`,
`application-source-v4`, `business-pipeline-v3`; the three-PDF bound and existing
stricter aggregate/expanded limits apply. Unknown, malformed or unprepared
versions fail closed without dropping a document. v1/v2/v3 frozen envelopes retain
their original dispatch and exact retry identity. The sync worker observes the
PDF-specific authenticated workflow capability every ten seconds only when its
server extraction configuration is present. Missing/stale/failed observations
publish unavailable capability; a generic or matching heartbeat cannot enable
PDF Start. Transport activation alone does not authorize paid calls; guarded
PDF outcome adoption is described below.

## Guarded PDF adoption (072)

Explicit `app_0026` verifies immutable database preparation/source/line anchors,
exact quoted field support, semantic configuration and model/call metadata before
storing a v4 transport result. `pdf_acceptance.py` independently interprets exact
decimals, required/structural fields, corrections, arithmetic and blockers without
workflow imports or provider access. The database independently checks actual
projected inputs, identity/duplicate evidence and bounded shared demand before
allowing clearance; a workflow clearance flag cannot substitute for those facts.

Promotion stores immutable interpretation records and analysis references in the
same guarded transaction as accepted checks, outcome and the case pointer. Equal
imports/promotions are no-ops; conflicting content fails. Active request, revision,
context, policy, current security and rejection fences retain late output as
history. An injected failure after the first interpretation/reference insertion
rolls back the entire adoption. Initial PDF input revisions and batch context are
never rewritten by extraction. `app_0027` derives reads from the accepted artifact
plus latest authorized field corrections; the original artifact remains intact.


PDF check IDs and shared-check uniqueness include the complete immutable
extraction-record set. A successful cached rerun reuses that scope across targets;
known-transient recovery gets a new scope while keeping earlier unknown checks
and reservations. Historical v1/v2/v3 rows keep the original empty scope and
uniqueness semantics. Conflicting payloads within the same scope still fail.
