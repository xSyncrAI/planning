# xSyncrAI — MVP 1 Delivery Backlog

Story data is maintained in [the JSON source](xSyncrAI-MVP1-Backlog.json). The story index, details, progress, and totals below are generated; edit JSON and run `python3 scripts/render_backlog.py` from the repository root. Milestone guidance outside generated sections remains editable here. The PowerPoint is a presentation snapshot. It defines **65 core items** and **3 stretch items**, not an effort or calendar estimate. Items were initially **To Do**, with assignee **Unassigned** and estimate **Unestimated**. Update these records and regenerate the presentation when status changes. No Jira issues have been created.

Current progress: **56 of 78 stories Done**. See the [task index](../../tasks/README.md) for completion evidence. The task-tracking PowerPoint is an earlier planning snapshot; regenerate it separately when needed.

## Tracking conventions

Design reference: [interactive mock](../../mocks/index.html) · [mock walkthrough](../../mocks/README.md). See [Expected product experience](#expected-product-experience) for how these guide implementation. xSyncrAI skills use JSON for story records and this Markdown for delivery guidance.

- Issue IDs use `xSyncrAI-001` onward and remain stable. Dependencies use complete IDs.
- Types distinguish implementation tasks, user-facing stories, and design spikes. P0 means focus for the first supervised user demo, including its current prerequisites and relevant safety checks; P1 is remaining required core MVP work; P2 is stretch. Priority is delivery focus, not permission to skip security or acceptance requirements.
- Board states: To Do, In Progress, In Review, Done, Blocked. A completed story includes acceptance evidence and linked implementation/checks. A mock alone does not satisfy API/security stories.
- Phase 1 is foundations and secure intake. Phase 2 adds reconciliation, processing, and review. Phase 3 validates the complete MVP. The final release needs every core item, not Phase 1 alone.
- Proposed owner onboarding is email/password registration and one organization per owner, verified through Mailpit. Clients have no accounts and use request-scoped verification. This assumption awaits product confirmation in xSyncrAI-009.
- Local mail uses Mailpit and real randomly generated server codes. Tests use a controlled clock and captured inbox, never a fixed public code or a production bypass. Local services bind to loopback; no public email infrastructure or SMTP server development is required.

## Expected product experience

Use the [interactive mock](../../mocks/index.html) and its [walkthrough](../../mocks/README.md) when planning and reviewing delivery.

The mock is the source of truth for the expected final MVP 1 appearance, navigation, user interactions and user-visible functionality within the agreed MVP 1 scope.

Review the applicable mock screens and flows when grooming, proposing, implementing and reviewing each user-facing story. Record the relevant screen or flow in the story plan and acceptance evidence; completion requires the implemented experience to match it.

If the mock, story acceptance or maintained product/security specifications disagree, surface the discrepancy and agree an update before implementing the affected behavior. Do not silently omit a mock interaction or expand MVP scope.

Mock data, fixed sample outcomes, browser-only authentication, refresh resets and other documented simulation limits are prototype mechanics. Implement real persistence, authorization, validation and processing according to maintained specifications; the mock alone is not completion evidence.

## Scope totals

| Delivery group | Items | Done |
| --- | --- | --- |
| Phase 1 | 42 | 31 |
| Phase 2 | 31 | 25 |
| Phase 3 | 2 | 0 |
| After core | 3 | 0 |
| Total core | 74 | 55 |
| Total including stretch | 78 | 56 |

## Phase 1 — Foundations and Secure Intake

Status: planned delivery scope. Secure client uploads are a required Phase 1 feature, not stretch scope. This phase establishes the evidence intake boundary used by the later reconciliation workflow. It does not claim any backend or security control has already been implemented.

### Phase objective

An authenticated owner can collect synthetic evidence through direct upload or an external client request. A client verifies a short-lived code, submits only to their designated request, and receives a receipt. The owner sees a validated, traceable submission ready for reconciliation.

### Deliverables

| Deliverable | Phase 1 behavior | Acceptance evidence |
| --- | --- | --- |
| Service foundation | React/Material UI frontend, FastAPI application API, FastAPI/LangGraph service skeleton, PostgreSQL schemas/roles, and migrations | Local environment starts; health checks pass; service database permissions are isolated |
| Owner access | Proposed owner registration, email verification, login/recovery, and organization-scoped access | Unauthenticated and cross-organization actions fail |
| Internal intake | Owner uploads supported synthetic files to a batch | Accepted/rejected files and validation reasons are visible |
| Client upload requests | Owner binds an invitation to one client, email, organization, and intake batch | Owner can create, inspect, and revoke their own requests only |
| Expiring verification | Bound-email code delivery, code verification, attempt limits, and resend throttling | Wrong, expired, consumed, and superseded codes fail; resend does not reset attempts |
| Restricted upload session | Verified client can submit files to that request only | Session expiry, revocation, and request completion block further uploads; no case/account access |
| Validated file intake | Size/count/type checks, generated storage keys, quarantine, safe parsing boundary, and scanning | Invalid or unscanned files cannot become usable evidence |
| Submission receipt and owner inbox | One finalized submission per request with a receipt and client-labeled intake entry | Duplicate finalization returns the same result; owner can inspect file validation status |
| Audit and provenance | Record source/client/request identifiers, actor, timestamps, validation, and revocation/submission events | History is traceable without logging invitation secrets or codes |
| Reconciliation handoff | Owner explicitly starts processing only for validated evidence | Client upload alone neither starts reconciliation nor approves an exception |

### Security reference

Use the [accounts and secure-intake design](../architecture/xSyncrAI-Accounts-and-Intake.md) for control defaults, endpoints, owner policy decisions, and verification requirements. Do not maintain a second copy of numeric limits in this delivery plan.

### Implementation order within Phase 1

1. Define contracts, PostgreSQL migrations, service roles, owner identity, and organization boundaries.
2. Implement direct intake, staged file storage, validation/quarantine, and audit records.
3. Implement client-bound invitations, mail delivery adapter, code consumption, throttling, and scoped sessions.
4. Implement client file staging/finalization, owner inbox, revocation, and receipt views.
5. Verify abuse cases and the validated-evidence handoff using synthetic records.

Local development uses Mailpit to capture real server-generated verification and recovery messages. Tests use an injected clock to exercise expiry without sleeping. Codes are not hardcoded or returned by runtime debug endpoints. A hosted client flow requires actual controlled delivery and server security; displaying a demo code in the HTML mock does not satisfy the Phase 1 verification requirement.

### Live matching addition (November 20, 2026)

[071 engineer handoff](../../tasks/xSyncrAI-071.md) adds P0 live agentic matching to the owner CSV/EML demo: bounded model-chosen read-only evidence tools, cited unconfirmed suggestions/abstention, durable persistence and existing case inspection. It is scheduled before 069; present 071's real live acceptance evidence alongside the baseline 069 results. CSV extraction and reconciliation remain deterministic. No PDF/070/full review workspace dependency is added. Model and paid-test budget must be resolved before live testing; no live calls are authorized or claimed by this planning entry. Core totals include the new story; presentations remain older snapshots.

### Current acceptance gate (November 28, 2026)

[069](../../tasks/xSyncrAI-069.md) supersedes the historical CSV-only gate below: cover all delivered Done/In Review work plus user-confirmed completed 077, including supported PDF processing, matching assistance/replay, full review decisions/corrections/reruns/history, Evaluation capability and the refreshed experience. **064 remains independent, not a dependency or completion condition**; verify Evaluation with identified development reports without claiming genuine held-out metrics. Reuse 060/063 and existing acceptance tooling; preserve quick smoke, use isolated synthetic evidence and record build/coverage/cleanup evidence. New paid calls require separate bounded authorization. Finish E2E testing and fixes before the final pass and demo rehearsal. Full client intake and 065 full-MVP acceptance remain separate. Earlier dated scope/deferral statements describe their historical demo only.

### Next demo deadline focus (November 19, 2026)

Retain the original 15-task slice: **025, 026, 027, 054, 036, 057, 043, 044, 060, 046, 047, 048, 049, 045, 037**. Add **038 → 039 → 050 → 042 → 053** as Top demo focus, followed by **069** as the connected-owner-demo gate. See the [ordered list](../../tasks/README.md#next-demo-deadline-focus). Counts are not effort estimates; reserve integration/rehearsal capacity.

The owner-only 038 revision removes 033 from its prerequisites, includes protected origin proof and the browser Start analysis action, and rejects client-origin/mixed/unclassified inputs. Retain actual 027/036/008 interface compatibility. 036's November 19 technical prerequisite review passed; final acceptance remains In Review and does not alone block implementation. Do not infer user approval from implementation, archive or technical review. 033 remains Blocked on 028/032 and deferred outside this demo, not removed from core MVP. The active 038 plan supersedes its earlier client-intake apply gate.

Connected inputs are supported synthetic invoice/reference CSVs. Finalized PDFs with deferred extraction still block start; PDF extraction import is not supplied by the separate extraction CLI. 039/050 must adapt the immutable application snapshot into durable real 046–049 execution and import validated outcomes; skeleton output is insufficient. 069 verifies upload/finalization/browser start/real processing/results/overview plus original evidence, correction and recovery checks. Client intake, PDF extraction import, full review workspace, evaluation UI and held-out evaluation remain deferred. Clearance never authorizes payment.

### Demo-first delivery order (November 1, 2026)

Priority tags now follow this demo-first plan. Among unfinished stories, P1 is 014 (password recovery), 055/056 (client-facing screens), 059/064 (evaluation), and 061/065 (complete lifecycle/MVP acceptance); stretch 066–068 remain P2. Other unfinished stories are P0, including backend client intake as required full-MVP scope; the November 19 owner-only demo defers that branch. Completed stories retain their historical priority.

Within P0, follow the delivery groups: accounts 009–013 and shell/onboarding 051/052; fixture work 016–021 in parallel; owner intake 022–027 with 054; case/review APIs 036/037/040 with 057; workflow 043–049 in parallel as dependencies permit; then analysis integration 038/039/041/050 with 058 and overview 042/053. Deliver 028–033 before supporting client-origin analysis; owner-only 038 proceeds independently under the November 19 revision. Run 034/035/060/062/063 alongside their relevant slices. P0 does not mean all stories can start immediately. 015 and 052 remain P0 for their non-recovery work, but cannot be marked Done until deferred 014 is delivered; no acceptance or dependency has been removed.

Story IDs identify scope, not a required execution sequence. Password recovery (014) is deferred to the end of the backlog by owner request. It remains core scope with its existing acceptance and dependencies; its Phase 1 label describes the feature area, not its new delivery position. Do not advertise password recovery in an earlier demo.

015 and 052 still depend on 014 for full completion. Implement and verify registration, email verification, login/logout, session expiry and organization isolation early; keep their recovery checks/screens explicitly pending until 014 is delivered. Do not mark these stories, their dependent full acceptance tests, or the complete MVP Done from a partial demo.

For an early supervised user demo, deliver a thin connected flow: sign in, upload synthetic evidence as an owner, inspect a case and its evidence, run analysis, and review a discrepancy. Bring UI work forward alongside the corresponding APIs: 051/052 with accounts, 054 with owner intake, and 057/058 with case/review APIs. Exercise authorization, file safety and relevant integration checks as each slice lands. The initial 044 stub graph supports a connectivity walkthrough; a reconciliation demo needs the relevant extraction/matching/rules work in 046–050. Existing dependencies remain authoritative as revised on November 19: owner-only 038 excludes client-origin inputs and does not require 033. Durable processing and all evidence/authority checks remain required; full review UI is outside the current deadline slice.

This ordering is for a supervised local demonstration with synthetic data. Hosted access, the complete client-upload journey, recovery, evaluation and the full MVP acceptance gate retain their own delivery requirements.

### Completion gate

Phase 1 is complete when a synthetic client submission can reach the correct owner's intake inbox, invalid access and files fail safely, audit history exists, and only validated evidence can enter reconciliation through an owner action. Test concurrent verification/finalization, code replay, throttling, expired/revoked sessions, cross-client/organization access, and cleanup of abandoned files. No real confidential business data is permitted.

### Following phases and exclusions

The remaining MVP 1 milestones add deterministic reconciliation, durable workflow processing, extraction, reviewer decisions, grounded explanations, and evaluation. Use the [architecture implementation sequence](../architecture/SyncrAI-MVP1-Architecture.md#9-implementation-sequence) for those milestones. Grouping, scoped batch decisions, and CSV export remain stretch. A general client portal, client approval authority, enterprise SSO administration, payment execution, and policy learning are outside Phase 1.

The [HTML prototype](../../mocks/index.html) demonstrates the owner/client experience only. It does not implement this delivery gate.

## First implementation slice

xSyncrAI-001, xSyncrAI-002, and xSyncrAI-003 are complete. xSyncrAI-004 is complete with a verified diagnostic integration and user-confirmed local test. The next foundation candidate is xSyncrAI-005. Establish contracts/migrations/local runtime in 006–008, and settle account policy in 009. The automated connectivity story 060 also depends on the minimal graph in 044, which can run before the full pipeline. Plan capacity and assign owners before estimating dates.

## Story index

| ID | Summary | Epic | Phase | Type | Priority | Demo focus | Labels | Scope | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| xSyncrAI-001 | Scaffold the FastAPI application API | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-002 | Scaffold the bare-bones React UI | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-003 | Scaffold the FastAPI workflow service | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-004 | Connect the three applications | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-005 | Design the DDL and ownership model | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-006 | Create database migrations and service roles | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-007 | Assemble the local development environment | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-008 | Define shared HTTP contracts and errors | Service foundations | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-009 | Decide owner onboarding and session policy | Accounts and authorization | Phase 1 | Spike | P0 | — | — | Core | Done |
| xSyncrAI-010 | Implement owner registration and organization creation | Accounts and authorization | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-011 | Verify owner email through the local inbox | Accounts and authorization | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-012 | Implement owner login, logout, and sessions | Accounts and authorization | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-013 | Enforce organization and role authorization | Accounts and authorization | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-015 | Test the complete owner account lifecycle | Accounts and authorization | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-016 | Define the synthetic scenario and label contract | Synthetic data | Phase 1 | Spike | P0 | — | — | Core | Done |
| xSyncrAI-017 | Generate deterministic structured records | Synthetic data | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-018 | Generate invoice PDFs and supplier emails | Synthetic data | Phase 2 | Task | P0 | — | — | Core | Done |
| xSyncrAI-019 | Separate development and held-out labels | Synthetic data | Phase 2 | Task | P0 | — | — | Core | Done |
| xSyncrAI-020 | Generate repeated and adversarial exceptions | Synthetic data | Phase 2 | Task | P0 | — | — | Core | Done |
| xSyncrAI-021 | Provide seed, reset, and demo fixtures | Synthetic data | Phase 1 | Task | P0 | — | — | Core | Done |
| xSyncrAI-022 | Implement owner batches and file staging | Evidence intake API | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-023 | Validate and quarantine uploaded files | Evidence intake API | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-024 | Normalize structured records and source metadata | Evidence intake API | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-025 | Serve scoped evidence safely | Evidence intake API | Phase 1 | Story | P0 | Top #1 | — | Core | Done |
| xSyncrAI-026 | Record intake audit and field provenance | Evidence intake API | Phase 1 | Story | P0 | Top #2 | — | Core | Done |
| xSyncrAI-027 | Finalize intake and recover partial uploads | Evidence intake API | Phase 1 | Story | P0 | Top #3 | — | Core | Done |
| xSyncrAI-028 | Create owner-managed client upload requests | Secure client intake | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-029 | Deliver real generated codes to Mailpit | Secure client intake | Phase 1 | Story | P0 | — | — | Core | To Do |
| xSyncrAI-030 | Implement code verification, expiry, and throttling | Secure client intake | Phase 1 | Story | P0 | — | — | Core | To Do |
| xSyncrAI-031 | Issue restricted client upload sessions | Secure client intake | Phase 1 | Story | P0 | — | — | Core | To Do |
| xSyncrAI-032 | Implement client file upload and one-time submission | Secure client intake | Phase 1 | Story | P0 | — | — | Core | To Do |
| xSyncrAI-033 | Implement revocation and owner intake inbox | Secure client intake | Phase 1 | Story | P0 | — | — | Core | Blocked |
| xSyncrAI-034 | Test codes with controllable time and email capture | Secure client intake | Phase 1 | Task | P0 | — | — | Core | To Do |
| xSyncrAI-035 | Test client isolation and submission abuse | Secure client intake | Phase 1 | Task | P0 | — | — | Core | To Do |
| xSyncrAI-036 | Implement case list and detail APIs | Application API and decisions | Phase 2 | Story | P0 | Top #5 | — | Core | Done |
| xSyncrAI-037 | Implement validated corrections and evidence links | Application API and decisions | Phase 2 | Story | P0 | Stretch #15 | — | Core | Done |
| xSyncrAI-038 | Submit immutable analysis requests | Application API and decisions | Phase 2 | Story | P0 | Top #16 | — | Core | Done |
| xSyncrAI-039 | Implement sync dispatch and result import | Application API and decisions | Phase 2 | Story | P0 | Top #17 | — | Core | Done |
| xSyncrAI-040 | Implement scoped reviewer decisions | Application API and decisions | Phase 2 | Story | P0 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-02 | Core | In Review |
| xSyncrAI-041 | Implement reruns and case history APIs | Application API and decisions | Phase 2 | Story | P0 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-03 | Core | In Review |
| xSyncrAI-042 | Implement summary and evaluation read APIs | Application API and decisions | Phase 2 | Story | P0 | Top #19 | — | Core | Done |
| xSyncrAI-043 | Design the bounded LangGraph pipeline | Agentic workflow | Phase 1 | Spike | P0 | Top #7 | — | Core | Done |
| xSyncrAI-044 | Build a simple end-to-end graph | Agentic workflow | Phase 1 | Story | P0 | Top #8 | — | Core | Done |
| xSyncrAI-045 | Implement durable workflow jobs and leases | Agentic workflow | Phase 2 | Story | P0 | Stretch #14 | — | Core | Done |
| xSyncrAI-046 | Implement source-aware extraction and validation | Agentic workflow | Phase 2 | Story | P0 | Top #10 | — | Core | Done |
| xSyncrAI-047 | Implement exact-first matching and ambiguity handling | Agentic workflow | Phase 2 | Story | P0 | Top #11 | — | Core | Done |
| xSyncrAI-048 | Implement deterministic reconciliation rules | Agentic workflow | Phase 2 | Story | P0 | Top #12 | — | Core | Done |
| xSyncrAI-049 | Generate grounded explanations with a fallback | Agentic workflow | Phase 2 | Story | P0 | Top #13 | — | Core | Done |
| xSyncrAI-050 | Integrate workflow output and auto-clear policy | Agentic workflow | Phase 2 | Story | P0 | Top #18 | — | Core | Done |
| xSyncrAI-051 | Build the authenticated Material UI shell | React UI pages | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-052 | Build account and organization onboarding pages | React UI pages | Phase 1 | Story | P0 | — | — | Core | Done |
| xSyncrAI-053 | Build the overview page | React UI pages | Phase 2 | Story | P0 | Top #20 | — | Core | Done |
| xSyncrAI-054 | Build batches and evidence-library pages | React UI pages | Phase 1 | Story | P0 | Top #4 | — | Core | Done |
| xSyncrAI-055 | Build client-request management and inbox pages | React UI pages | Phase 1 | Story | P1 | — | — | Core | To Do |
| xSyncrAI-056 | Build the restricted client upload pages | React UI pages | Phase 1 | Story | P1 | — | — | Core | To Do |
| xSyncrAI-057 | Build the exception queue page | React UI pages | Phase 2 | Story | P0 | Top #6 | — | Core | Done |
| xSyncrAI-058 | Build the case review workspace | React UI pages | Phase 2 | Story | P0 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-08 | Core | In Review |
| xSyncrAI-059 | Build the evaluation page | React UI pages | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-10 | Core | In Review |
| xSyncrAI-060 | Automate the three-service connectivity smoke test | Integration and release verification | Phase 1 | Task | P0 | Top #9 | — | Core | Done |
| xSyncrAI-061 | Test account-to-client-intake end to end | Integration and release verification | Phase 1 | Task | P1 | — | — | Core | To Do |
| xSyncrAI-062 | Validate intake cleanup and file safety | Integration and release verification | Phase 1 | Task | P0 | — | — | Core | To Do |
| xSyncrAI-063 | Test workflow recovery and stale-result safety | Integration and release verification | Phase 2 | Task | P0 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-09 | Core | In Review |
| xSyncrAI-064 | Run held-out reconciliation and AI evaluation | Integration and release verification | Phase 3 | Task | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-11 | Core | In Progress |
| xSyncrAI-065 | Complete the local MVP acceptance demonstration | Integration and release verification | Phase 3 | Task | P1 | — | — | Core | To Do |
| xSyncrAI-066 | Export reconciliation results as CSV | Stretch scope | After core | Story | P2 | — | — | Stretch | To Do |
| xSyncrAI-067 | Suggest equivalent exception groups | Stretch scope | After core | Story | P2 | — | — | Stretch | To Do |
| xSyncrAI-068 | Apply scoped batch review decisions | Stretch scope | After core | Story | P2 | — | — | Stretch | To Do |
| xSyncrAI-014 | Implement local password recovery | Accounts and authorization | Phase 1 | Story | P1 | — | — | Core | Done |
| xSyncrAI-069 | Automate first-prototype acceptance verification | Integration and release verification | Phase 2 | Story | P1 | Gate #22 | next-deliverable, agentic-workflow-completion, next-deliverable-order-12 | Core | Done |
| xSyncrAI-070 | Add an optional Anthropic extraction provider | Agentic workflow | Phase 2 | Story | P2 | — | — | Stretch | Done |
| xSyncrAI-071 | Integrate live agentic matching into the owner workflow | Agentic workflow | Phase 2 | Story | P0 | Top #21 | — | Core | Done |
| xSyncrAI-072 | Integrate live OpenAI invoice-field extraction into the owner workflow | Agentic workflow | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-01 | Core | Done |
| xSyncrAI-073 | Apply the refreshed blue-slate and indigo application theme | React UI pages | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-04 | Core | Done |
| xSyncrAI-074 | Show durable batch progress with an animated stage carousel | Agentic workflow | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-05 | Core | Done |
| xSyncrAI-075 | Refresh review queue cards, row navigation and pending badges | React UI pages | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-06 | Core | Done |
| xSyncrAI-076 | Present reconciliation checks as prioritized outcome cards | React UI pages | Phase 2 | Story | P1 | — | next-deliverable, agentic-workflow-completion, next-deliverable-order-07 | Core | Done |
| xSyncrAI-077 | Align the review queue and case workspace with the mock | React UI pages | Phase 2 | Task | P1 | — | visual-parity, mock-alignment, review-experience | Core | In Progress |
| xSyncrAI-078 | Expand the animated processing pipeline with visual workload and outcomes | React UI pages | Phase 2 | Task | P1 | — | processing-experience, visual-pipeline, mock-alignment | Core | Done |

## Story acceptance and dependencies

### xSyncrAI-001 — Scaffold the FastAPI application API

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Service starts locally with configuration validation, health routes, a test, and an example environment file.

**Depends on:** None

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-002 — Scaffold the bare-bones React UI

Task · Phase 1 · Core · P0 · Done

**Acceptance:** React, TypeScript, Vite, and Material UI render a navigation shell with placeholder routes and no mock completion claims. We should also implement slices with the redux store.

**Depends on:** None

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-003 — Scaffold the FastAPI workflow service

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Separate service starts with health routes, versioned request/result models, and a worker entry point.

**Depends on:** None

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-004 — Connect the three applications

Task · Phase 1 · Core · P0 · Done

**Acceptance:** React calls the application API, which calls a workflow stub over HTTP and returns a correlated result to the UI.

**Depends on:** xSyncrAI-001, xSyncrAI-002, xSyncrAI-003

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-005 — Design the DDL and ownership model

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Reviewed ERD and initial PostgreSQL DDL cover owner/org access, evidence/cases, client requests/codes/sessions/submissions, jobs, and audit with constraints and decimal fields.

**Depends on:** None

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-006 — Create database migrations and service roles

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Alembic creates separate app/workflow schemas from empty PostgreSQL; roles cannot access the other service or evaluation labels.

**Depends on:** xSyncrAI-001, xSyncrAI-003, xSyncrAI-005

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-007 — Assemble the local development environment

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Compose starts APIs, UI, PostgreSQL, Mailpit, and scanning/file storage dependencies with persistent volumes and loopback-only host exposure. Preserve the current synchronous diagnostic; application sync-worker and durable workflow-worker activation belong to xSyncrAI-039 and xSyncrAI-045 respectively.

**Depends on:** xSyncrAI-001, xSyncrAI-002, xSyncrAI-003, xSyncrAI-006

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-008 — Define shared HTTP contracts and errors

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Versioned OpenAPI snapshots define IDs, decimal strings, auth errors, idempotency, timeouts, request correlation, and compatibility checks.

**Depends on:** xSyncrAI-004, xSyncrAI-005

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-009 — Decide owner onboarding and session policy

Spike · Phase 1 · Core · P0 · Done

**Acceptance:** Record whether owner self-registration or seeded accounts apply, email verification, account recovery, session transport, expiry, and local HTTPS settings.

**Depends on:** xSyncrAI-005, xSyncrAI-008

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-010 — Implement owner registration and organization creation

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Proposed email/password registration creates a user and one organization atomically, hashes passwords, rejects duplicates safely, and rolls back partial creation.

**Depends on:** xSyncrAI-006, xSyncrAI-009

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-011 — Verify owner email through the local inbox

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Single-use expiring verification messages reach Mailpit; wrong or replayed tokens fail and unverified owners cannot issue client requests.

**Depends on:** xSyncrAI-007, xSyncrAI-010

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-012 — Implement owner login, logout, and sessions

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Credentials establish a protected cookie session; logout/expiry revoke access; invalid logins are throttled and secrets never enter logs.

**Depends on:** xSyncrAI-010, xSyncrAI-011

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-013 — Enforce organization and role authorization

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Every owner record/file route enforces organization membership; upload-only clients cannot call owner or workflow endpoints.

**Depends on:** xSyncrAI-012, xSyncrAI-008

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-015 — Test the complete owner account lifecycle

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Register, verify, log in, recover, and log out across two synthetic organizations; cross-org access, expired sessions, and CSRF attempts fail.

**Depends on:** xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-013, xSyncrAI-014

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-016 — Define the synthetic scenario and label contract

Spike · Phase 1 · Core · P0 · Done

**Acceptance:** Document record schemas, supported layouts, expected outcomes, linked IDs, exception combinations, receipt-allocation rules, and split boundaries.

**Depends on:** xSyncrAI-005, xSyncrAI-008

**Owner:** Hao Huynh. **Estimate:** Unestimated.

### xSyncrAI-017 — Generate deterministic structured records

Task · Phase 1 · Core · P0 · Done

**Acceptance:** Seeded generator creates reproducible suppliers, POs, receipts, invoice lines, clean cases, and controlled exception cases using synthetic values only.

**Depends on:** xSyncrAI-016

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-018 — Generate invoice PDFs and supplier emails

Task · Phase 2 · Core · P0 · Done

**Acceptance:** Render supported synthetic invoice layouts and dated emails from structured fixtures with source locations and known extraction targets.

**Depends on:** xSyncrAI-017

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-019 — Separate development and held-out labels

Task · Phase 2 · Core · P0 · Done

**Acceptance:** Keep ground truth inaccessible to runtime roles; split related pricing events/scenario families to prevent development/evaluation leakage.

**Depends on:** xSyncrAI-006, xSyncrAI-016, xSyncrAI-017

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-020 — Generate repeated and adversarial exceptions

Task · Phase 2 · Core · P0 · Done

**Acceptance:** Include multiple blockers, partial/cumulative receipts, duplicate pairs, ambiguous identities, conflicting emails, and similar-but-ineligible groups.

**Depends on:** xSyncrAI-017, xSyncrAI-018, xSyncrAI-019

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-021 — Provide seed, reset, and demo fixtures

Task · Phase 1 · Core · P0 · Done

**Acceptance:** A repeatable local command creates two owners/orgs and synthetic intake data; reset operates only on the named development database.

**Depends on:** xSyncrAI-007, xSyncrAI-010, xSyncrAI-011, xSyncrAI-017, xSyncrAI-018

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-022 — Implement owner batches and file staging

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Authenticated owner creates a batch and stages supported files with generated keys, org ownership, and visible intake state.

**Depends on:** xSyncrAI-006, xSyncrAI-013, xSyncrAI-008

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-023 — Validate and quarantine uploaded files

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Enforce file/count/aggregate limits and detected types, scan before parsing/preview, reject unsafe content, and record reasons for failed files.

**Depends on:** xSyncrAI-022

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-024 — Normalize structured records and source metadata

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Supported CSV and saved-email adapters validate mappings and retain source IDs, row/field references, and available sender/date metadata.

**Depends on:** xSyncrAI-016, xSyncrAI-022, xSyncrAI-023

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-025 — Serve scoped evidence safely

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Only authorized owners may retrieve their evidence; unsafe files remain inaccessible, source types use safe response headers, and paths cannot be supplied by clients.

**Depends on:** xSyncrAI-013, xSyncrAI-023, xSyncrAI-024

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #1.

### xSyncrAI-026 — Record intake audit and field provenance

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Capture actor, client/request when relevant, source location, method, uncertainty, timestamps, and validation events without secrets.

**Depends on:** xSyncrAI-024, xSyncrAI-025

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #2.

### xSyncrAI-027 — Finalize intake and recover partial uploads

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Database finalization is idempotent, filesystem staging failures remain visible, abandoned files clean up, and only validated files can enter a ready batch.

**Depends on:** xSyncrAI-022, xSyncrAI-023, xSyncrAI-026

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #3.

### xSyncrAI-028 — Create owner-managed client upload requests

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Bind invitation to one client/email/org/batch, store secret digests and expiry, and let only its owner list or inspect the request.

**Depends on:** xSyncrAI-013, xSyncrAI-022, xSyncrAI-026

**Owner:** Hao Huynh. **Estimate:** Unestimated.

### xSyncrAI-029 — Deliver real generated codes to Mailpit

Story · Phase 1 · Core · P0 · To Do

**Acceptance:** Backend generates random 8-digit codes and sends via an email adapter to local Mailpit; no hardcoded code, public debug endpoint, plaintext database code, or production fallback.

**Depends on:** xSyncrAI-007, xSyncrAI-028

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-030 — Implement code verification, expiry, and throttling

Story · Phase 1 · Core · P0 · To Do

**Acceptance:** Atomically verify/consume codes with 10-minute validity, 24-hour invite expiry, five guesses across resends, resend cooldown, and recipient/IP limits.

**Depends on:** xSyncrAI-029

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-031 — Issue restricted client upload sessions

Story · Phase 1 · Core · P0 · To Do

**Acceptance:** Verified code creates upload-only access lasting at most 30 minutes and bounded by invite expiry; every call checks request/org scope and session validity.

**Depends on:** xSyncrAI-030

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-032 — Implement client file upload and one-time submission

Story · Phase 1 · Core · P0 · To Do

**Acceptance:** Client stages validated files for its request; finalization consumes request/sessions transactionally and retry returns the same receipt.

**Depends on:** xSyncrAI-023, xSyncrAI-027, xSyncrAI-031

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-033 — Implement revocation and owner intake inbox

Story · Phase 1 · Core · P0 · Blocked

**Acceptance:** Owner revokes pending access and inspects client-labeled submissions; closed/revoked access blocks in-flight finalization; owner explicitly starts validated intake.

**Depends on:** xSyncrAI-028, xSyncrAI-032

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-034 — Test codes with controllable time and email capture

Task · Phase 1 · Core · P0 · To Do

**Acceptance:** Mailpit capture and a test-only injected clock verify expiry/replay/resend boundaries without waiting; no test code shortcut exists in runtime APIs.

**Depends on:** xSyncrAI-029, xSyncrAI-030, xSyncrAI-031

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-035 — Test client isolation and submission abuse

Task · Phase 1 · Core · P0 · To Do

**Acceptance:** Wrong/used/expired codes, races, cross-client/org access, oversize/spoofed files, revoked sessions, and duplicate finalization fail safely.

**Depends on:** xSyncrAI-032, xSyncrAI-033, xSyncrAI-034

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-036 — Implement case list and detail APIs

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Org-scoped paginated cases expose status/type/supplier filters, source links, check results, revision, and history through versioned contracts.

**Depends on:** xSyncrAI-008, xSyncrAI-013, xSyncrAI-024, xSyncrAI-026

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #5.

### xSyncrAI-037 — Implement validated corrections and evidence links

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Owner corrects fields/links with expected version, records provenance/history, and marks old analysis stale; ambiguous links remain unresolved.

**Depends on:** xSyncrAI-025, xSyncrAI-036

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Stretch · suggested order #15.

### xSyncrAI-038 — Submit immutable analysis requests

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Owner start on a provably owner-uploaded, finalized batch with supported completed normalization atomically publishes initial cases, immutable case/pack/rule/batch snapshots and pending dispatch state; retries reuse one idempotent request. Reject client-origin, mixed or unclassified provenance, unsafe/unsupported/deferred inputs and foreign access without partial publication. Include the owner batch-page Start analysis control and real readiness/pending/error feedback. CSV invoice/reference inputs are the connected-demo baseline; PDF extraction import and client intake are deferred.

**Depends on:** xSyncrAI-027, xSyncrAI-036, xSyncrAI-008

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #16.

### xSyncrAI-039 — Implement sync dispatch and result import

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Sync worker retries submissions, polls workflow results, validates contract/revision, imports once, and cannot overwrite newer evidence or decisions. Explicitly map and validate immutable application snapshots against a versioned supported durable workflow contract; do not send them blindly to the diagnostic/skeleton endpoint. Expose real pending/running/failed/completed state for the owner demo; business outcome authority remains in 050.

**Depends on:** xSyncrAI-038, xSyncrAI-044, xSyncrAI-045

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #17.

### xSyncrAI-040 — Implement scoped reviewer decisions

Story · Phase 2 · Core · P0 · In Review

**Acceptance:** Resolve/reject/request-more records rationale, actor, issue scope, status, and history in one transaction; unresolved blockers and stale versions prevent closure.

**Depends on:** xSyncrAI-036, xSyncrAI-037

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-02.

### xSyncrAI-041 — Implement reruns and case history APIs

Story · Phase 2 · Core · P0 · In Review

**Acceptance:** New evidence/corrections create a new revision/run; affected resolutions require renewed review; prior values, decisions, and runs remain inspectable.

**Depends on:** xSyncrAI-037, xSyncrAI-038, xSyncrAI-039, xSyncrAI-040

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-03.

### xSyncrAI-042 — Implement summary and evaluation read APIs

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Return batch/outcome counts separately from authorized ground-truth metrics, with denominators, dataset versions, and unsupported measures marked unavailable.

**Depends on:** xSyncrAI-019, xSyncrAI-036, xSyncrAI-039

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #19.

### xSyncrAI-043 — Design the bounded LangGraph pipeline

Spike · Phase 1 · Core · P0 · Done

**Acceptance:** Define node state/contracts, deterministic versus AI roles, review branches, provider boundary, provenance, retry policy, and no approval/payment tools.

**Depends on:** xSyncrAI-003, xSyncrAI-008, xSyncrAI-016

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #7.

### xSyncrAI-044 — Build a simple end-to-end graph

Story · Phase 1 · Core · P0 · Done

**Acceptance:** One validated sample passes through a minimal graph using deterministic/model stubs and returns schema-valid results without model credentials.

**Depends on:** xSyncrAI-003, xSyncrAI-008, xSyncrAI-043

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #8.

### xSyncrAI-045 — Implement durable workflow jobs and leases

Story · Phase 2 · Core · P0 · Done

**Acceptance:** PostgreSQL queue claims short transactions, renews/fences leases, bounds retries, exposes terminal failures, and commits before network/model work.

**Depends on:** xSyncrAI-006, xSyncrAI-044

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Stretch · suggested order #14.

### xSyncrAI-046 — Implement source-aware extraction and validation

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Parse supported documents into validated fields with citations and corrections; invalid/uncertain required values block auto-clearance.

**Depends on:** xSyncrAI-018, xSyncrAI-024, xSyncrAI-025, xSyncrAI-043, xSyncrAI-044

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #10.

### xSyncrAI-047 — Implement exact-first matching and ambiguity handling

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Match supplier/PO/receipt IDs deterministically; AI may suggest ambiguous links with evidence, but unresolved identity remains review-required.

**Depends on:** xSyncrAI-017, xSyncrAI-024, xSyncrAI-043, xSyncrAI-046

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #11.

### xSyncrAI-048 — Implement deterministic reconciliation rules

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Versioned decimal-based price/quantity/arithmetic/evidence/duplicate rules pass fixture tests including cumulative receipts and unsupported checks.

**Depends on:** xSyncrAI-016, xSyncrAI-017, xSyncrAI-020, xSyncrAI-047

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #12.

### xSyncrAI-049 — Generate grounded explanations with a fallback

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Cite supplied evidence/checks, identify uncertainty, reject unsupported references, and retain check-based summaries when model calls fail.

**Depends on:** xSyncrAI-046, xSyncrAI-047, xSyncrAI-048

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #13.

### xSyncrAI-050 — Integrate workflow output and auto-clear policy

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Final result includes pack/rule/model/prompt versions; only current validated inputs and all required passing checks permit auto-clearance; no payment authority. Connect the durable worker to the delivered 046–049 business pipeline and validate its application result mapping; skeleton/stub output cannot establish reconciliation outcomes.

**Depends on:** xSyncrAI-039, xSyncrAI-045, xSyncrAI-048, xSyncrAI-049

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #18.

### xSyncrAI-051 — Build the authenticated Material UI shell

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Working routes, current account context, responsive navigation, session expiry handling, loading/error/empty states, and consistent theme replace bare placeholders.

**Depends on:** xSyncrAI-002, xSyncrAI-008, xSyncrAI-012

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-052 — Build account and organization onboarding pages

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Register, verify email, login, logout, and password-recovery pages connect to real local APIs with accessible validation and no embedded secrets. Story 011 delivers API/email only; 052 retains the verification landing page, fragment removal, explicit CSRF-protected confirmation, initial send/resend interactions, and accessible success/error states.

**Depends on:** xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-014, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-053 — Build the overview page

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Show counts and amounts from the API with clear denominators and links to matching case filters; avoid fabricated performance claims.

**Depends on:** xSyncrAI-042, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #20.

### xSyncrAI-054 — Build batches and evidence-library pages

Story · Phase 1 · Core · P0 · Done

**Acceptance:** Owner uploads supported files, sees validation/progress/errors, browses batch files, and opens only authorized safe evidence.

**Depends on:** xSyncrAI-022, xSyncrAI-023, xSyncrAI-025, xSyncrAI-027, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #4.

### xSyncrAI-055 — Build client-request management and inbox pages

Story · Phase 1 · Core · P1 · To Do

**Acceptance:** Owner creates a bound request, shares its local link, sees expiry/status/submission metadata, and revokes access through the API.

**Depends on:** xSyncrAI-028, xSyncrAI-033, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-056 — Build the restricted client upload pages

Story · Phase 1 · Core · P1 · To Do

**Acceptance:** Client opens link, requests and verifies a code, uploads files, and gets a receipt; expired/revoked/error states never expose owner navigation or records.

**Depends on:** xSyncrAI-030, xSyncrAI-031, xSyncrAI-032, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-057 — Build the exception queue page

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Community Data Grid uses API search/filter/pagination and explicit statuses; opening a case preserves useful queue context.

**Depends on:** xSyncrAI-036, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #6.

### xSyncrAI-058 — Build the case review workspace

Story · Phase 2 · Core · P0 · In Review

**Acceptance:** Linked evidence, citations, comparisons, corrections, reruns, scoped decisions, rationale, and audit history connect to APIs with stale-data handling. Reuse the refreshed reconciliation-check presentation delivered under xSyncrAI-076; 058 retains ownership of the complete decision/correction/rerun workspace.

**Depends on:** xSyncrAI-025, xSyncrAI-037, xSyncrAI-040, xSyncrAI-041, xSyncrAI-049, xSyncrAI-057

**Owner:** Hao Huynh. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-08.

### xSyncrAI-059 — Build the evaluation page

Story · Phase 2 · Core · P1 · In Review

**Acceptance:** Display real held-out metrics/counts with dataset and sample sizes; distinguish unmeasured metrics from zero values and show failure breakdowns.

**Depends on:** xSyncrAI-019, xSyncrAI-042, xSyncrAI-051

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-10.

### xSyncrAI-060 — Automate the three-service connectivity smoke test

Task · Phase 1 · Core · P0 · Done

**Acceptance:** One local command checks React request through application API to workflow stub and back, plus database readiness, migrations, and dependency failures.

**Depends on:** xSyncrAI-004, xSyncrAI-006, xSyncrAI-007, xSyncrAI-008, xSyncrAI-044

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #9.

### xSyncrAI-061 — Test account-to-client-intake end to end

Task · Phase 1 · Core · P1 · To Do

**Acceptance:** Browser test registers/verifies an owner, creates request, obtains Mailpit code, submits client files, sees owner inbox, and rejects unauthorized access.

**Depends on:** xSyncrAI-015, xSyncrAI-027, xSyncrAI-035, xSyncrAI-052, xSyncrAI-054, xSyncrAI-055, xSyncrAI-056

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-062 — Validate intake cleanup and file safety

Task · Phase 1 · Core · P0 · To Do

**Acceptance:** Test scan failures, interrupted writes, abandoned staging, invalid types, aggregate quotas, and owner-only handoff with isolated audit history.

**Depends on:** xSyncrAI-023, xSyncrAI-025, xSyncrAI-027, xSyncrAI-032, xSyncrAI-033

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-063 — Test workflow recovery and stale-result safety

Task · Phase 2 · Core · P0 · In Review

**Acceptance:** Restart workers/APIs, retry requests and imports, expire leases, edit a running case, and verify no lost requests or duplicate/stale business outcomes.

**Depends on:** xSyncrAI-039, xSyncrAI-041, xSyncrAI-045, xSyncrAI-050

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-09.

### xSyncrAI-064 — Run held-out reconciliation and AI evaluation

Task · Phase 3 · Core · P1 · In Progress

**Acceptance:** Measure field/matching correctness, exception precision/recall, unsafe auto-clear counts, provenance, latency, retries, and failure isolation on sealed synthetic scenarios.

**Depends on:** xSyncrAI-019, xSyncrAI-020, xSyncrAI-042, xSyncrAI-046, xSyncrAI-047, xSyncrAI-048, xSyncrAI-049, xSyncrAI-050, xSyncrAI-059

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-11.

### xSyncrAI-065 — Complete the local MVP acceptance demonstration

Task · Phase 3 · Core · P1 · To Do

**Acceptance:** Repeat documented owner/client intake, clean auto-clear, exception review/correction, and recovery scenarios; no unresolved core blockers or false production claims.

**Depends on:** xSyncrAI-021, xSyncrAI-053, xSyncrAI-058, xSyncrAI-060, xSyncrAI-061, xSyncrAI-062, xSyncrAI-063, xSyncrAI-064

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-066 — Export reconciliation results as CSV

Story · After core · Stretch · P2 · To Do

**Acceptance:** Owner exports only authorized case outcomes and decisions with safe cell encoding and matching workspace counts.

**Depends on:** xSyncrAI-042, xSyncrAI-065

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-067 — Suggest equivalent exception groups

Story · After core · Stretch · P2 · To Do

**Acceptance:** One explicit scenario groups cases by shared validated cause/evidence while excluding different dates/items or additional blockers.

**Depends on:** xSyncrAI-020, xSyncrAI-048, xSyncrAI-049, xSyncrAI-065

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-068 — Apply scoped batch review decisions

Story · After core · Stretch · P2 · To Do

**Acceptance:** Reviewer inspects/removes members and resolves only the shared issue; submit-time membership/version checks preserve per-case histories.

**Depends on:** xSyncrAI-040, xSyncrAI-058, xSyncrAI-067

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-014 — Implement local password recovery

Story · Phase 1 · Core · P1 · Done

**Acceptance:** Mailpit receives an expiring single-use reset link; generic responses resist enumeration, reset invalidates old sessions, and attempts are limited.

**Depends on:** xSyncrAI-011, xSyncrAI-012

**Owner:** Unassigned. **Estimate:** Unestimated.

### xSyncrAI-069 — Automate first-prototype acceptance verification

Story · Phase 2 · Core · P1 · Done

**Acceptance:** One documented local command verifies the current delivered owner application end to end against isolated real services and synthetic evidence, with a story-to-scenario coverage matrix for all Done/In Review work and user-confirmed completed 077. Cover browser account onboarding, Mailpit verification/recovery, sessions and tenant/role denial; supported CSV/EML and text-layer PDF intake, validation/quarantine, normalization/extraction, finalization, source retrieval and provenance; browser Start analysis, persisted cases, durable real 046–049 processing, idempotent import and 050 outcome authority; 071 matching assistance and 072 integrated PDF extraction with cited results, abstention, disabled/error states and recorded-provider replay; overview counts/filter links, evidence navigation, durable 074 progress/reload recovery, and delivered 073/075/076/077 presentation/navigation. Exercise full 058 correction/link editing, staleness, explicit reruns, scoped resolve/reject/request-information, immutable receipts/history, uncertain retry and Save & next, including read-only/foreign-user denial. Verify 059 Evaluation publication/read/UI persistence and honest unavailable, unmeasured and zero states using clearly identified development reports; 064 genuine held-out execution/metrics is independent, not a dependency or completion condition. Retain original workflow extraction/citations/matching/rules/explanations/fallback, evidence/audit and correction checks; reuse 063 recovery/race coverage and 060 lifecycle while preserving the quick smoke command. Include completed 028 owner upload-request API authorization/digest/expiry coverage and standalone optional 070 provider regression without claiming a connected client or Anthropic browser flow. Test unsupported/unsafe evidence, origin denial, retries, worker/API interruption, stale-result rejection and isolated cleanup. Report source/build/schema identity, per-stage results, coverage, platform limits and owned-resource cleanup; fail nonzero on unexpected assertion or cleanup failure. Default to deterministic/offline recorded provider checks and link existing 071/072 live evidence; new paid calls need separately bounded authorization. No fabricated outcomes or runtime answer labels; clearance never authorizes payment. Client-intake completion, 061/062 full client checks, stretch features and 065 full-MVP demonstration remain outside this owner-application gate. E2E failures are fixed and rerun before the separate final pass and demo rehearsal.

**Depends on:** xSyncrAI-001, xSyncrAI-002, xSyncrAI-003, xSyncrAI-004, xSyncrAI-005, xSyncrAI-006, xSyncrAI-007, xSyncrAI-008, xSyncrAI-009, xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-013, xSyncrAI-014, xSyncrAI-015, xSyncrAI-016, xSyncrAI-017, xSyncrAI-018, xSyncrAI-019, xSyncrAI-020, xSyncrAI-021, xSyncrAI-022, xSyncrAI-023, xSyncrAI-024, xSyncrAI-025, xSyncrAI-026, xSyncrAI-027, xSyncrAI-028, xSyncrAI-036, xSyncrAI-037, xSyncrAI-038, xSyncrAI-039, xSyncrAI-040, xSyncrAI-041, xSyncrAI-042, xSyncrAI-043, xSyncrAI-044, xSyncrAI-045, xSyncrAI-046, xSyncrAI-047, xSyncrAI-048, xSyncrAI-049, xSyncrAI-050, xSyncrAI-051, xSyncrAI-052, xSyncrAI-053, xSyncrAI-054, xSyncrAI-057, xSyncrAI-058, xSyncrAI-059, xSyncrAI-060, xSyncrAI-063, xSyncrAI-070, xSyncrAI-071, xSyncrAI-072, xSyncrAI-073, xSyncrAI-074, xSyncrAI-075, xSyncrAI-076, xSyncrAI-077

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Gate · suggested order #22.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-12.

### xSyncrAI-070 — Add an optional Anthropic extraction provider

Story · Phase 2 · Stretch · P2 · Done

**Acceptance:** Anthropic PDF field interpretation runs only when explicitly selected (OpenAI stays the default real provider) with a server-side key and allowlisted model, inside 046's existing pipeline: parsed text regions in, region spans out, the existing prompt content, local citations and proposal verification, and an extraction-v1 result attributed to Anthropic that 047/048 replay accepts and 049 is unaffected by. Recorded request settings use no tools, SDK retries or provider fallbacks; the provider-facing schema transformation is recorded while the local field cap stays enforced; a documented input estimate refuses before dispatch and fails closed on excess reported usage without being claimed as a token or spending guarantee. Offline tests cover request shape and credential isolation, parity, failure and retry mapping, configuration, attribution and downstream replay. Provider schema acceptance and live quality need a separately approved live run with explicit request, retry and spend limits; no held-out or production claim.

**Depends on:** xSyncrAI-046, xSyncrAI-047, xSyncrAI-048, xSyncrAI-049

**Owner:** Hao Huynh. **Estimate:** Unestimated.

### xSyncrAI-071 — Integrate live agentic matching into the owner workflow

Story · Phase 2 · Core · P0 · Done

**Acceptance:** Explicit opt-in OpenAI matching investigation runs in the durable owner CSV/EML pipeline after exact matching, chooses bounded read-only snapshot evidence tools, and returns independently validated cited suggestions or abstention. Preserve confirmed links, full candidate sets, deterministic checks and application clearance authority. Persist versioned recommendation/model/tool/usage metadata and show uncertainty plus honest live/failure/fallback state in existing case inspection. Enforce shared call/time/spend/lease limits and replay recorded outputs without repeated model calls. Offline adversarial/recovery tests and an authorized bounded real browser-to-provider-to-persisted-result smoke test with ambiguity, abstention, exact-match control and outage evidence pass. PDF extraction, 070, full review UI and automatic approval are excluded. See tasks/xSyncrAI-071.md for engineer handoff, decisions and acceptance detail.

**Depends on:** xSyncrAI-047, xSyncrAI-045, xSyncrAI-039, xSyncrAI-050, xSyncrAI-057

**Owner:** Unassigned. **Estimate:** Unestimated.

**Demo focus:** Top · suggested order #21.

### xSyncrAI-072 — Integrate live OpenAI invoice-field extraction into the owner workflow

Story · Phase 2 · Core · P1 · Done

**Acceptance:** Reuse 046 to extract invoice header and line fields from supported text-layer PDF evidence through explicit live OpenAI mode in the authorized durable owner workflow. Define PDF readiness and case publication before enabling Start analysis; retain scanned, immutable authorized evidence, independently validated exact citations, corrections and uncertain/missing-field blockers. Persist versioned extraction/model/usage metadata and show extracted values, provenance and honest live/failure state in existing case inspection. Preserve deterministic CSV extraction, matching, reconciliation and application outcome authority. Enforce bounded calls/time/spend, credential/parser isolation, lease fencing, idempotent import and recorded-output replay without repeated provider calls. Pass offline boundary/recovery tests and a separately authorized bounded real browser-to-provider-to-persisted-result smoke with supported, missing-field and outage cases. OCR, scanned PDFs, Anthropic/070, general email interpretation and matching assistance/071 are excluded. See tasks/xSyncrAI-072.md for scope and planning questions.

**Depends on:** xSyncrAI-046, xSyncrAI-023, xSyncrAI-025, xSyncrAI-027, xSyncrAI-037, xSyncrAI-038, xSyncrAI-039, xSyncrAI-045, xSyncrAI-050, xSyncrAI-057

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-01.

### xSyncrAI-073 — Apply the refreshed blue-slate and indigo application theme

Story · Phase 2 · Core · P1 · Done

**Acceptance:** Apply the final mocks/index.html palette through shared React/Material UI theme tokens: light blue-slate canvas, consistent white content surfaces, cool panel headers and subtle shadows, indigo primary actions/accent text/focus states, and navy navigation. Cover account, overview, intake, queue, case, evaluation and modal surfaces as delivered; reusable tokens govern remaining pages. Match the processing dialog palette and retain distinct semantic warning/success/error states, white evidence paper, and stage-specific icon colors. Remove superseded ivory/dark-slate/terracotta styling; preserve readable text, visible focus, responsive layouts and accessible contrast. Verify representative desktop/narrow screens and component states, especially explanation text, dialogs, selected/disabled controls and evidence tables; record screenshots and relevant regression checks.

**Depends on:** xSyncrAI-051, xSyncrAI-052

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-04.

### xSyncrAI-074 — Show durable batch progress with an animated stage carousel

Story · Phase 2 · Core · P1 · Done

**Acceptance:** Connect authorized batch/run progress to a nonblocking processing dialog and reopenable workspace banner using real application/workflow telemetry. Show validation/readiness, extraction, matching, reconciliation and outcome preparation with distinct icons/colors; center and enlarge the active stage with neighboring stages subdued, smooth approximately 1.4-second sliding/scaling/fading, floating shadows, and a concise current-stage explanation rather than a duplicate stage checklist. Stage names must map to actual lifecycle events, including intake work completed before analysis; concurrent files may occupy different stages. Expose honest per-stage/file counts where available, explicit queued/running/completed/partial-failure/stalled-or-unavailable states, and a last-update indication; never simulate worker progress, invent percentages/ETAs, or claim every file passed. Preserve org authorization, durable run identity, reconnection after reload, bounded polling or events, idempotent results and failure recovery. Closing the dialog or browsing does not stop the job. Respect reduced motion and keyboard/screen-reader access; avoid distracting repeated announcements. Mock Previous/Next, Auto-play and 3.6-second timers are design-only and never control or fake production work. Verify large synthetic batches, intermediate events, failures, disconnect/reconnect, stale responses, final totals and background browsing without paid model calls unless separately authorized.

**Depends on:** xSyncrAI-038, xSyncrAI-039, xSyncrAI-045, xSyncrAI-050, xSyncrAI-054, xSyncrAI-073

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-05.

### xSyncrAI-075 — Refresh review queue cards, row navigation and pending badges

Story · Phase 2 · Core · P1 · Done

**Acceptance:** Match the refreshed invoice queue: remove repeated table status tabs and use keyboard-accessible summary cards as API-backed table filters. Invoices processed selects all; Auto-cleared selects cleared cases; Review required and Amount under review select the same pending cohort including awaiting information and highlight together. Preserve invoice-value versus discrepancy semantics and honest unavailable aggregates. Show selected/pressed states and the effective filter in the table heading; card changes reset search/exception filters and pagination intentionally, and returning from a case preserves queue context. Support scalable server search/filter/pagination with accurate scoped counts, not just filtering the current page. Remove the arrow column; clicking a noninteractive row area opens its case, with a native keyboard-accessible supplier action and no duplicate activation or interference with text selection/embedded controls. Add alternating row surfaces, pronounced mint hover/focus and teal edge highlights, rounded amber Review required badges with a visible 2.4-second halo/dot pulse, and a separate static awaiting-information badge. Completed states do not pulse; reduced motion disables animation. Verify card/table/overview consistency, all and pending cohorts, pagination, navigation, keyboard, contrast, reduced motion and desktop/narrow layouts.

**Depends on:** xSyncrAI-036, xSyncrAI-042, xSyncrAI-053, xSyncrAI-057, xSyncrAI-073

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-06.

### xSyncrAI-076 — Present reconciliation checks as prioritized outcome cards

Story · Phase 2 · Core · P1 · Done

**Acceptance:** Replace the case reconciliation check list with compact outcome cards matching the refreshed mock: pass/review/not-evaluated/human-resolved icons and text badges, semantic colored accents, readable comparison detail, and a summary of passed checks over the applicable reported check cohort. Show review-needed items first, then not-evaluated, human-resolved and passed checks. Human resolutions must not increase deterministic pass counts; unknown/pending/unsupported checks must never be presented as passed, and unavailable denominators stay explicit. Render versioned current API results and preserve citations/provenance, explanation readability, stale-analysis indications and links/history already supported. Backend outcomes remain authoritative; never infer real check results from the mock exception type or fixed seven-check sample. Retain clear distinction between reconciliation clearance and payment authority. Verify mixed states, missing results, stale runs, human resolutions, long content, keyboard/screen-reader access, contrast and responsive layouts. Coordinate with 058 so presentation is reused by the full review workspace without duplicating decision/correction/rerun behavior.

**Depends on:** xSyncrAI-036, xSyncrAI-049, xSyncrAI-057, xSyncrAI-073

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** next-deliverable, agentic-workflow-completion, next-deliverable-order-07.

### xSyncrAI-077 — Align the review queue and case workspace with the mock

Task · Phase 2 · Core · P1 · In Progress

**Acceptance:** Close the review-experience visual and interaction gaps against the final effective mocks/index.html styles and mocks/README.md. Maintain a complete gap matrix covering shared shell, heading hierarchy, compact icon summary cards, supplier/avatar/invoice grouping, the missing reconciliation-result column, row density, compact filters, supporting sidebar, processing context, batch strip, and case header/metadata/comparison/source/explanation/check/decision/history composition. Preserve live server search/filter/count/pagination, exact amounts and unknowns, owner-only version-bound mutations, retry receipts, provenance, stale analysis, keyboard focus and reduced motion. Derive every result, suggestion, batch context and source from authorized APIs; add reviewed bounded projections where needed instead of hardcoding mock claims or loading every detail. Coordinate presentation with 058 without dropping or duplicating its correction/rerun/decision/history responsibilities. Before Done, account for every gap and mock interaction with implemented evidence or explicit approved disposition and linked owning work; unresolved visual gaps cannot be waived by passing functional tests. Record a pinned reference revision, comparable synthetic data, matched desktop and 390px captures, side-by-side visual review of all affected screens/states, functional/accessibility regressions, independent review and retained-environment version identity. Do not claim full 058 completion or reproduce mock-only data, authority, provider claims or automatic clearance. Detailed task brief: tasks/xSyncrAI-077.md.

**Depends on:** xSyncrAI-057, xSyncrAI-073, xSyncrAI-075, xSyncrAI-076

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** visual-parity, mock-alignment, review-experience.

### xSyncrAI-078 — Expand the animated processing pipeline with visual workload and outcomes

Task · Phase 2 · Core · P1 · Done

**Acceptance:** Implement the user-approved expanded processing mock with five stage-specific illustrations, a live-status header independent of the ordered carousel recap, queued/running/completed/failed request tiles and distribution strip, separate accepted/awaiting-outcome totals, concurrent stage badges, compact batch activity, expandable real request activity, and a distinct completion summary with early/final View cases navigation. Use only authorized organization/batch/submission-scoped telemetry; unique files, requests and repeated registry-member work remain separate, unknown totals remain unknown, and decorative scenes never claim extracted fields, matches, check passes or clearance. Small batches use bounded representative request tiles; large batches use aggregate segments without percentages, ETAs or simulated advancement. Distinguish stage-detail unavailability with fresh execution totals from full observation loss, stale totals, stalls and processing failures; pause activity motion unless the displayed stage is observed running. Investigate the recorded intermittent missing-stage symptoms with sanitized fixtures and preserve fencing, revision guards, recovery, bounded polling and existing stage dwell. Supply an authoritative submission-scoped accepted-run outcome breakdown rather than borrowing current batch totals; historical/invalid/superseded results and human review stay distinct. Preserve nonblocking browsing, reload discovery, multi-submission identity, permissions, reduced motion, motion pause, keyboard focus, readable status announcements and desktop/390px usability. Keep scenario selectors, autoplay, previous/next, replay, feature switches, fixed sample counts and sample-case creation in the mock only. Verify all nine mock scenarios plus legacy data, zero/unknown totals, all-failed, stale/out-of-order responses, reruns and organization/session changes with offline synthetic tests and matched visual review before Done. Detailed scope, references and planning handoff: tasks/xSyncrAI-078.md.

**Depends on:** xSyncrAI-042, xSyncrAI-073, xSyncrAI-074

**Owner:** Unassigned. **Estimate:** Unestimated.

**Labels:** processing-experience, visual-pipeline, mock-alignment.

## Common definition of done

Implementation connects to the real local API/data boundary instead of browser-only mock state. Required schema migrations and contract docs accompany changes. Relevant failure/security cases pass. Synthetic data stays separate from sealed labels; secrets never enter logs or the repository. Evidence of completion links to the responsible repository/commit and verification results. Work cannot silently broaden client permissions or policy authority.

## Local-first delivery decisions

Mailpit captures email for verification and recovery in local Compose. The backend generates and validates codes exactly as it would with a real delivery provider. Tests can control time through dependency injection only. Use a same-origin local gateway and locally trusted HTTPS for secure-cookie flows, with explicit development configuration; never expose insecure defaults to external clients. A hosted demonstration, external email provider/domain, and production access review are separate follow-up scope.

Owner registration is app account creation, not a legal account-opening or payment workflow. Enterprise SSO, team invitations, billing, and general client accounts remain out of scope. Choose maintained auth/password tooling and record the decision in 009 before coding it. Review delivery scope if onboarding assumptions change.

## References

[Phase 1](xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake), [architecture](../architecture/SyncrAI-MVP1-Architecture.md), [feature scope](../product/SyncrAI-MVP1-Features.md), [client intake](../architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake), [canonical roadmap](../product/SyncrAI_Product_Context_and_Roadmap.md).

Local email implementation reference: [Mailpit Docker setup](https://mailpit.axllent.org/docs/install/docker/). Password-hashing background: [FastAPI security guidance](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/). The proposed cookie/session policy is a project design decision, not a claim that FastAPI supplies an account system automatically.
