# xSyncrAI — MVP 1 POC Architecture and Implementation Plan

Status: proposed MVP 1 implementation architecture, aligned with the [canonical Product Context and Roadmap](../product/SyncrAI_Product_Context_and_Roadmap.md) and and [feature scope](../product/SyncrAI-MVP1-Features.md). The three independent scaffolds now exist locally in `backend/`, `frontend/`, and `agentic-workflow/`; see the [task index](../../tasks/README.md) for verification. A synchronous diagnostic round trip now connects the three local services ([xSyncrAI-004](../../tasks/xSyncrAI-004.md)); PostgreSQL, accounts, intake, durable integration, and business analysis remain planned. The repository split below is a target, not the current checkout structure. FastAPI for both Python APIs and PostgreSQL for persistence are the selected stack direction as of October 25, 2026. Supporting library and deployment choices below remain proposals.

## 1. Recommended architecture

Use three repositories: a React frontend using Material UI, a Python/FastAPI application API, and a Python/FastAPI workflow service using LangGraph. PostgreSQL stores business records and durable processing jobs. The application API calls the workflow service over internal HTTP; the browser communicates only with the application API.

The two FastAPI applications have different responsibilities: the application API manages the product and reviewer actions; the workflow service manages automated analysis. Together with React, they form the full-stack system.

| Component | Proposed technology | Responsibility |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite, Material UI | Uploads, review queue, evidence workspace, decisions, evaluation views |
| Application API | Python, FastAPI, Pydantic, SQLAlchemy, psycopg | Business records, file access, validation, decisions, workflow submission, result acceptance |
| Workflow API | Python, FastAPI, Pydantic, SQLAlchemy, psycopg | Accept analysis requests and expose job status/results |
| Workflow worker | Python, LangGraph; same repository/image as workflow API | Run extraction, matching, deterministic checks, and AI explanations outside HTTP requests |
| Database | PostgreSQL with SQLAlchemy and psycopg | One database with separately owned application and workflow schemas |
| Evidence storage | Local persistent volume for the POC | Original uploaded files, addressed by generated identifiers |
| Model provider | Explicitly selected provider/model; OpenAI is the default real provider | Structured extraction and grounded explanations |
| API runtime | Uvicorn | Serve both FastAPI applications through ASGI |
| Schema migrations | Alembic | Version and apply each service's database schema changes |
| Local mail | Mailpit | Capture server-generated owner verification, recovery, and client-code emails without external delivery |
| Local runtime | Docker Compose | Start services, database, workers, Mailpit, and persistent evidence storage |

LangGraph supports mixing deterministic and model-driven steps in a stateful workflow, making it suitable for this design. Use a bounded graph rather than an open-ended autonomous agent. See [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview).

```mermaid
flowchart LR
    UI[React + Material UI] -->|HTTP /api/v1| APP[FastAPI application API]
    APP --> ADB[(PostgreSQL: app schema)]
    APP --> FILES[(Evidence volume)]
    APP -->|Submit / poll results| WF[FastAPI workflow API]
    WF --> WDB[(PostgreSQL: workflow schema)]
    WORKER[Workflow worker / LangGraph] -->|Claim jobs / save results| WDB
    WORKER -->|Read scoped evidence over HTTP| APP
    WORKER --> LLM[Model provider]
    APPWORKER[Application sync worker] -->|Recover submissions / poll / import| WF
    APPWORKER --> ADB
```

**007 local environment boundary:** The [Compose setup](../../localdev/README.md) packages the existing synchronous diagnostic with persistent dependencies. 039 now supplies application sync and 045 supplies durable skeleton execution; 050 still owns the real business pipeline and outcome integration, so the diagram above remains the target business topology. No synchronous business reconciliation is introduced by 007.

The application sync worker belongs to the application API repository and can use the same image with a different startup command. It keeps submission and result import reliable even when the browser is closed. These workers are processes, not additional repositories or independently designed products.

### Frontend component system

