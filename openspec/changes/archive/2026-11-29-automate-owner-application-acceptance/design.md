# Design

## Context

See [proposal](proposal.md) for motivation and [069](../../../../tasks/xSyncrAI-069.md) for scope. Exploration found real-service account/business/matching/PDF/review/Evaluation runners, the 063 R01–R12 recovery suite, and separate browser presentation checks. `scripts/verify_case_workspace.py` seeds case states; `frontend/acceptance/progress-review.mjs` intercepts API responses and fixes port 5192. These are supporting tests, not proof of connected processing. `Project.remove()` in `scripts/verify_demo.py` currently ignores the Compose down result. Existing runners also write evidence into earlier story directories; 059 assumes a Homebrew Node path and an existing frontend build.

The maintained demo-connectivity contract owns quick smoke isolation; case-corrections, case-inspection, exception-queue-workspace, analysis-persistence, evaluation-publication and evaluation-workspace remain the behavior authorities. No new product contract is introduced. Design is required because orchestration spans services, browser processes, credentials and resource lifecycle.

## Goals / Non-Goals

**Goals:** One repeatable current-source gate; actual browser/API/worker/database continuity; auditable per-story coverage; bounded execution with trustworthy cleanup and retained sanitized evidence.

**Non-Goals:** Held-out scoring or dependence on 064; unfinished client flow; integrated Anthropic browser mode; new features or visual redesign; fresh paid provider tests; full 065 acceptance; deployment or retained demo modification. Completed 077 is a regression baseline per user confirmation, not reopened acceptance work.

## Decisions

### 1. Sequential orchestrator with explicit full-gate semantics

Proposed public command: `./scripts/acceptance.sh`, delegating to `backend/.venv/bin/python -m localdev.owner_acceptance`. Preserve `./scripts/connectivity-smoke.sh`. Use explicit subprocess argv/cwd, supported Node selection like quick smoke, finite stage deadlines, process groups, signal forwarding and bounded terminate/kill fallback. Preflight Python environments, synthetic tooling, Node 24, Docker/Compose, browser installation, disk headroom and supported host. Install nothing automatically. Missing prerequisites fail actionably before service startup.

Execute stages serially to avoid competing Compose builds/scanner memory and evidence writes. Reuse existing runners via explicit adapters and optional run/evidence output parameters, preserving standalone defaults. Do not monkey-patch assertions or import scripts whose top-level execution mutates resources. Support `--stage <id>` for diagnosis, but label partial runs incomplete and never emit full-gate success. Do not resume successful stages from old source evidence. No externally supplied database/Compose target is accepted.

Alternative considered: chain every old command unchanged. Rejected because cleanup semantics, fixed ports, stale builds and evidence destinations differ. A single shared mutable environment for every fault suite would increase coupling; keep standalone fault/regression stages isolated while the main journey retains one context.

### 2. Coverage matrix and stage plan

Freeze exact 069 dependencies from backlog at run start. Store a checked manifest mapping every dependency to named assertions, runner, evidence class and owning maintained spec/task. Expand grouped rows below to individual IDs in implementation and fail validation on missing/unknown mappings. Status changes cannot silently remove coverage. Historical live evidence supplements current offline execution and never substitutes for a required current assertion.

