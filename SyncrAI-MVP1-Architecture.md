# SyncrAI — MVP 1 POC Architecture and Implementation Plan

Status: proposed architecture for discussion, not an implementation commitment. Based on [the project concept](SyncrAI.md) and [MVP 1 features](SyncrAI-MVP1-Features.md). No applications or repositories have been created yet.

## 1. Recommended architecture

Use three repositories: a React frontend, a Python/Flask application API, and a Python/Flask workflow service using LangGraph. MongoDB stores business records and durable processing jobs. The application API calls the workflow service over internal HTTP; the browser communicates only with the application API.

The two Flask applications have different responsibilities: the application API manages the product and reviewer actions; the workflow service manages automated analysis. Together with React, they form the full-stack system.

| Component | Proposed technology | Responsibility |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite | Uploads, review queue, evidence workspace, decisions, evaluation views |
| Application API | Python, Flask, Pydantic, PyMongo | Business records, file access, validation, decisions, workflow submission, result acceptance |
| Workflow API | Python, Flask, Pydantic | Accept analysis requests and expose job status/results |
| Workflow worker | Python, LangGraph; same repository/image as workflow API | Run extraction, matching, deterministic checks, and AI explanations outside HTTP requests |
| Database | MongoDB, accessed through PyMongo | Separate application and workflow databases on one instance |
| Evidence storage | Local persistent volume for the POC | Original uploaded files, addressed by generated identifiers |
| Model provider | One provider/model selected during setup | Structured extraction and grounded explanations |
| Local runtime | Docker Compose | Start services, database, worker, and persistent storage |

LangGraph supports mixing deterministic and model-driven steps in a stateful workflow, making it suitable for this design. Use a bounded graph rather than an open-ended autonomous agent. See [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview).

```mermaid
flowchart LR
    UI[React frontend] -->|HTTP /api/v1| APP[Flask application API]
    APP --> ADB[(MongoDB: application)]
    APP --> FILES[(Evidence volume)]
    APP -->|Submit / poll results| WF[Flask workflow API]
    WF --> WDB[(MongoDB: workflow jobs)]
    WORKER[Workflow worker / LangGraph] -->|Claim jobs / save results| WDB
    WORKER -->|Read scoped evidence over HTTP| APP
    WORKER --> LLM[Model provider]
    APPWORKER[Application sync worker] -->|Recover submissions / poll / import| WF
    APPWORKER --> ADB
```

The application sync worker belongs to the application API repository and can use the same image with a different startup command. It keeps submission and result import reliable even when the browser is closed. These workers are processes, not additional repositories or independently designed products.

## 2. Repository boundaries

| Repository | Owns | Suggested top-level contents |
| --- | --- | --- |
| `syncrai-web` | User experience and frontend API client | `src/pages`, `src/components`, `src/api`, `src/types`, `tests` |
| `syncrai-api` | Product API, authoritative business state, sync worker, evaluation tools, local orchestration | `app/routes`, `app/services`, `app/models`, `app/repositories`, `app/clients`, `workers`, `scripts`, `tests`, `contracts`, `compose.yaml` |
| `syncrai-workflows` | Workflow HTTP interface, job worker, graph, rules, extraction, prompts | `app/routes`, `app/jobs`, `app/graphs`, `app/nodes`, `app/rules`, `app/providers`, `app/schemas`, `tests` |

Keep deterministic reconciliation code in the workflow repository. The application API validates and accepts check results and derives case status; it does not maintain a second implementation of price or quantity rules.

Keep versioned HTTP contracts in the API repository as OpenAPI/JSON Schema documents. The other repositories consume released contract snapshots and validate compatibility in tests. Do not add a fourth shared-code repository for the POC. Document a sibling checkout convention so Compose can build all three repositories locally.

## 3. Data ownership and storage

**Application API owns business truth.** The workflow service cannot directly change an invoice, approve an exception, or overwrite a reviewer decision. Separate MongoDB credentials enforce the database boundary. The workflow worker reads evidence through scoped internal API endpoints rather than directly querying application collections.

| Application collection | Purpose |
| --- | --- |
| `batches` | Upload batch metadata and file intake outcomes |
| `documents` | File metadata, generated storage key, content hash, media type, source references |
| `reference_records` | Typed supplier, purchase-order, receipt, and email records with source versions |
| `cases` | Invoice fields, validated corrections, evidence links, input revision, active analysis, issue resolutions, current status, decision history |
| `analysis_requests` | Immutable input snapshots, request IDs, dispatch state, accepted results, retry/import metadata |
| `rule_sets` | Immutable versions of predefined business rules and tolerances |
| `evaluation_runs` | Expected-versus-actual metrics and dataset version, accessible only to evaluation tooling |