Material UI is the selected UI component system. Use a shared theme for typography, spacing, colors, and component overrides. Start with `@mui/material`, its default Emotion styling dependencies, and `@mui/icons-material`; follow the [official installation guide](https://mui.com/material-ui/getting-started/installation/). Pin compatible package versions when scaffolding the frontend.

| UI area | Proposed implementation |
| --- | --- |
| Application navigation | AppBar, Drawer, Toolbar, and shared page layout |
| Exception queue | MUI X Community Data Grid (`@mui/x-data-grid`), with application-owned filters and API pagination |
| Case and evidence review | Responsive layout, Tabs, Accordion, and source links; document rendering selected separately |
| Field corrections | TextField, Select, helper text, and explicit validation messages |
| Reviewer decisions | Dialog, buttons, and required rationale fields |
| Status and processing feedback | Chip, Alert, Snackbar, and progress indicators; pair status colors with text |
| Case history | A chronological list of recorded events and decisions |

Use the Community grid as the POC default. Do not assume Pro/Premium features or a commercial license. MUI's built-in row grouping is a Premium feature, but xSyncrAI exception grouping is domain logic: if stretch scope ships, expose groups through a dedicated list/detail view and scoped decision actions. The UI must not infer safe approval groups merely from visual table grouping. See [MUI X licensing](https://mui.com/x/introduction/licensing/).

### Platform core and first Business Pack

Procure-to-pay is the first Business Pack, not the whole product. Keep source adapters, normalized evidence/provenance, job orchestration, case/decision contracts, and audit metadata separable from procure-to-pay record schemas, price/quantity rules, matching semantics, and review policy. Start with modules inside the existing three repositories, not a new framework or extra services. Record a `business_pack_id` such as `procure_to_pay` and a pack version on requests and results, alongside rule and schema versions.

MVP 1 implements only this pack. MVP 2 extends exception intelligence and decision grouping; MVP 3 adds human-approved policy proposals, activation, versioning, and rollback. Future packs need domain-specific controls and validation. The evidence layer should allow a future report to follow a claim back through a metric, group where relevant, case, transaction, and source. A report-generation service, general policy editor, vector database, or multi-agent swarm is not an MVP 1 requirement.

## 2. Repository boundaries

| Repository | Owns | Suggested top-level contents |
| --- | --- | --- |
| `syncrai-web` | User experience and frontend API client | `src/pages`, `src/components`, `src/api`, `src/types`, `tests` |
| `syncrai-api` | Product API, authoritative business state, sync worker, evaluation tools, local orchestration | `app/routes`, `app/services`, `app/models`, `app/repositories`, `app/clients`, `workers`, `migrations`, `scripts`, `tests`, `contracts`, `compose.yaml` |
| `syncrai-workflows` | Workflow HTTP interface, job worker, graph, rules, extraction, prompts | `app/routes`, `app/jobs`, `app/graphs`, `app/nodes`, `app/rules`, `app/providers`, `app/schemas`, `migrations`, `tests` |

Keep deterministic reconciliation code in the workflow repository, with procure-to-pay-specific controls under a pack module such as `app/packs/procure_to_pay`. The application API validates and accepts check results and derives case status; it does not maintain a second implementation of price or quantity rules.

Define request and response models with Pydantic and export versioned OpenAPI/JSON Schema contracts from each FastAPI service. Keep released contract snapshots in the application API repository; check generated schemas against those snapshots so changes cannot silently break consumers. The other repositories consume released contract snapshots and validate compatibility in tests. Do not add a fourth shared-code repository for the POC. Document a sibling checkout convention so Compose can build all three repositories locally.

## 3. Data ownership and storage

**Application API owns business truth.** The workflow service cannot directly change invoices, approve exceptions, or overwrite reviewer decisions. Use one PostgreSQL database with `app` and `workflow` schemas and separate service roles. Each role can access only its own schema. The workflow worker reads application evidence through scoped internal HTTP endpoints, not cross-schema SQL. Cross-service identifiers are contract references, not cross-schema foreign keys.

### Proposed application tables

The [005 PostgreSQL data model](xSyncrAI-PostgreSQL-Data-Model.md) and its [reference DDL](ddl/README.md) refine this illustrative list with global identities/memberships, forced RLS, raw record occurrences, typed reference versions, immutable case revisions and shared check participation. These are reviewable design deliverables; 006 owns deployed Alembic migrations and service roles. They do not establish runtime persistence in the current scaffolds.

| Table | Purpose |
| --- | --- |
| `app.batches` | Upload batch metadata and intake outcomes |
| `app.documents` | Source type, storage key, content hash, media type, and ingestion metadata |
| `app.source_records` and typed reference-version tables | Raw records/rows retained separately from supplier, PO-line, receipt-line and saved-email interpretations; JSONB supports versioned payloads and snapshots |
| `app.document_normalizations`, normalized invoice headers/lines, unmapped rows and normalization source/reference/email metadata tables | 024's independent work/result state and pre-case typed interpretations, with raw-key failure retention and reproducible CSV/EML source locations |
| `app.cases` | Invoice header, batch, Business Pack/version, input revision, active request, outcome, and concurrency version |
| `app.case_lines`, `app.case_revisions`, `app.case_line_revisions` | Stable line identities and immutable typed invoice header/line values linked to a case |
| `app.evidence_links` | Relationships between cases, source records, and documents, including matching method and confirmation state |
| `app.field_provenance` | Field/conclusion path, source location, method, relevant uncertainty, and associated run/policy references |
| `app.batch_snapshots`, `app.analysis_requests`, `app.analysis_deliveries`, `app.analysis_results` | Frozen context and immutable requests/results separated from mutable dispatch/import/retry state |
| `app.rule_sets` | Immutable predefined rule/policy versions and tolerances |
| `app.case_decisions` | Append-only reviewer actions, scoped issue resolutions, rationale, identity, timestamps, and idempotency keys |
| `app.case_events` | Append-only processing, correction, matching, and outcome history |
| Restricted `evaluation` schema | Sealed dataset metadata/labels inaccessible to runtime roles; 019/042 own evaluation tooling and allowlisted published summaries |

### Proposed workflow tables

| Table | Purpose |
| --- | --- |
| `workflow.jobs` | Unique request ID, immutable input JSONB, state, lease token/expiry, attempt count, next-attempt time, progress, and final result/error |

Use relational columns for identities, relationships, statuses, versions, searchable fields, and monetary values. Use JSONB for validated source-specific payloads, immutable run snapshots, rule definitions, and structured model outputs. Preserve decimal values as strings inside JSON payloads. Do not rebuild the entire business model as one nested JSON document. A later pack can add its own normalized tables without replacing core case/evidence contracts.

### Transactions, constraints, and migrations

- Record a reviewer decision, issue-resolution effects, case status/version update, and history event in one application-database transaction. Accept a result and update its case/history in one transaction as well.
- Use optimistic concurrency: `UPDATE ... WHERE id = :id AND version = :expected_version`, increment the version, and return a conflict when no row matches. All writers, including result import, use this rule. Roll back the whole transaction on conflict.
- In one transaction, store the new analysis request and mark it active on its case. The sync worker treats pending requests as a durable dispatch outbox, retries HTTP using the same ID, and never holds a database transaction open during a network or model call.
- Add primary keys, within-schema foreign keys, required-field/check constraints, unique request IDs, and scoped decision idempotency keys. Reusing a key with a different payload is a conflict. Preserve suspected duplicate business invoices for review rather than forbidding them with a supplier/invoice-number unique constraint.
- Manage the two schemas through separate Alembic migration histories owned by their respective repositories. Run migrations as a controlled setup step with schema-scoped migration credentials; application roles do not need DDL privileges. Verify fresh setup and forward upgrades against PostgreSQL. See [Alembic documentation](https://alembic.sqlalchemy.org/en/latest/).

The [006 tooling](../../database/README.md) supplies these independent app/workflow histories and a small separately privileged evaluation history. It installs 005's reviewed SQL through immutable revision assets, separates administrative bootstrap from ordinary upgrades, and tests actual restricted logins. Database-free diagnostic startup is preserved; existing APIs do not auto-migrate or thereby implement business persistence.

### Data and runtime conventions

- Use decimal strings at HTTP boundaries, Python `Decimal` for calculations, and PostgreSQL `NUMERIC` columns for money, unit prices, and fractional quantities. Define precision, scale, and rounding per field before implementation; unit prices may require more precision than final totals. PostgreSQL documents `NUMERIC` as an exact type in its [numeric-type reference](https://www.postgresql.org/docs/current/datatype-numeric.html).
- Use UUIDs, `TIMESTAMPTZ` timestamps, schema and Business Pack versions, and explicit currency codes.
- Retain source/document and record/page/field references, extraction/matching method, relevant uncertainty, and policy/run/decision references for important values and conclusions.
- Index case status/supplier/batch, evidence relationships, request IDs, and job eligibility/lease expiry. Index only the JSONB paths required by actual queries.
- Store original evidence on a persistent volume with generated keys referenced by `app.documents`. Only the application API serves files. Database rows and filesystem writes are not one transaction: stage uploads, finalize intake state, and clean up failed/orphaned writes explicitly.
- Keep synthetic ground truth outside workflow payloads and service evidence access. Evaluation tooling joins labels only after processing; service roles cannot read evaluation labels.
- For POC simplicity, start with synchronous SQLAlchemy sessions and psycopg in ordinary `def` database endpoints, with a session per request or worker unit of work. FastAPI runs ordinary path operations in a thread pool; do not call blocking database/model code directly inside `async def` routes. Use asynchronous routes only with compatible nonblocking clients. See [FastAPI concurrency guidance](https://fastapi.tiangolo.com/async/).

## 4. Processing and HTTP communication

### End-to-end flow

1. The user uploads synthetic evidence. Source adapters parse supported CSV/structured records deterministically and use PDF extraction plus AI where interpretation is needed. Validate schema mappings and retain field provenance. Saved emails retain available sender/date/subject metadata, with AI only for semantic interpretation. The API records accepted/rejected inputs; unsupported source types remain outside MVP 1.
2. Each supported invoice becomes a case. The API creates an immutable analysis request containing invoice evidence IDs, reference-data snapshot, corrections, rule version, case revision, and matching context.
3. The API returns `202 Accepted` with a request ID. Its sync worker submits the request to the workflow service using that same ID as an idempotency key.
4. The workflow API durably records the job and returns `202` quickly. A retry with the same ID and payload returns the existing job; a different payload with that ID returns a conflict.
5. The workflow worker claims the job and runs the graph. It retrieves only authorized evidence through internal HTTP and writes stage progress and a final structured result.
6. The sync worker polls the workflow service, validates the completed result, and accepts it only if the source revision and request ID still match the case's active request.
7. The API atomically updates the case with the accepted analysis, derived outcome, and history entry. Repeated import of the same result is harmless. Older results remain historical and cannot overwrite newer edits or decisions.
8. The browser polls the application API for processing status and displays the completed case.
9. Corrections or new evidence increment the case revision and require a new analysis request. Mark prior analysis stale immediately and block closure using stale results. Prior decisions remain visible; affected resolutions require renewed review.

Duplicate and receipt-availability checks need batch-wide context. Before analysis, freeze the batch's validated reference snapshot and invoice registry; rerun affected cases if additional invoices or receipts change that context. Shared duplicate groups remain blocked pending review. A reviewer resolution does not reserve receipt quantities or execute payment.

### Proposed external endpoints

| Endpoint | Purpose |
| --- | --- |
| `POST /api/v1/batches` | Create a batch |
| `POST /api/v1/batches/{id}/documents` | Upload evidence or structured records |
| `POST /api/v1/batches/{id}/analysis` | Freeze a batch snapshot and request case processing |
| `GET /api/v1/batches/{id}` | Intake and processing summary |
| `GET /api/v1/cases` | Filtered, paginated review queue |
| `GET /api/v1/cases/{id}` | Case detail, evidence references, check results, history |
| `PATCH /api/v1/cases/{id}` | Correct allowed fields/links using an expected version |
| `POST /api/v1/cases/{id}/analysis` | Request reevaluation |
| `POST /api/v1/cases/{id}/decisions` | Record a scoped decision with expected version and idempotency key |
| `GET /api/v1/organizations/{organization_id}/documents/{document_id}/content` | Serve authorized validated original evidence (025) |
| `GET /api/v1/batches/{id}/summary` | Workflow counts; evaluation metrics only when labels are available |

### Proposed internal endpoints

| Endpoint | Owner | Purpose |
| --- | --- | --- |
| `POST /internal/v1/runs` | Workflow API | Submit immutable input with idempotency key |
| `GET /internal/v1/runs/{request_id}` | Workflow API | Get job status, stage, structured result, or error |
| `GET /internal/v1/evidence/{id}` | Application API | Fetch evidence authorized for the requesting run |
| `GET /health/live`, `GET /health/ready` | Both APIs | Process and dependency health |

Start browser polling around every two seconds while processing and back off on failures; stop when processing ends. Use bounded HTTP timeouts, explicit error codes, and request IDs across both services. WebSockets and result callbacks are unnecessary for the first version.

The result contract includes request ID, case revision, Business Pack ID/version, rule/graph/model/prompt versions, extracted fields and citations, proposed matches, check outcomes, exception codes, explanation, warnings, and failure details. Each check identifies compared values, tolerance, applicability, and source references. Workflow output proposes analysis; the application API alone applies reviewer state and case outcome rules.

## 5. LangGraph workflow

The [bounded workflow design](xSyncrAI-Bounded-Workflow-Design.md) delivers xSyncrAI-043's node/state contracts, source and derived provenance, review branches, provider boundary and execution budgets. Its walkthroughs are design evidence; runtime graph, durable jobs and business integration remain downstream stories 044–050. The diagnostic exception in §6 remains unchanged.

```mermaid
flowchart TD
    A[Validate request / fetch evidence] --> B[Extract invoice fields]
    B --> C[Validate fields and apply recorded corrections]
    C --> D[Match records / link evidence]
    D --> E[Run deterministic checks]
    E --> F[Build structured outcome]
    F --> G[Generate grounded explanation]
    G --> H[Validate output / persist result]
    G -->|Model unavailable| I[Use check-based explanation]
    I --> H
```

| Node | Approach | Output |
| --- | --- | --- |
| Evidence intake | Source-specific deterministic parsing and schema mapping for structured inputs; validated document/email intake | Normalized evidence, metadata, and field provenance |
| Extraction | PDF text parsing plus structured model output | Invoice fields and source locations |
| Validation | Deterministic schema, field, and arithmetic validation | Valid fields and unresolved extraction issues |
| Matching | Exact IDs first; bounded AI suggestion for ambiguous names | Confirmed links or candidates requiring review |
| Reconciliation | Pure Python rules with decimal calculations | Passed, failed, unable-to-evaluate, or not-applicable checks |
| Outcome construction | Explicit policy | Analysis eligibility and unresolved issue list |
| Explanation | Model using only linked evidence and computed results | Cited summary and open questions |
| Output validation | Schema validation and reference checks | Persisted result or visible failure |

Missing required fields or ambiguous matches should yield reviewable results, not crash the graph. Unsupported/corrupt inputs and infrastructure errors are processing failures. If extraction fails, the case cannot auto-clear. If explanation generation fails, valid deterministic results remain usable with a check-based summary.

For MVP 1, let the graph finish and record `awaiting_review` in the application. Do not leave a graph execution suspended while a human considers an invoice. Corrections trigger a new run; human approvals are ordinary application API actions.

Persist job inputs and results in PostgreSQL. Initially, retry a failed graph from its immutable input instead of promising node-level restart recovery. LangGraph checkpoint persistence is separate from application/job tables; using PostgreSQL does not automatically enable it. Add a tested persistent checkpointer only if resumable graph execution becomes a requirement. See [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

## 6. Background execution and failure recovery

**Scaffold diagnostic exception (xSyncrAI-003):** The standalone `agentic-workflow/` service provides `POST /internal/v1/demo-runs`, a synchronous, credential-free smoke test of a bounded deterministic LangGraph. It returns a completed demo result, not queued work. Its one-shot CLI worker runs the same graph without the HTTP server; it is not a persistent queue consumer. This local-only diagnostic does not implement or replace `/internal/v1/runs`, PostgreSQL jobs, polling, idempotency, persistence, or recovery. The durable-analysis design below remains the target for xSyncrAI-045; the business graph remains xSyncrAI-043/044. See the [service README](../../agentic-workflow/README.md) and [task record](../../tasks/xSyncrAI-003.md).

FastAPI endpoints durably accept work and return `202`; they do not run an entire AI workflow inside the HTTP request. Use separate worker processes for durable analysis. Reserve in-process `BackgroundTasks` for small noncritical follow-up tasks, not the workflow job runner. FastAPI discusses separate tools for heavy background computation in its [background-task guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/).

For this low-volume, single-worker POC, use a deliberately limited PostgreSQL-backed job queue to avoid introducing Redis immediately:

- The workflow worker claims an eligible job in a short transaction using `SELECT ... FOR UPDATE SKIP LOCKED`, updates its state, lease token, expiry, and attempt number, then commits before starting work. It renews the lease through short conditional updates. PostgreSQL describes `SKIP LOCKED` as useful for queue-like access; it is not a general consistent reporting view. See [PostgreSQL SELECT locking clauses](https://www.postgresql.org/docs/current/sql-select.html).
- Only the current lease holder may update progress or commit the result. Expired leases permit retries; a former worker cannot overwrite a replacement attempt.
- Use bounded retries with backoff for transient network/model errors. Schema failures or unsupported formats produce actionable errors instead of infinite retries.
- The API sync worker scans pending submissions and unimported results after restart. A timeout does not imply that submission failed; retry using the same request ID.
- Persist terminal failures and expose manual retry. Limit the POC to one workflow worker and small batches; no exactly-once execution claim.
- Model calls may repeat after a crash. Store attempt metadata and cap retries/cost; no workflow node performs payment or external business writes.

This is custom queue code and requires lease/retry tests. If concurrency, cancellation, scheduling, or deployment demands grow, replace it with an established task queue such as Celery with Redis. That changes infrastructure, not repository boundaries.

## 7. Case states and human control

Track processing separately from business outcome:

| Dimension | Proposed values |
| --- | --- |
| Processing | `not_started`, `queued`, `running`, `completed`, `failed` |
| Business outcome | `pending`, `awaiting_review`, `auto_cleared`, `human_resolved`, `rejected` |
| Analysis freshness | Current revision or stale revision |

A request for more information leaves the business case awaiting review. A resolved pricing issue does not close an outstanding quantity issue. Auto-clearance requires current validated inputs, confirmed required links, and all applicable required checks passing. Neither an AI explanation nor model confidence can override this policy.

Planning requirement: implement the product overview's [user-configurable exception handling and guardrails](../product/SyncrAI_Product_Context_and_Roadmap.md#user-configurable-exception-handling-and-guardrails) through a bounded configuration contract. The application validates authorized settings and freezes their version with each analysis request; workflow code enforces supported condition/action mappings, validates model outputs, and returns explicit unresolved or failed outcomes for unknown errors or exhausted recovery. Record applied rules/actions in history. User guidance cannot override mandatory controls, and technical retries cannot resolve business discrepancies. This extends the MVP plan; existing policy setup and retry machinery alone do not establish completion. A general policy editor remains outside MVP 1.

User-facing “review required” maps to the internal `awaiting_review` state. Auto-clear means no reconciliation exception detected under the applicable policy with required evidence and checks satisfied; it never authorizes payment. AI-generated common-cause explanations remain hypotheses pending evidence and review.

A mock reviewer identity is acceptable only for the local synthetic-data UI demonstration. The new secure client-intake feature requires authenticated owners, organization authorization, a distinct upload-only client session, expiring single-use email codes, and server-side enforcement before external use. See [secure client intake](xSyncrAI-Accounts-and-Intake.md#secure-client-intake) for the data model, HTTP endpoints, default limits, and acceptance tests. The application API owns this flow; workflow workers receive validated evidence only.

## 8. POC security and operational basics

- Use synthetic business data only. Do not ingest confidential employer data, real internal operational records, or proprietary production datasets. Runtime credentials belong in secrets/environment configuration, never in synthetic evidence or committed datasets.
- Keep model keys and database/service credentials server-side in environment variables; commit only `.env.example` files.
- Bind internal services privately; authenticate service requests and authorize evidence access by request scope.
- Accept only declared file formats and sizes; generate storage paths and reject traversal or executable uploads.
- Treat document/email contents as untrusted evidence. They cannot change prompts, authorize tools, or override rules. Validate model output and cited evidence IDs.
- Give the workflow service no payment, ERP-write, or unrestricted network tools.
- Use structured logs with batch, case, request, and attempt IDs. Avoid logging credentials or entire uploaded files.
- Use persistent volumes for PostgreSQL and originals, request timeouts, and visible partial-failure states.
- Enterprise SSO and user administration can remain deferred, but owner authentication and request-scoped client access are prerequisites for secure external intake. Public hosting also requires TLS and the security controls in the client-intake specification.

## 9. Implementation sequence

**Phase 1 covers foundation and secure intake (milestones 1 and 1b below).** Secure client uploads are a required deliverable, including owner authentication and server-enforced client access. See the [Phase 1 delivery plan](../delivery/xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake) for acceptance gates. Later rows deliver the remainder of MVP 1; they are not prerequisites for validating the initial intake boundary.

| Milestone | Deliverable | Completion evidence |
| --- | --- | --- |
| 1. Contracts and skeleton | Three repository skeletons, Compose, FastAPI/Uvicorn, health endpoints, OpenAPI contracts, and Alembic migrations | React reaches the API; API reaches workflow service; migrations initialize both schemas and service roles cannot access the other schema |
| 1b. Secure client intake | Owner login, organization/request authorization, expiring invite/code flow, mail adapter, revocation, quarantine, and intake inbox | External client cannot inspect other records; expired/replayed codes and revoked sessions fail; files enter reconciliation only after validation and owner initiation |
| 2. Structured reconciliation | Synthetic structured invoice/PO/receipt data and deterministic rules | Known clean and exception cases produce expected checks without an LLM |
| 3. Durable processing | Job submission, worker, sync loop, revisions and retries | Restart and duplicate-submission scenarios do not lose work or apply stale results |
| 4. Document intake | Supported PDF extraction, citations, corrections, evidence access | Uploaded invoices reach the same rule pipeline; uncertain fields block auto-clearance |
| 5. Review experience | Queue, case workspace, scoped decisions, history, reruns | A reviewer resolves one issue while another remains open; stale updates are rejected |
| 6. AI investigation | Grounded summaries and bounded match suggestions | Citations are inspectable; model failures preserve usable check results |
| 7. Evaluation and demonstration | Held-out synthetic scenarios, metrics, repeatable seed/reset scripts | Report sample sizes, exception results, incorrect auto-clears, and unresolved cases |
| 8. MVP 1 stretch | CSV export; one grouping scenario with scoped batch decisions | Similar but ineligible cases are excluded and individual histories preserved |

No calendar estimates are assigned until team capacity, deadline, document complexity, and dataset size are known.

## 10. Verification priorities

Test PostgreSQL migration setup/upgrades, transactional decision/result rollback, role isolation, job claim/lease behavior, and optimistic concurrency against a real test PostgreSQL instance rather than a SQLite substitute. Test reconciliation boundaries and partial/cumulative receipt rules; extraction and matching ambiguity; duplicate invoice context; request/result contract compatibility; repeated submissions; lease expiry and crash recovery; stale results after edits; concurrent reviewer updates; incomplete evidence; and model unavailability. Evaluate extraction separately from deterministic rules and then test the complete workflow on held-out synthetic cases.

Use a controlled model stub for repeatable integration checks and a small real-provider evaluation for extraction and explanation quality. Evaluation labels are never available to workflow execution. Target zero incorrect auto-clears in the demonstration set and report the denominator rather than claiming production reliability.

Core MVP 1 evaluation also covers structured-output validity, provenance completeness, end-to-end latency, retry counts, and failure isolation. The evaluation summary must distinguish workflow counts from metrics requiring ground-truth labels. If grouping stretch ships, record raw exceptions, human approval decisions, cases resolved per approval, and review overhead on the same cohort. Decision Compression Ratio is raw exceptions divided by human approval decisions; define the counting unit and resolution coverage and treat a zero denominator as undefined. Broader compression analysis belongs to MVP 2, future decisions avoided after policy activation to MVP 3, and report-claim grounding to future reporting. None is an unconditional MVP 1 acceptance gate.

## 11. Proposed decisions and open choices

| Topic | Proposed default | Status |
| --- | --- | --- |
| Repository split | React / FastAPI application API / FastAPI workflow service | FastAPI selected for both Python APIs; three repositories retained |
| UI component system | Material UI with a shared theme; Community Data Grid proposed for the queue | Material UI selected; no paid grid dependency assumed |
| Workflow framework | LangGraph with bounded deterministic and model nodes | Recommended |
| Datastore | PostgreSQL with separate schemas, roles, SQLAlchemy, and Alembic | PostgreSQL selected; supporting libraries proposed |
| Processing | HTTP submission, PostgreSQL-backed jobs, separate worker processes, polling | Recommended for bounded POC; custom queue tradeoff acknowledged |
| Evidence files | Local persistent volume accessed through application API | Recommended for local demonstration |
| Human review | Application records decisions after graph completion | Recommended |
| Grouping and scoped batch decisions | MVP 1 stretch after individual review works; MVP 2 focus | Confirm available capacity, not core inclusion |
| CSV export | MVP 1 stretch | Confirm available capacity |
| Policy proposals and activation | MVP 3 with human approval, versioning, and rollback | Deferred from MVP 1 |
| Evidence-backed business reporting | Future platform capability grounded in verified metrics and provenance | Distinct from core MVP 1 evaluation summary |
| Model provider and model | Explicitly selected provider with structured-output validation; OpenAI default; Anthropic optional for extraction only ([070](../../tasks/xSyncrAI-070.md)) | Explicit per-run selection approved by Hao Huynh (2026-11-19); no silent provider/model fallback; Anthropic adapter pending Mike's review |
| Business rules | Predefined versioned tolerances and receipt/duplicate policies | To define using concrete scenarios |
| Dataset size, layouts, timeline | Small supported dataset and declared layouts | Exact limits and schedule to agree |
| Hosting | Local Compose first | Confirm whether a hosted demo is required |

The first implementation should establish a complete structured-data reconciliation path before adding PDF extraction and AI explanations. This isolates business-rule correctness early while preserving the intended three-repository architecture.

## Delivery tracking and owner accounts

The [xSyncrAI backlog](../delivery/xSyncrAI-MVP1-Backlog.md) gives stable issue IDs, phases, dependencies, acceptance criteria, and editable status. It splits foundation work, local account creation, every MVP page, application API functions, bounded graph design, and integration/evaluation gates. Three phases here are implementation phases inside MVP 1, not MVP 2 or MVP 3 releases.

The proposed [owner account model](xSyncrAI-Accounts-and-Intake.md#owner-accounts) adds users, organizations/memberships, owner sessions, and protected email-verification/recovery tokens to the application schema. Mailpit supplies local delivery capture. Server code generation, expiry, attempt limits, and revocation remain real. External SMTP-provider setup is not required for the local acceptance run.

### Owner intake runtime routes

022 implements the planned batch operations under `/api/v1/organizations/{organization_id}/batches`, with POST creation, GET `/{batch_id}` inspection and POST `/{batch_id}/documents` for ordered whole-request staging. Organization selection is explicit and every phase uses current server authority. See [the intake guide](../../backend/INTAKE.md) for admission/replay/failure contracts; earlier unqualified route examples above describe the conceptual operations. Upload requests establish admission only; the automatic Linux/Compose validator and 024 normalizer consume eligible persisted work separately. Admission never starts business analysis.

### Structured normalization handoff

[024](../../tasks/xSyncrAI-024.md) adds fixed versioned invoice/supplier/PO/receipt
CSV adapters and a plain-text EML adapter after successful current-policy
security validation. Its app_0010 migration provides recoverable work,
raw/typed result associations, unmapped rows for invalid grouping keys, pre-case
invoice storage and source references. Source values and duplicate/conflicting
occurrences remain attributable; exact decimals and unknowns are never rounded
or coerced into validity. Available email sender/date metadata is unauthenticated.

The application owns this consumer and its restricted database helpers. It
uses sealed validated snapshots, bounded isolated parsing and atomic fenced
publication. Batch inspection exposes safe progress/counts separately from the
security result, with independent normalization readiness. TXT reports an
unsupported layout. Story 072 adds separate structural preparation for supported
PDFs; semantic extraction still requires explicit Start analysis and approved
configuration. Normalization does
not finalize evidence, create cases, confirm business relationships or ready a
batch. Later finalization/case and full provenance workflows consume the retained
interpretations and source references; matching and workflow analysis remain
separate. See the task's verification record for delivery status and the
[intake guide](../../backend/INTAKE.md#structured-normalization-024) for
adapter profiles, capacities and failure semantics.

### Intake provenance publication

The application links each retained normalization reference to immutable field
provenance, including malformed/unmapped rows and email-only metadata. Publication
and its audit lineage share the producer transaction. Deterministic parsing uses
explicit method/adapter/schema versions and non-probabilistic uncertainty; it
confers no business authority. Recording timestamps remain distinct from known
source-processing timestamps, and unknown historical context remains unknown.
See [intake audit/provenance](../../backend/INTAKE.md#intake-audit-and-field-provenance-026)
for explicit adoption and scoped read APIs. Case revisions, PDF extraction and
finalization remain separate workflows.

### Owner intake finalization boundary (027)

The organization-scoped batch `POST /{batch_id}/finalize` operation atomically
publishes a durable receipt, included/excluded document disposition, included
`finalized` states, batch `ready` state and safe actor-attributed audit history.
Only current security-validated included documents enter ready membership;
terminal security-failed exclusions retain originals and admission history.
Ready membership comes from the receipt, not the batch's full admitted inventory.
New uploads close at finalization; equal admitted-upload replay remains compatible.

Intake readiness remains independent of normalization/extraction and business
processing. Finalization creates no cases or analysis requests, and later readers
still verify original integrity. It performs no filesystem writes or deletion.
See [027 intake contract](../../backend/INTAKE.md#explicit-owner-intake-finalization-027)
for request/retry/error semantics and explicit abandoned-attempt cleanup. Browser
integration remains 054; client submission finalization remains a separate flow.

### Case inspection and initial case publication (036/038)

The application API implements organization-explicit case reads under `/api/v1/organizations/{organization_id}/cases`; the unscoped case routes above are illustrative. See the [case inspection guide](../../backend/CASES.md) for bounded collections, state and source access. Reads do not create business records. Normalization and intake finalization remain pre-case; 038's explicit Start analysis action owns initial case/line/revision publication from finalized included invoice evidence alongside its snapshot and dispatch state. [038 now implements the owner-only producer](../../backend/ANALYSIS.md), with protected origin proof, explicit policy setup and browser Start analysis. Cases stay absent until that action commits; client-origin inputs and PDFs without supported preparation/configuration are denied. Dispatch/import remains 039, with business outcome authority in 050.

### Durable skeleton execution delivery (045)

The workflow service now has opt-in authenticated durable submission/status and a
separate PostgreSQL consumer for the 044 demonstration graph. It commits claims
before graph work, independently renews 60-second leases every 20 seconds, fences
writes by token/generation/expiry, and schedules transient retries after 5/15
seconds with three executions maximum. Worker-crash recovery preserves immutable
input and marks incomplete attempt observations. It does not provide node-level
checkpoints or exactly-once execution. Configured Compose wires private runtime
capabilities and reports worker readiness independently from process liveness.

This delivered slice does not assemble the separate 046–049 commands or implement
application request creation/dispatch/import (038/039), reviewer state, production
clearance or payment. Results remain explicit skeleton/stub demonstrations. See
[workflow operation](../../agentic-workflow/README.md#durable-skeleton-jobs-045) and
[045 evidence](../../tasks/xSyncrAI-045.md).


Story 039 now supplies the [application sync process](../../backend/SYNC.md):
snapshot-pinned source hydration with verified original evidence, frozen business
transport, recoverable dispatch/polling, guarded immutable transport-result storage
and scoped owner progress. Its `stored_unpromoted` results do not update accepted
analysis or business outcomes. The separate business endpoint reports unavailable
until 050 installs 046–049 execution and application outcome policy. Existing
skeleton execution remains a diagnostic demonstration.

### Integrated matching assistance (071)

The opt-in v3 business path keeps OpenAI credentials and network dispatch in a
workflow supervisor broker. A Linux-isolated graph child selects bounded tools
over frozen evidence; durable fenced ledgers reserve shared requests/cost before
dispatch. Recorded investigations replay without provider calls. The application
independently validates advisory records and stores them separately from checks
and confirmed links. Case inspection shows cited hypotheses or explicit failure,
without changing deterministic outcomes or payment authority. See
[workflow setup and limits](../../agentic-workflow/PIPELINE.md#live-matching-integration-071-in-progress),
[application import](../../backend/SYNC.md) and [071 acceptance status](../../tasks/xSyncrAI-071.md).
Field extraction integration is separately tracked in 072.


### Integrated PDF extraction (072)

Supported P1/P2 PDFs receive credential-free structural preparation after security
validation. Finalization freezes membership; the existing Start analysis action
atomically publishes pending cases with unknown fields and queues the v4 pipeline.
A supervisor owns provider credentials and durable document/batch/run reservations.
Every target resolves the complete frozen extraction set before deterministic
matching and reconciliation. Workers replay recorded output locally; application
import independently checks source support, current authority, corrections and
clearance, then adopts interpretation and outcome in one transaction. Original
revisions remain immutable. Inspection separates original fields, corrections,
unknowns and failed/indeterminate calls, with version-bound page/text citations.

Deployment requires explicit application migrations app_0022–app_0027, workflow
wf_0006–wf_0007 and compatible contract release 18.0.0 readers. Default Compose
leaves paid extraction disabled. The opt-in override requires approved model,
prices, request/spend caps and a worker-only key. Successful extraction is reused;
known transient failures permit bounded retries, while unrecorded dispatched calls
retain reservations and require explicit recovery. Increased batch capacity,
OCR/general layouts and large-batch performance remain outside this change.
See [setup and rollback guidance](../../localdev/README.md#opt-in-pdf-extraction-072),
[execution and accounting](../../agentic-workflow/README.md#pdf-supervisor-protocol-and-deployment)
and [acceptance evidence](../../tasks/xSyncrAI-072.md).