| Stage | Stories | Required observations and reuse |
| --- | --- | --- |
| A01 foundation | 001–009, 043–045, 051, 060 | Quick smoke, current contracts, migration heads/runtime roles, real diagnostic, owned-environment bootstrap and durable execution; private shell authorization. |
| A02 accounts | 010–015, 052 | `localdev.acceptance.run`: actual registration, Mailpit verification/recovery, login/logout/expiry/revocation, CSRF and two-organization denial; browser account behavior at desktop/390px. |
| A03 fixtures | 016–021 | Existing synthetic generation/render/adversarial/seal separation tests plus demo fixture setup/reset checks. Verify deterministic development inputs, PDF/EML source lineage and runtime label denial without opening genuine sealed data or importing 064 evaluator work. |
| A04 evidence and request API | 022–028, 054 | Reuse intake/validation/normalization/content/provenance/finalization verifiers and browser intake. Assert invalid types, scanner unavailability, quarantine, partial writes/exclusion, immutable finalization, scoped originals and audit. `database.verify_upload_requests` covers owner-only creation/read, digest/expiry and rollback; no client UI claim. |
| A05 connected owner journey | 025–027, 036–042, 045–050, 053–054, 057–058, 071–072, 074 | New connected browser flow described below, based on business pipeline and complete-review helpers. Actual accepted cases, progress, overview/queue/source navigation and mutations retain the same organization/batch/case identities. |
| A06 provider and workflow boundaries | 046–050, 070–072 | Offline SDK matching/PDF runners, recorded replay and existing extraction/matching/rules/explanation/Linux probes. Cover exact/ambiguous/abstain, malformed/contradictory advice, timeout/retry/exhaustion, deterministic explanation fallback, disabled provider, citations and optional Anthropic adapter isolation. Link existing 071/072 live evidence with its original identity and limits. |
| A07 experience | 051, 053–054, 057–058, 073–077 | Reuse delivery queue/case, check-card and carousel presentation regressions; desktop/390px and intermediate 1000px where layout changes, keyboard/focus, reduced motion, exact amounts/unknowns, empty/error/stale/duplicate/waiting/rejected states. Label synthetic API and seeded states. |
| A08 Evaluation | 042, 059 | `verify_evaluation_workspace` plus publication/API/UI tests: absent report, unmeasured/undefined/zero, retry/error, run selection, role/tenant/revocation denial, immutable idempotent/conflicting publication and API restart persistence. Development report label must stay visible. No 064 call or real seal access. |
| A09 recovery | 037–041, 045, 050, 063, 071–072, 074 | Reuse R01–R12, current-head migrations, atomic import, expired leases, lost responses, corrected/superseded results, failed rerun history, recorded-provider no-redispatch and restart/reconnect. |
| A10 closure | all dependencies | Coverage reconciliation, stable source/build identity, cleanup proofs, preserved sentinel and report validity. |

### 3. Connected journey assertions

Provision a uniquely owned current-head Compose project with verified synthetic owner and separate read-only/foreign users. A02 independently proves account creation; A05 may use the existing demo account bootstrap to avoid repeating account lifecycle for every dataset. No case/result seeding is allowed for the A05 business outcomes.

- Browser uploads supported CSV/reference/EML evidence and a supported text-layer PDF using deterministic offline provider configuration. Finalize only eligible documents, explicitly exclude rejected files, and click Start analysis.
- Follow the submitted batch/submission IDs through actual worker observations and imported outcomes. Observe progress using harness-only process barriers when necessary, not time-based fake percentages. Dismiss the carousel, browse another page, reopen, reload and reconnect; confirm work continues and accepted execution counts agree with persisted state. Do not require a fast run to display every transient stage; A07 tests every visual stage separately.
- Establish both a clean auto-clear and a review-required result. Verify exact amounts, API-backed overview counts, queue filters/pagination/return context, original PDF/CSV/email access and cited field/source lineage. Suggestions remain unconfirmed and cannot authorize a decision.
- Correct a real produced case field and eligible evidence link with rationale. Confirm immutable original/prior values, incremented input revision and stale batch peers, with no automatic rerun. Explicitly rerun; preserve stable case identity and prior runs. Confirm no-op/identical retry behavior using existing version/idempotency boundaries.
- Use separate produced cases for resolve, reject and request-information. Assert eligibility/scope, mandatory rationale, immutable receipt and current history. Save & next respects active filters and skips waiting cases. Read-only/foreign roles cannot mutate or retrieve unauthorized originals. Losing/retrying a response cannot create duplicate decisions; old results cannot overwrite corrections or decisions.
- Reload/restart the API and re-open cases, history and counts to establish persistence. All asserted IDs must trace back to this run's input documents and submission; supporting expected outcomes remain outside service inputs.

