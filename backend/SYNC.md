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