| Workflow collection | Purpose |
| --- | --- |
| `jobs` | Immutable request snapshot, job state, worker lease, attempt count, stage progress, final result/error |

For the bounded POC, keep a case's authoritative status, resolutions, and modest history together so one atomic update records the decision and its outcome. Store larger analysis artifacts outside that document. Set limits on case history and document sizes; a production audit design can be revisited later.

Use optimistic concurrency: updates include the expected case version and increment it on success. MongoDB supports single-document atomic writes and filtering on expected values to prevent lost updates. Multi-document atomic workflows need separate design or transactions; they are not implicitly atomic. See [MongoDB atomicity guidance](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).

Additional conventions:

- Represent currency values as decimal strings at HTTP boundaries, Python `Decimal` during calculations, and MongoDB `Decimal128` in storage; avoid floating-point arithmetic for money.
- Use generated stable IDs, UTC timestamps, schema versions, and explicit currency codes.
- Enforce unique request IDs and business-safe ingestion keys. Preserve suspected duplicate invoices as separate cases for review; do not discard them as duplicate uploads.
- Index case status/supplier/batch, request IDs, and job status/lease expiry.
- Store originals on a persistent volume; metadata in MongoDB references generated storage keys. Only the application API serves files.
- Keep synthetic ground-truth labels outside workflow payloads and evidence access. Evaluation tooling joins predictions with labels after processing.

## 4. Processing and HTTP communication

### End-to-end flow

1. The user uploads files. The API validates supported formats and records accepted/rejected inputs. Structured reference records are validated before analysis.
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
| `GET /api/v1/documents/{id}/content` | Serve authorized evidence |
| `GET /api/v1/batches/{id}/summary` | Workflow counts; evaluation metrics only when labels are available |

### Proposed internal endpoints

| Endpoint | Owner | Purpose |
| --- | --- | --- |
| `POST /internal/v1/runs` | Workflow API | Submit immutable input with idempotency key |
| `GET /internal/v1/runs/{request_id}` | Workflow API | Get job status, stage, structured result, or error |
| `GET /internal/v1/evidence/{id}` | Application API | Fetch evidence authorized for the requesting run |
| `GET /health/live`, `GET /health/ready` | Both APIs | Process and dependency health |

Start browser polling around every two seconds while processing and back off on failures; stop when processing ends. Use bounded HTTP timeouts, explicit error codes, and request IDs across both services. WebSockets and result callbacks are unnecessary for the first version.

The result contract includes request ID, case revision, rule/graph/model/prompt versions, extracted fields and citations, proposed matches, check outcomes, exception codes, explanation, warnings, and failure details. Each check identifies compared values, tolerance, applicability, and source references. Workflow output proposes analysis; the application API alone applies reviewer state and case outcome rules.

## 5. LangGraph workflow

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
| Evidence intake | Deterministic file and schema validation | Parsed source content and evidence identifiers |
| Extraction | PDF text parsing plus structured model output | Invoice fields and source locations |
| Validation | Deterministic schema, field, and arithmetic validation | Valid fields and unresolved extraction issues |
| Matching | Exact IDs first; bounded AI suggestion for ambiguous names | Confirmed links or candidates requiring review |
| Reconciliation | Pure Python rules with decimal calculations | Passed, failed, unable-to-evaluate, or not-applicable checks |
| Outcome construction | Explicit policy | Analysis eligibility and unresolved issue list |
| Explanation | Model using only linked evidence and computed results | Cited summary and open questions |
| Output validation | Schema validation and reference checks | Persisted result or visible failure |

Missing required fields or ambiguous matches should yield reviewable results, not crash the graph. Unsupported/corrupt inputs and infrastructure errors are processing failures. If extraction fails, the case cannot auto-clear. If explanation generation fails, valid deterministic results remain usable with a check-based summary.

For MVP 1, let the graph finish and record `awaiting_review` in the application. Do not leave a graph execution suspended while a human considers an invoice. Corrections trigger a new run; human approvals are ordinary application API actions.