Reuse the existing complete-review scenarios for broader duplicate/shared/line discovery states and fault injection rather than requiring the main journey to express every pathological state. Distinguish their setup provenance in the report.

### 4. Lifecycle ownership and failure behavior

Create a run UUID, private temporary credential directory, resource registry and exclusive evidence directory before child startup. Register owned Compose project labels, volume/network IDs and child process groups before launching them. Capture an unrelated sentinel resource and verify its identity/content after cleanup; never remove resources by broad name prefix or prune Docker globally. Restrict teardown to recorded ownership. Project adapters must propagate cleanup command failures and verify no owned containers, volumes, networks or children remain, including startup failure, timeout and SIGINT/SIGTERM. Retry teardown only within a fixed deadline; record assertion failure and cleanup failure independently. Interrupt exits nonzero even if cleanup succeeds.

Build frontend from this source, record image IDs and app/workflow/evaluation migration head sets actually used. Scrub inherited provider keys/config overrides and deny external provider transport for default runner profiles; only loopback/owned-network synthetic SDK responses are permitted. No production route is added for barriers or fixture mutation. Acceptance-only process entry points and mounted overrides stay out of normal application OpenAPI/images where appropriate.

### 5. Evidence and pass criteria

Write `output/owner-acceptance/<run-id>/report.json`, manifest and sanitized captures/log summaries; adapters redirect child evidence there without overwriting 058/063/071/072/077 history. Include stage/scenario status (pending/running/passed/failed/not-run), evidence class, input fixture hashes, Git revision/dirty state, source and lockfile hashes including untracked runtime files, image IDs, migration heads, tool/platform versions, timestamps/durations, provider mode, paid-call count zero, coverage and per-resource cleanup result. Hash product/build inputs before/after; generated output is excluded. A changed input invalidates the gate. Do not publish raw secrets, tokens, cookies, mail links, source text, private paths or unrestricted logs. Report schema and bounded/redacted failure summaries need regression checks.

Full success requires every required stage/assertion passed on the same source identity, complete dependency coverage, no unexpected skips and successful cleanup. Known historical 063 contract-inventory/downgrade findings must be checked on the actual current checkout; they are neither assumed current nor auto-waived. A real failing required check keeps the run failed until resolved. Platform-specific probes run in the existing isolated Linux container where available; unsupported required probes fail with a clear limitation rather than silently passing.

Alternatives considered: screenshots as E2E proof or reopening full 077 parity. Screenshots support interaction assertions and sampled mock comparison, while the user-confirmed completed experience is the regression baseline; exhaustive redesign/acceptance is outside this gate.

## Risks / Trade-offs

- [Large full gate] → Serial stages and image/build reuse with recorded identity; finite measured deadlines and explicit progress. Record actual duration after first run; no invented performance promise.
- [Old harness assumptions at new migrations] → Run current-head probes and correct test setup without weakening forward-only guards or runtime authority.
- [Dirty concurrent 064 work] → Preserve its files, do not depend on its evaluator modules, hash relevant build inputs and fail if they change during acceptance.
- [Destructive fault controls] → Owned targets only, explicit registry and sentinel; never accept a retained demo URL/config.
- [Offline model limits] → Report synthetic provider mode and link historical live runs; no current live reliability or held-out accuracy claim.
- [Browser visual sampling] → Pin mock hash, use comparable synthetic states and retain desktop/narrow captures; state native screen-reader/OS-focus limits.

## Migration Plan

No database or runtime deployment change. Introduce the wrapper/orchestrator, adapt harness output/lifecycle options while preserving default commands, add connected acceptance and focused tests, then execute a complete isolated run. Rollback removes the new command and reverts harness adapters; existing quick smoke and story runners remain usable. Acceptance leaves retained developer/demo databases untouched.

## Open Questions

No blocking product questions. Actual stage durations, resource peak usage and platform-specific limits are measured during implementation and documented from the first complete run.