Persist job inputs and results in MongoDB. Initially, retry a failed graph from its immutable input instead of promising node-level restart recovery. LangGraph checkpoint persistence is a separate capability and is not supplied merely by storing application data in MongoDB. Add a tested persistent checkpointer only if resumable graph execution becomes a requirement. See [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

## 6. Background execution and failure recovery

Flask endpoints should accept work and return; they should not spawn an untracked background thread or keep the HTTP connection open for a complete AI run. Flask recommends a task queue for background work. See [Flask background-task guidance](https://flask.palletsprojects.com/en/stable/async-await/).

For this low-volume, single-worker POC, use a deliberately limited MongoDB-backed job queue to avoid introducing Redis immediately:

- The workflow worker atomically claims a queued job with a lease token, expiry, and attempt number; it renews the lease while running.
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

Single-reviewer identity is acceptable for a local synthetic-data demonstration. Record it consistently and label it as a prototype identity, not production authentication.

## 8. POC security and operational basics

- Keep model keys and database/service credentials server-side in environment variables; commit only `.env.example` files.
- Bind internal services privately; authenticate service requests and authorize evidence access by request scope.
- Accept only declared file formats and sizes; generate storage paths and reject traversal or executable uploads.
- Treat document/email contents as untrusted evidence. They cannot change prompts, authorize tools, or override rules. Validate model output and cited evidence IDs.
- Give the workflow service no payment, ERP-write, or unrestricted network tools.
- Use structured logs with batch, case, request, and attempt IDs. Avoid logging credentials or entire uploaded files.
- Use persistent volumes for MongoDB and originals, request timeouts, and visible partial-failure states.
- A local-only POC can defer enterprise authentication. Public hosting requires authentication, TLS, and a separate deployment review before exposure.

## 9. Implementation sequence

| Milestone | Deliverable | Completion evidence |
| --- | --- | --- |
| 1. Contracts and skeleton | Three repository skeletons, Compose, health endpoints, API schemas | React reaches the API; API reaches workflow service; services reach their own databases |
| 2. Structured reconciliation | Synthetic structured invoice/PO/receipt data and deterministic rules | Known clean and exception cases produce expected checks without an LLM |
| 3. Durable processing | Job submission, worker, sync loop, revisions and retries | Restart and duplicate-submission scenarios do not lose work or apply stale results |
| 4. Document intake | Supported PDF extraction, citations, corrections, evidence access | Uploaded invoices reach the same rule pipeline; uncertain fields block auto-clearance |
| 5. Review experience | Queue, case workspace, scoped decisions, history, reruns | A reviewer resolves one issue while another remains open; stale updates are rejected |
| 6. AI investigation | Grounded summaries and bounded match suggestions | Citations are inspectable; model failures preserve usable check results |
| 7. Evaluation and demonstration | Held-out synthetic scenarios, metrics, repeatable seed/reset scripts | Report sample sizes, exception results, incorrect auto-clears, and unresolved cases |
| 8. Optional extensions | CSV export; one grouping scenario with batch decisions | Similar but ineligible cases are excluded and individual histories preserved |

No calendar estimates are assigned until team capacity, deadline, document complexity, and dataset size are known.

## 10. Verification priorities

Test reconciliation boundaries and partial/cumulative receipt rules; extraction and matching ambiguity; duplicate invoice context; request/result contract compatibility; repeated submissions; lease expiry and crash recovery; stale results after edits; concurrent reviewer updates; incomplete evidence; and model unavailability. Evaluate extraction separately from deterministic rules and then test the complete workflow on held-out synthetic cases.

Use a controlled model stub for repeatable integration checks and a small real-provider evaluation for extraction and explanation quality. Evaluation labels are never available to workflow execution. Target zero incorrect auto-clears in the demonstration set and report the denominator rather than claiming production reliability.

## 11. Proposed decisions and open choices

| Topic | Proposed default | Status |
| --- | --- | --- |
| Repository split | React / Flask application API / Flask workflow service | Recommended interpretation of the three-repository proposal |
| Workflow framework | LangGraph with bounded deterministic and model nodes | Recommended |
| Datastore | MongoDB with separate ownership and credentials | Matches proposed direction |
| Processing | HTTP submission, MongoDB-backed jobs, separate worker processes, polling | Recommended for bounded POC; custom queue tradeoff acknowledged |
| Evidence files | Local persistent volume accessed through application API | Recommended for local demonstration |
| Human review | Application records decisions after graph completion | Recommended |
| Grouping | Stretch after individual review works | Confirm whether it must be the centerpiece |
| Model provider and model | One configurable provider with structured-output validation | To select |
| Business rules | Predefined versioned tolerances and receipt/duplicate policies | To define using concrete scenarios |
| Dataset size, layouts, timeline | Small supported dataset and declared layouts | Exact limits and schedule to agree |
| Hosting | Local Compose first | Confirm whether a hosted demo is required |

The first implementation should establish a complete structured-data reconciliation path before adding PDF extraction and AI explanations. This isolates business-rule correctness early while preserving the intended three-repository architecture.
