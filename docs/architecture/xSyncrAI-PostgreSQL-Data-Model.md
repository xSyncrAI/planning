# xSyncrAI PostgreSQL data model

Story [005](../../tasks/xSyncrAI-005.md) · reviewed reference design · user review recorded October 29, 2026.

This model covers accounts and organization access, secure client requests/codes/sessions/submissions, evidence and cases, durable analysis/jobs, and audit. [Reference SQL](ddl/README.md) is the executable column/constraint source. Story 006 owns Alembic and deployed service roles; this design does not migrate the existing development database or implement service endpoints.

The [006 migration tooling](../../database/README.md) implements this baseline through separate app/workflow and restricted evaluation histories. Its three Alembic revision tables are metadata in addition to the 51 tables/488 columns catalogued below. Initialization is explicit; migration verification uses disposable instances and does not deploy to the persistent developer database. The tooling preserves the reviewed semantics while replacing provisioning-only ownership with tested non-superuser migration ownership.

## Sources and decision authority

Use the [architecture](SyncrAI-MVP1-Architecture.md), [accounts/intake](xSyncrAI-Accounts-and-Intake.md), [product scope](../product/SyncrAI-MVP1-Features.md), [fixture contract](../product/xSyncrAI-Fixture-Contract-v0.1.md) and [manifest](../product/xSyncrAI-Fixture-Manifest-v0.1.md). The [OpenSpec design](../../openspec/changes/archive/2026-10-29-design-postgresql-ownership-model/design.md) owns rationale and alternatives.

Confirmed: raw evidence separate from typed interpretations; composite tenant relationships plus application authorization and RLS; one global email identity with independent organization memberships. Proposed capacity limits, email normalization, SQL role/helper details and fixture interfaces remain reviewable. Fixture policies do not become general business policy through constraints.

## Ownership

| Boundary | Owner | Runtime access |
| --- | --- | --- |
| `app` identity/business/evidence | Application service | Separate owner HTTP, client intake, authentication and sync roles; no runtime DDL |
| `workflow` jobs/attempts | Workflow service | Only workflow runtime capabilities; app uses HTTP |
| `evaluation` sealed records | Evaluation tooling | Neither runtime; publication uses an explicit operational projection |
| Original evidence files | Application evidence storage | Generated keys, quarantine, scoped serving; no public path |

## Relationship overview

```mermaid
erDiagram
    users ||--o{ memberships : joins
    organizations ||--o{ memberships : grants
    users ||--o{ owner_sessions : authenticates
    organizations ||--o{ batches : owns
    clients ||--o{ upload_requests : receives
    batches ||--o{ upload_requests : targets
    upload_requests ||--o{ upload_challenges : verifies
    upload_requests ||--o{ upload_sessions : authorizes
    upload_requests ||--o| client_submissions : finalizes
    batches ||--o{ ingestion_occurrences : collects
    ingestion_occurrences ||--o{ documents : contains
    documents ||--o{ source_records : preserves
    source_records ||--o{ source_rows : contains
    source_records ||--o{ cases : interprets
    cases ||--o{ case_revisions : versions
    cases ||--o{ case_lines : identifies
    case_lines ||--o{ case_line_revisions : versions
    batches ||--o{ batch_snapshots : freezes
    batch_snapshots ||--o{ snapshot_analyses : evaluates
    cases ||--o{ analysis_requests : requests
    analysis_requests ||--|| analysis_deliveries : dispatches
    analysis_requests ||--o| analysis_results : returns
    snapshot_analyses ||--o{ po_line_check_results : shares
    po_line_check_results ||--o{ check_participations : affects
    cases ||--o{ issues : tracks
    issues ||--o{ issue_observations : detects
    cases ||--o{ case_decisions : reviews
    case_decisions ||--o{ decision_scopes : resolves
    jobs ||--o{ job_attempts : executes
```

All tenant edges in SQL include organization identity; case-line/revision and request/result edges also include their parent case. Workflow jobs carry HTTP contract references, not app foreign keys. The catalog-derived dictionary is below; [verification evidence](ddl/VERIFICATION.md) records the executed SQL and concurrency checks.

```mermaid
erDiagram
    source_records ||--o{ supplier_versions : interprets
    source_records ||--o{ purchase_order_versions : interprets
    purchase_order_versions ||--o{ purchase_order_line_versions : contains
    source_rows ||--o{ receipt_line_versions : interprets
    source_records ||--o{ email_versions : interprets
    cases ||--o{ evidence_links : matches
    supplier_versions ||--o{ evidence_links : proposes
    purchase_order_line_versions ||--o{ evidence_links : proposes
    case_revisions ||--o{ field_provenance : cites
    source_rows ||--o{ field_provenance : locates
    field_provenance ||--o{ provenance_inputs : derives
    field_provenance ||--o{ decision_evidence : supports
    case_decisions ||--o{ decision_evidence : cites
    rule_sets ||--o{ snapshot_analyses : governs
```

## Identity, organization access and RLS

`users.email_key` is globally unique; memberships are unique per organization/user. Proposed key v1 validates a supported mailbox, trims surrounding whitespace and lowercases the address, preserving display form and plus/dot distinctions. This is an application convention for 009 review, not proof that SMTP local parts are case-insensitive. Do not automatically merge accounts after a normalization change. User disablement and membership revocation preserve actor history. Password/provider credentials are separated; provider columns reserve future identities without implementing federation. Owner session/verification/reset lifetimes remain 009 policy.

Non-login owners own schemas; runtime capability roles do not inherit those owners, own tables, perform DDL or bypass RLS. 006 supplies controlled migration identities and login credentials. Reference capabilities are:

| Role | Scope |
| --- | --- |
| `xs_app` | Member-scoped reads, controlled owner staging, organization bootstrap; no direct credential access |
| `xs_auth` | Narrow credential/invitation lookup and code-generation/consumption functions; no table-wide reads |
| `xs_client` | Its verified request's staged uploads and locked finalization; no owner cases or code-verifier reads |
| `xs_sync` | Organization-scoped analysis reads, minimal dispatch discovery and atomic import function |
| `xs_workflow` | Own job/attempt reads and enqueue/claim/renew/finish functions only; no unguarded job update |
| `xs_evaluator` | Restricted sealed dataset metadata/labels; no runtime role can inherit it |
| `xs_gate` | Non-login helper owner with explicit policies/grants; no runtime membership in this role |

The reference roles define capability boundaries, not a completed authorization API. Later endpoints add only reviewed narrow write capabilities for registration, owner invitations, corrections and decisions. They must not solve missing privileges with broad ownership grants. The SQL functions are reference transaction examples, not endpoint implementations.

Set `xsyncrai.user_id` and `xsyncrai.organization_id` with transaction-local configuration after validating an owner session; client operations instead bind `xsyncrai.upload_session_id` after validating its secret. Never take raw context IDs from a browser as authorization. Membership lookup runs through a fixed-search-path helper with a nonrecursive helper policy. Missing or malformed UUID context fails closed. Worker discovery returns request/org IDs only, then per-item operations set explicit organization context. Pre-login lookups are exact secret/email capabilities without an organization context requirement.

RLS protects against accidentally unscoped queries, not a compromised backend that can impersonate context. Separate connection roles constrain auth/client/worker powers. Role selection is deployment configuration, not a user-settable flag. All operational tables force RLS, including explicit self/service policies for global account records; the evaluation schema denies runtime schema usage entirely. The temporary verification administrator is deliberately privileged and is never an application connection model.

## Source and value lifecycle

An occurrence key is unique within `(organization_id, intake_scope, idempotency_key)` and retains a versioned SHA-256 payload fingerprint. Same payload retries return the prior identity through the service's transaction; changed payloads conflict. The DDL provides uniqueness/fingerprint storage, not a generic HTTP retry handler. One source invoice is grouped by occurrence/document/source-record ID. Original file identity, source grouping, business invoice number and UUID are different. Byte-identical documents may be separate occurrences and suspected duplicates; there is no supplier/invoice-number uniqueness constraint.

`source_records` groups a logical source invoice or reference record. `source_rows.record_number` identifies the physical source row (CSV header counts as record 1); `claimed_line_number` retains the source's claim and can repeat. Header conflicts, repeated line numbers and reference-key conflicts remain rows/findings. Structural problems need not produce a usable typed line. The source invoice ID is raw `source_records.source_record_id`; normalized business identifiers use the `source_id` domain. Usable IDs are case-sensitive ASCII `A–Z a–z 0–9 - _ / .`, at most 256 characters. Names/descriptions/addresses have 4096-character capacity; raw values and email bodies preserve original evidence within intake file-size limits. Oversize values are classified, never silently truncated.

Typed versions preserve unsupported values with field classifications. Present, missing, malformed, excess-precision and unsupported classifications belong to the versioned adapter schema. Unknown usable values are NULL. Raw malformed/excess-precision/out-of-range text stays in source rows/findings, not a rounded numeric field. No zero default substitutes for missing tax/shipping/discount. Source-provided supplier/PO/line IDs are not confirmed FKs; versioned evidence links carry matching state and provenance. Identical reference rows count once in snapshot interpretation; conflicting rows remain unusable until reviewed. Item codes are retained on invoice and PO-line revisions.

| Numeric domain | Scale by value | Absolute capacity, exclusive | Sign |
| --- | --- | --- | --- |
| `app.qty` | 3 | `10^12` | Signed to preserve unsupported inputs |
| `app.price` | 4 | `10^12` | Signed to preserve unsupported inputs |
| `app.amount` | 2 | `10^16` | Signed to preserve unsupported inputs |

Domains use unconstrained NUMERIC plus finite, range and `value = trunc(value, scale)` checks; typmod rounding cannot make invalid input valid. Reject NaN/infinities. Redundant zeros are accepted. Positive-domain eligibility remains a rule, not a raw-storage constraint. Derived exact values are decimal strings in check JSON, not limited to stated-money input scale; round expected amounts only under the explicit rule version. JSON/HTTP decimal values are strings. Python Decimal context must be sized for these capacities and intermediate products by 048, rather than relying on a default precision that can round large products. These proposed capacities need 016/008 review.

Documents progress through staged/quarantined/validated/finalized or failure states. Validated/finalized storage identity cannot be rewritten. Runtime clients may insert only staged documents; scanning and safe parsing remain service responsibilities. Generated storage keys are never user filesystem paths. Database commit and file write are separate: stage, validate, finalize links atomically, retain visible failures and clean orphan files via `cleanup_after`.

Provenance retains cited source text and location plus separate normalized citation text. PDF boxes are optional; CSV record/column and positive PDF page are required; EML offsets are code points over decoded LF-canonical body. Derived provenance has snapshot/rule and input-citation associations. Subject associations use actual FKs. SQL validates location shape; adapters verify offsets, normalization, source support and optional box geometry. A location alone is not evidence support.

## Immutable context, checks and reviewer history

Case identity and line identity are stable; header/line revisions, reference versions, evidence-link observations, snapshots, requests, results, checks, issue observations, decisions and events are append-only. No parent deletion cascades away evidence. Mutable current pointers and dispatch metadata are separate from immutable payloads. Credential/user/membership/session/request state is intentionally mutable under controlled access.

Case input revision, batch context version, analysis request/execution and case concurrency version are independent. Changed inputs increment the case revision; changed shared context increments batch context and invalidates affected analyses. The initial conservative transaction invalidates all non-rejected cases in the small batch. Unchanged reruns reuse the same frozen context and input revision; queued/failed reruns do not invalidate an accepted current result. Active-request and accepted-result pointers are constrained to their own case and organization.

`batch_snapshots.composition` is a fully materialized versioned payload with arrays `registry`, `reference_records`, `receipts`, `links`, `findings` and object `completeness`. Registry entries contain stable case ID, input revision, invoice/supplier values and rejection state. Reference entries contain exact versioned values and logical keys; receipts include raw eligibility inputs and findings; links contain candidates/confirmation basis. Services validate the full schema before freezing. SQL checks required top-level shape and immutability, not business completeness. Never embed labels, expected candidates, family/split metadata or seeds. A snapshot hash supplements stored content; it does not replace it.

`snapshot_analyses` identifies a shared computation with snapshot, rule version and evaluator/execution identity. PO-line results are unique per execution/logical line/check; participations identify confirmed/potential/unbounded invoice demand. One 30-unit shortfall can affect two cases without becoming 60 units of exposure. Potential demand is not allocation, and no FIFO/reservation table exists. Per-case check execution states are separate from nullable completed results, issue category, processing and business outcome.

Issues retain a case/check/subject identity. Immutable observations record versioned scope content plus a fingerprint; resolutions point to a specific observation. Applicability compares current semantic scope and uncertainty, not request ID alone. Duplicate scope includes sorted candidate identities and material evidence; price scope includes compared values, rule and confirmed links. A new candidate changes scope; temporary uncertainty suspends an otherwise unchanged scope without deleting the decision, allowing applicability to return. SQL preserves these relationships and restricts resolution scopes to business issues; 040 implements applicability/authority and closure decisions. Unsupported/input issues require correction or rejection. Human resolutions do not change machine detection to pass.

Store `last_accepted_outcome` as history, `accepted_is_stale`, processing and `rejected_at` independently. Rejection takes precedence; stale historical clearance cannot be presented as current. The final public current-outcome representation remains 008 M7. No SQL outcome field authorizes payment.

## Transaction recipes and service responsibilities

Consistent order for case/context writes is batch row, then affected cases in stable UUID order, then requests/observations/decisions and events. Client verify/resend/revoke/finalize first locks its upload request. Claims lock workflow rows independently. Keep transactions short and commit before HTTP/model/file processing.

1. **Organization bootstrap:** authenticated verified global identity; create org and owner membership together. Registration later combines user/credential creation with this boundary, with generic conflict handling.
2. **Code resend/consume:** lock invitation; recheck expiry/revocation/completion/attempts; increase code generation without resetting attempts. Compare an invitation/generation-bound HMAC computed by trusted service code; store only verifier/key version. Successful consume and bounded session creation are atomic. Recipient/IP send limits use throttle events in the same transaction; delivery and auth timing behavior remain 029/030 tests.
3. **Client finalize:** authenticate request/session and lock request; check expiry/revocation and same-session idempotent receipt; require unique validated request-owned files within quotas; insert submission/file links, finalize documents, consume invitation and append audit together. `submitted_at` closes upload authority for every session. The submitting session retains receipt-only same-key retry until expiry; it cannot upload again. Revoke must lock request and revoke sessions before a competing finalize can commit. File writes stay outside this transaction.
4. **Correction/context change:** lock batch/case, require expected version, append revised values/provenance, increment revision/context, mark previous accepted analyses stale and persist new snapshots/requests plus dispatch entries atomically. Snapshot freeze sees a coherent registry, including rejected records and candidate links.
5. **Scoped decision:** check same-key/same-payload retry first, authenticate current membership and authority, lock batch/case and compare expected version. Append decision, issue scopes and evidence; derive case state and append event in one transaction. A zero-row expected-version update raises a conflict and rolls back every inserted effect. Rejection also invalidates shared demand context and schedules affected reevaluation; price-only resolution leaves quantity open. Functions do not grant workflow this authority.
6. **Import:** validate HTTP schema/citations/versions and derive outcome in application code, then call the reference import transaction. It locks batch then case, checks active request/case version/input revision/context/rejection, inserts one accepted or historical result, and atomically updates case/delivery/history for accepted results. Same result retry returns prior ID; changed payload conflicts. No late result overwrites rejection. SQL does not validate full model output or recompute reconciliation.
7. **Job execution:** enqueue same request/content idempotently; claim eligible work using SKIP LOCKED, persist attempt and token/generation/expiry, commit before work. Renew and finish require current unexpired lease. An expired final attempt becomes terminal. Transient retry classification/backoff/manual retry and model-cost bounds remain 045 implementation; durable node checkpointing and exactly-once execution are not claimed.

Queue/supplier/batch, chronological history, composite FK, request identity, dispatch eligibility and expired-lease indexes appear in reference SQL. No blanket JSONB GIN index is added without a query. State vocabulary uses checked text and remains subject to 008 interface alignment.

## 016 interface crosswalk and review gate

| Item | Design delivered | Alignment status |
| --- | --- | --- |
| M1 | Exact domains, explicit capacities, raw overflow/precision preservation | Proposed; 016/008 review pending |
| M2 | UUID/source/document/occurrence distinction, exact ID rules and conflict-preserving versions | Proposed; 016/008 namespace and lengths pending |
| M3 | Materialized immutable registry/reference/receipt/link snapshot | Proposed; 016 reproducibility review pending |
| M4 | Invoice/PO-line item-code columns | Delivered in reference SQL; owner alignment pending |
| M5 | Evaluation schema unavailable to runtime, no label FKs | Reference denial verified; 006/019 deployment and 042 publication pending |
| M6 | Stable issues, versioned scope/observations and decision associations | Storage verified; 016/040 applicability review pending |
| M7 | Separate processing, check execution/result, issue category and accepted history | 008 enum/current stale-outcome decision pending |
| M8 | FK-linked source locations, raw/normalized text and optional PDF boxes | Reference shape verified; 016/024/026 alignment pending |
| M9 | Scoped occurrence key plus payload fingerprint; one-time client submission | SQL uniqueness/finalization verified; 008/022/027 retry contract pending |
| R1 | Actor/authority/rationale/version/scope/evidence storage | 040 authority and runtime enforcement pending |
| O1/O3 | Raw TXT/EML preservation and versioned email interpretation | 024 owns supported layouts and adapter contracts |

No other owner has signed off these interfaces in this apply. 016 later recorded its own alignment against this storage in [contract §17.4–§17.5](../product/xSyncrAI-Fixture-Contract-v0.1.md#174-alignment-against-delivered-005006-storage-recorded-2026-10-29). The statuses above are 005's view at archive. 016's current decisions and its remaining 008 alignment are in that contract section; 016 remains In Progress. The user reviewed the ERD/DDL and requested archival on October 29, 2026. This closes the 005 review gate; cross-story alignment remains pending as listed above. Separate Alembic migration histories, passwords, deployed grants and full local orchestration belong to 006/007.

## Column dictionary

Generated from the PostgreSQL 18.6 catalog after the final fresh load. Types, nullability, defaults and constraints describe executable reference SQL. Domain checks live in `002-app.sql`. JSONB bodies are versioned service contracts. `created_at` is insertion time, not a document business date. No implicit cascading deletes are used.

### app.account_tokens

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `user_id` | `uuid` | No | — |
| `purpose` | `text` | No | — |
| `secret_digest` | `bytea` | No | — |
| `expires_at` | `timestamp with time zone` | No | — |
| `consumed_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((expires_at > created_at))`
- `NOT NULL created_at`
- `NOT NULL expires_at`
- `NOT NULL id`
- `PRIMARY KEY (id)`
- `CHECK ((purpose = ANY (ARRAY['verify_email'::text, 'reset_password'::text])))`
- `NOT NULL purpose`
- `CHECK ((octet_length(secret_digest) = 32))`
- `UNIQUE (secret_digest)`
- `NOT NULL secret_digest`
- `FOREIGN KEY (user_id) REFERENCES app.users(id)`
- `NOT NULL user_id`

### app.analysis_deliveries

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `state` | `text` | No | 'pending'::text |
| `attempts` | `integer` | No | 0 |
| `next_attempt_at` | `timestamp with time zone` | No | clock_timestamp() |
| `last_error` | `text` | Yes | — |
| `lease_token` | `uuid` | Yes | — |
| `lease_expires_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((attempts >= 0))`
- `NOT NULL attempts`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL next_attempt_at`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.analysis_requests(organization_id, id)`
- `PRIMARY KEY (id)`
- `UNIQUE (request_id)`
- `NOT NULL request_id`
- `CHECK ((state = ANY (ARRAY['pending'::text, 'submitted'::text, 'imported'::text, 'failed'::text])))`
- `NOT NULL state`

### app.analysis_requests

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `case_revision_id` | `uuid` | No | — |
| `snapshot_analysis_id` | `uuid` | No | — |
| `idempotency_key` | `text` | No | — |
| `input_payload` | `jsonb` | No | — |
| `input_fingerprint` | `app.fingerprint` | No | — |
| `schema_version` | `text` | No | — |
| `business_pack_id` | `text` | No | — |
| `pack_version` | `text` | No | — |
| `expected_case_version` | `bigint` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL batch_id`
- `NOT NULL business_pack_id`
- `NOT NULL case_id`
- `NOT NULL case_revision_id`
- `NOT NULL created_at`
- `CHECK ((expected_case_version > 0))`
- `NOT NULL expected_case_version`
- `NOT NULL id`
- `NOT NULL idempotency_key`
- `NOT NULL input_fingerprint`
- `NOT NULL input_payload`
- `FOREIGN KEY (organization_id, batch_id, case_id) REFERENCES app.cases(organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, batch_id, snapshot_analysis_id) REFERENCES app.snapshot_analyses(organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, case_id, case_revision_id) REFERENCES app.case_revisions(organization_id, case_id, id)`
- `UNIQUE (organization_id, case_id, id)`
- `UNIQUE (organization_id, case_id, idempotency_key)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `NOT NULL pack_version`
- `PRIMARY KEY (id)`
- `NOT NULL schema_version`
- `NOT NULL snapshot_analysis_id`

### app.analysis_results

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `payload` | `jsonb` | No | — |
| `result_fingerprint` | `app.fingerprint` | No | — |
| `disposition` | `text` | No | — |
| `model_version` | `text` | Yes | — |
| `prompt_version` | `text` | Yes | — |
| `graph_version` | `text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL created_at`
- `CHECK ((disposition = ANY (ARRAY['accepted'::text, 'historical'::text, 'invalid'::text])))`
- `NOT NULL disposition`
- `NOT NULL id`
- `UNIQUE (organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, request_id) REFERENCES app.analysis_requests(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `NOT NULL payload`
- `PRIMARY KEY (id)`
- `UNIQUE (request_id)`
- `NOT NULL request_id`
- `NOT NULL result_fingerprint`

### app.audit_events

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | Yes | — |
| `actor_kind` | `text` | No | — |
| `user_id` | `uuid` | Yes | — |
| `upload_session_id` | `uuid` | Yes | — |
| `service_name` | `text` | Yes | — |
| `event_type` | `text` | No | — |
| `correlation_id` | `uuid` | No | — |
| `metadata` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((actor_kind = ANY (ARRAY['owner'::text, 'client'::text, 'service'::text, 'anonymous'::text])))`
- `NOT NULL actor_kind`
- `CHECK ((((actor_kind = 'owner'::text) AND (user_id IS NOT NULL)) OR ((actor_kind = 'client'::text) AND (upload_session_id IS NOT NULL) AND (organization_id IS NOT NULL)) OR ((actor_kind = 'service'::text) AND (service_name IS NOT NULL)) OR (actor_kind = 'anonymous'::text)))`
- `NOT NULL correlation_id`
- `NOT NULL created_at`
- `NOT NULL event_type`
- `NOT NULL id`
- `NOT NULL metadata`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `FOREIGN KEY (organization_id, upload_session_id) REFERENCES app.upload_sessions(organization_id, id)`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (user_id) REFERENCES app.users(id)`

### app.batch_snapshots

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `context_version` | `bigint` | No | — |
| `schema_version` | `text` | No | — |
| `composition` | `jsonb` | No | — |
| `content_fingerprint` | `app.fingerprint` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL batch_id`
- `CHECK ((jsonb_typeof(composition) = 'object'::text))`
- `NOT NULL composition`
- `NOT NULL content_fingerprint`
- `CHECK ((context_version > 0))`
- `NOT NULL context_version`
- `NOT NULL created_at`
- `NOT NULL id`
- `UNIQUE (organization_id, batch_id, context_version)`
- `FOREIGN KEY (organization_id, batch_id) REFERENCES app.batches(organization_id, id)`
- `UNIQUE (organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `NOT NULL schema_version`
- `CHECK (((composition ?& ARRAY['registry'::text, 'reference_records'::text, 'receipts'::text, 'links'::text, 'findings'::text, 'completeness'::text]) AND (jsonb_typeof((composition -> 'registry'::text)) = 'array'::text) AND (jsonb_typeof((composition -> 'reference_records'::text)) = 'array'::text) AND (jsonb_typeof((composition -> 'receipts'::text)) = 'array'::text) AND (jsonb_typeof((composition -> 'links'::text)) = 'array'::text) AND (jsonb_typeof((composition -> 'findings'::text)) = 'array'::text) AND (jsonb_typeof((composition -> 'completeness'::text)) = 'object'::text)))`

### app.batches

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `name` | `app.short_text` | No | — |
| `state` | `text` | No | 'staging'::text |
| `context_version` | `bigint` | No | 1 |
| `created_by` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((context_version > 0))`
- `NOT NULL context_version`
- `NOT NULL created_at`
- `FOREIGN KEY (created_by) REFERENCES app.users(id)`
- `NOT NULL created_by`
- `NOT NULL id`
- `NOT NULL name`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `CHECK ((state = ANY (ARRAY['staging'::text, 'ready'::text, 'analyzing'::text, 'failed'::text])))`
- `NOT NULL state`

### app.case_decisions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `actor_id` | `uuid` | No | — |
| `kind` | `text` | No | — |
| `authority_basis` | `text` | No | — |
| `rationale` | `text` | No | — |
| `expected_version` | `bigint` | No | — |
| `idempotency_key` | `text` | No | — |
| `payload_fingerprint` | `app.fingerprint` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `FOREIGN KEY (actor_id) REFERENCES app.users(id)`
- `NOT NULL actor_id`
- `CHECK ((length(btrim(authority_basis)) > 0))`
- `NOT NULL authority_basis`
- `NOT NULL case_id`
- `NOT NULL created_at`
- `CHECK ((expected_version > 0))`
- `NOT NULL expected_version`
- `NOT NULL id`
- `NOT NULL idempotency_key`
- `CHECK ((kind = ANY (ARRAY['resolve'::text, 'reject'::text, 'request_more'::text])))`
- `NOT NULL kind`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `UNIQUE (organization_id, case_id, id)`
- `UNIQUE (organization_id, case_id, idempotency_key)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `NOT NULL payload_fingerprint`
- `PRIMARY KEY (id)`
- `CHECK ((length(btrim(rationale)) > 0))`
- `NOT NULL rationale`

### app.case_events

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `event_type` | `text` | No | — |
| `actor_id` | `uuid` | Yes | — |
| `request_id` | `uuid` | Yes | — |
| `decision_id` | `uuid` | Yes | — |
| `metadata` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `FOREIGN KEY (actor_id) REFERENCES app.users(id)`
- `NOT NULL case_id`
- `NOT NULL created_at`
- `NOT NULL event_type`
- `NOT NULL id`
- `NOT NULL metadata`
- `FOREIGN KEY (organization_id, case_id, decision_id) REFERENCES app.case_decisions(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `FOREIGN KEY (organization_id, case_id, request_id) REFERENCES app.analysis_requests(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`

### app.case_line_revisions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `case_revision_id` | `uuid` | No | — |
| `line_id` | `uuid` | No | — |
| `line_number` | `integer` | Yes | — |
| `po_line_number` | `integer` | Yes | — |
| `item_code` | `app.source_id` | Yes | — |
| `quantity` | `app.qty` | Yes | — |
| `unit` | `text` | Yes | — |
| `unit_price` | `app.price` | Yes | — |
| `line_amount` | `app.amount` | Yes | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL case_revision_id`
- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL line_id`
- `FOREIGN KEY (organization_id, case_id, case_revision_id) REFERENCES app.case_revisions(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, line_id) REFERENCES app.case_lines(organization_id, case_id, id)`
- `UNIQUE (organization_id, case_revision_id, line_id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`

### app.case_lines

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `source_row_id` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `UNIQUE (organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_row_id) REFERENCES app.source_rows(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL source_row_id`

### app.case_revisions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `revision` | `bigint` | No | — |
| `invoice_number` | `app.source_id` | Yes | — |
| `supplier_id` | `app.source_id` | Yes | — |
| `supplier_name` | `app.short_text` | Yes | — |
| `remit_to_address` | `app.short_text` | Yes | — |
| `po_number` | `app.source_id` | Yes | — |
| `invoice_date` | `date` | Yes | — |
| `currency` | `text` | Yes | — |
| `tax` | `app.amount` | Yes | — |
| `shipping` | `app.amount` | Yes | — |
| `discount` | `app.amount` | Yes | — |
| `invoice_total` | `app.amount` | Yes | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `changed_by` | `uuid` | Yes | — |
| `correction_reason` | `text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `FOREIGN KEY (changed_by) REFERENCES app.users(id)`
- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `UNIQUE (organization_id, case_id, id)`
- `UNIQUE (organization_id, case_id, revision)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `CHECK ((revision > 0))`
- `NOT NULL revision`

### app.cases

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `source_record_id` | `uuid` | No | — |
| `business_pack_id` | `text` | No | — |
| `pack_version` | `text` | No | — |
| `input_revision` | `bigint` | No | 1 |
| `version` | `bigint` | No | 1 |
| `processing` | `text` | No | 'not_started'::text |
| `last_accepted_outcome` | `text` | Yes | — |
| `rejected_at` | `timestamp with time zone` | Yes | — |
| `accepted_is_stale` | `boolean` | No | false |
| `active_request_id` | `uuid` | Yes | — |
| `accepted_result_id` | `uuid` | Yes | — |
| `confirmed_supplier_version_id` | `uuid` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `FOREIGN KEY (organization_id, id, accepted_result_id) REFERENCES app.analysis_results(organization_id, case_id, id) DEFERRABLE INITIALLY DEFERRED`
- `FOREIGN KEY (organization_id, id, active_request_id) REFERENCES app.analysis_requests(organization_id, case_id, id) DEFERRABLE INITIALLY DEFERRED`
- `NOT NULL accepted_is_stale`
- `NOT NULL batch_id`
- `NOT NULL business_pack_id`
- `NOT NULL created_at`
- `NOT NULL id`
- `CHECK ((input_revision > 0))`
- `NOT NULL input_revision`
- `CHECK ((last_accepted_outcome = ANY (ARRAY['pending'::text, 'awaiting_review'::text, 'auto_cleared'::text, 'human_resolved'::text])))`
- `FOREIGN KEY (organization_id, batch_id) REFERENCES app.batches(organization_id, id)`
- `UNIQUE (organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, confirmed_supplier_version_id) REFERENCES app.supplier_versions(organization_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_record_id) REFERENCES app.source_records(organization_id, id)`
- `UNIQUE (organization_id, source_record_id)`
- `NOT NULL pack_version`
- `PRIMARY KEY (id)`
- `CHECK ((processing = ANY (ARRAY['not_started'::text, 'queued'::text, 'running'::text, 'completed'::text, 'failed'::text])))`
- `NOT NULL processing`
- `NOT NULL source_record_id`
- `CHECK ((version > 0))`
- `NOT NULL version`

### app.check_participations

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `shared_check_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `line_id` | `uuid` | No | — |
| `demand_class` | `text` | No | — |
| `quantity` | `app.qty` | Yes | — |
| `uncertainty_scope` | `jsonb` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `CHECK ((((demand_class = 'unbounded'::text) AND (quantity IS NULL)) OR ((demand_class <> 'unbounded'::text) AND (quantity IS NOT NULL) AND ((quantity)::numeric > (0)::numeric))))`
- `NOT NULL created_at`
- `CHECK ((demand_class = ANY (ARRAY['confirmed'::text, 'potential'::text, 'unbounded'::text])))`
- `NOT NULL demand_class`
- `NOT NULL id`
- `NOT NULL line_id`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `FOREIGN KEY (organization_id, case_id, line_id) REFERENCES app.case_lines(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, shared_check_id) REFERENCES app.po_line_check_results(organization_id, id)`
- `UNIQUE (organization_id, shared_check_id, line_id, demand_class)`
- `PRIMARY KEY (id)`
- `NOT NULL shared_check_id`

### app.check_results

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `result_id` | `uuid` | No | — |
| `line_id` | `uuid` | Yes | — |
| `check_type` | `text` | No | — |
| `execution_state` | `text` | No | — |
| `result` | `text` | Yes | — |
| `reason_code` | `text` | Yes | — |
| `compared_values` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `CHECK (((execution_state = 'completed'::text) = (result IS NOT NULL)))`
- `NOT NULL check_type`
- `NOT NULL compared_values`
- `NOT NULL created_at`
- `CHECK ((execution_state = ANY (ARRAY['not_run'::text, 'pending'::text, 'processing_failed'::text, 'completed'::text])))`
- `NOT NULL execution_state`
- `NOT NULL id`
- `UNIQUE (organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, line_id) REFERENCES app.case_lines(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, result_id) REFERENCES app.analysis_results(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `UNIQUE NULLS NOT DISTINCT (organization_id, result_id, line_id, check_type)`
- `PRIMARY KEY (id)`
- `CHECK ((result = ANY (ARRAY['pass'::text, 'fail'::text, 'unable_to_evaluate'::text, 'not_applicable'::text])))`
- `NOT NULL result_id`

### app.client_submissions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `session_id` | `uuid` | No | — |
| `idempotency_key` | `text` | No | — |
| `payload_fingerprint` | `app.fingerprint` | No | — |
| `file_count` | `integer` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `CHECK (((file_count >= 1) AND (file_count <= 10)))`
- `NOT NULL file_count`
- `NOT NULL id`
- `NOT NULL idempotency_key`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.upload_requests(organization_id, id)`
- `UNIQUE (organization_id, request_id, id)`
- `UNIQUE (organization_id, request_id, idempotency_key)`
- `UNIQUE (organization_id, request_id)`
- `FOREIGN KEY (organization_id, request_id, session_id) REFERENCES app.upload_sessions(organization_id, request_id, id)`
- `NOT NULL payload_fingerprint`
- `PRIMARY KEY (id)`
- `NOT NULL request_id`
- `NOT NULL session_id`

### app.clients

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `name` | `app.short_text` | No | — |
| `email` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `NOT NULL email`
- `NOT NULL id`
- `NOT NULL name`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`

### app.decision_evidence

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `decision_id` | `uuid` | No | — |
| `provenance_id` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL created_at`
- `NOT NULL decision_id`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, case_id, decision_id) REFERENCES app.case_decisions(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, provenance_id) REFERENCES app.field_provenance(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL provenance_id`

### app.decision_scopes

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `decision_id` | `uuid` | No | — |
| `issue_id` | `uuid` | No | — |
| `observation_id` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL created_at`
- `NOT NULL decision_id`
- `NOT NULL id`
- `NOT NULL issue_id`
- `NOT NULL observation_id`
- `FOREIGN KEY (organization_id, case_id, decision_id) REFERENCES app.case_decisions(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, issue_id, observation_id) REFERENCES app.issue_observations(organization_id, case_id, issue_id, id)`
- `UNIQUE (organization_id, decision_id, issue_id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`

### app.documents

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `occurrence_id` | `uuid` | No | — |
| `storage_key` | `text` | No | — |
| `filename` | `app.short_text` | No | — |
| `content_hash` | `app.fingerprint` | Yes | — |
| `media_type` | `text` | Yes | — |
| `byte_count` | `bigint` | No | — |
| `state` | `text` | No | — |
| `failure_code` | `text` | Yes | — |
| `cleanup_after` | `timestamp with time zone` | Yes | — |
| `finalized_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK (((state = 'staged'::text) OR (CURRENT_USER <> 'xs_client'::name)))`
- `CHECK ((byte_count >= 0))`
- `NOT NULL byte_count`
- `NOT NULL created_at`
- `NOT NULL filename`
- `NOT NULL id`
- `NOT NULL occurrence_id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, occurrence_id) REFERENCES app.ingestion_occurrences(organization_id, id)`
- `PRIMARY KEY (id)`
- `CHECK ((state = ANY (ARRAY['staged'::text, 'quarantined'::text, 'validated'::text, 'failed'::text, 'finalized'::text])))`
- `NOT NULL state`
- `UNIQUE (storage_key)`
- `NOT NULL storage_key`

### app.email_versions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_record_id` | `uuid` | No | — |
| `schema_version` | `text` | No | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `sender_raw` | `text` | Yes | — |
| `date_raw` | `text` | Yes | — |
| `message_id_raw` | `text` | Yes | — |
| `recipient_raw` | `text` | Yes | — |
| `subject_raw` | `text` | Yes | — |
| `body_canonical` | `text` | No | — |
| `normalization_version` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL body_canonical`
- `CHECK ((jsonb_typeof(classifications) = 'object'::text))`
- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL normalization_version`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_record_id) REFERENCES app.source_records(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL schema_version`
- `NOT NULL source_record_id`

### app.evidence_links

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `line_id` | `uuid` | Yes | — |
| `supplier_version_id` | `uuid` | Yes | — |
| `po_version_id` | `uuid` | Yes | — |
| `po_line_version_id` | `uuid` | Yes | — |
| `receipt_version_id` | `uuid` | Yes | — |
| `email_version_id` | `uuid` | Yes | — |
| `state` | `text` | No | — |
| `method` | `text` | No | — |
| `confirmed_by` | `uuid` | Yes | — |
| `uncertainty` | `jsonb` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `CHECK ((num_nonnulls(supplier_version_id, po_version_id, po_line_version_id, receipt_version_id, email_version_id) = 1))`
- `FOREIGN KEY (confirmed_by) REFERENCES app.users(id)`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL method`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `FOREIGN KEY (organization_id, case_id, line_id) REFERENCES app.case_lines(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, email_version_id) REFERENCES app.email_versions(organization_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, po_line_version_id) REFERENCES app.purchase_order_line_versions(organization_id, id)`
- `FOREIGN KEY (organization_id, po_version_id) REFERENCES app.purchase_order_versions(organization_id, id)`
- `FOREIGN KEY (organization_id, receipt_version_id) REFERENCES app.receipt_line_versions(organization_id, id)`
- `FOREIGN KEY (organization_id, supplier_version_id) REFERENCES app.supplier_versions(organization_id, id)`
- `PRIMARY KEY (id)`
- `CHECK ((state = ANY (ARRAY['candidate'::text, 'confirmed'::text, 'rejected'::text])))`
- `NOT NULL state`

### app.field_provenance

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `document_id` | `uuid` | Yes | — |
| `source_row_id` | `uuid` | Yes | — |
| `case_revision_id` | `uuid` | Yes | — |
| `line_revision_id` | `uuid` | Yes | — |
| `evidence_link_id` | `uuid` | Yes | — |
| `check_result_id` | `uuid` | Yes | — |
| `shared_check_id` | `uuid` | Yes | — |
| `snapshot_id` | `uuid` | Yes | — |
| `rule_set_id` | `uuid` | Yes | — |
| `field_path` | `text` | No | — |
| `location_kind` | `text` | No | — |
| `record_number` | `integer` | Yes | — |
| `column_name` | `text` | Yes | — |
| `page` | `integer` | Yes | — |
| `bboxes` | `jsonb` | Yes | — |
| `header_name` | `text` | Yes | — |
| `char_start` | `integer` | Yes | — |
| `char_end` | `integer` | Yes | — |
| `text_raw` | `text` | Yes | — |
| `text_normalized` | `text` | Yes | — |
| `method` | `text` | No | — |
| `uncertainty` | `jsonb` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((num_nonnulls(source_row_id, case_revision_id, line_revision_id, evidence_link_id, check_result_id, shared_check_id) >= 1))`
- `CHECK (((((location_kind = 'csv'::text) AND (document_id IS NOT NULL) AND (record_number > 0) AND (column_name IS NOT NULL) AND (text_raw IS NOT NULL)) OR ((location_kind = 'pdf'::text) AND (document_id IS NOT NULL) AND (page > 0) AND (text_raw IS NOT NULL)) OR ((location_kind = 'eml_header'::text) AND (document_id IS NOT NULL) AND (header_name IS NOT NULL) AND (text_raw IS NOT NULL)) OR ((location_kind = 'eml_body'::text) AND (document_id IS NOT NULL) AND (char_start >= 0) AND (char_end > char_start) AND (text_raw IS NOT NULL)) OR ((location_kind = 'derived'::text) AND (snapshot_id IS NOT NULL) AND (rule_set_id IS NOT NULL))) IS TRUE))`
- `NOT NULL created_at`
- `NOT NULL field_path`
- `NOT NULL id`
- `CHECK ((location_kind = ANY (ARRAY['csv'::text, 'pdf'::text, 'eml_header'::text, 'eml_body'::text, 'derived'::text])))`
- `NOT NULL location_kind`
- `NOT NULL method`
- `FOREIGN KEY (organization_id, case_revision_id) REFERENCES app.case_revisions(organization_id, id)`
- `FOREIGN KEY (organization_id, check_result_id) REFERENCES app.check_results(organization_id, id)`
- `FOREIGN KEY (organization_id, document_id) REFERENCES app.documents(organization_id, id)`
- `FOREIGN KEY (organization_id, evidence_link_id) REFERENCES app.evidence_links(organization_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `FOREIGN KEY (organization_id, line_revision_id) REFERENCES app.case_line_revisions(organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, rule_set_id) REFERENCES app.rule_sets(organization_id, id)`
- `FOREIGN KEY (organization_id, shared_check_id) REFERENCES app.po_line_check_results(organization_id, id)`
- `FOREIGN KEY (organization_id, snapshot_id) REFERENCES app.batch_snapshots(organization_id, id)`
- `FOREIGN KEY (organization_id, source_row_id) REFERENCES app.source_rows(organization_id, id)`
- `PRIMARY KEY (id)`

### app.ingestion_occurrences

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `intake_scope` | `text` | No | — |
| `idempotency_key` | `text` | No | — |
| `payload_fingerprint` | `app.fingerprint` | No | — |
| `request_id` | `uuid` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL batch_id`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL idempotency_key`
- `NOT NULL intake_scope`
- `FOREIGN KEY (organization_id, batch_id) REFERENCES app.batches(organization_id, id)`
- `UNIQUE (organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, batch_id, request_id) REFERENCES app.upload_requests(organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `UNIQUE (organization_id, intake_scope, idempotency_key)`
- `NOT NULL organization_id`
- `NOT NULL payload_fingerprint`
- `PRIMARY KEY (id)`

### app.issue_observations

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `issue_id` | `uuid` | No | — |
| `check_result_id` | `uuid` | No | — |
| `scope_fingerprint` | `app.fingerprint` | No | — |
| `scope_version` | `text` | No | — |
| `scope_content` | `jsonb` | No | — |
| `uncertain` | `boolean` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `NOT NULL check_result_id`
- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL issue_id`
- `FOREIGN KEY (organization_id, case_id, check_result_id) REFERENCES app.check_results(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, issue_id) REFERENCES app.issues(organization_id, case_id, id)`
- `UNIQUE (organization_id, case_id, issue_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `NOT NULL scope_content`
- `NOT NULL scope_fingerprint`
- `NOT NULL scope_version`
- `NOT NULL uncertain`

### app.issues

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `line_id` | `uuid` | Yes | — |
| `check_type` | `text` | No | — |
| `subject_key` | `text` | No | — |
| `category` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL case_id`
- `CHECK ((category = ANY (ARRAY['business'::text, 'input'::text, 'unsupported'::text])))`
- `NOT NULL category`
- `NOT NULL check_type`
- `NOT NULL created_at`
- `NOT NULL id`
- `UNIQUE (organization_id, case_id, check_type, subject_key)`
- `FOREIGN KEY (organization_id, case_id) REFERENCES app.cases(organization_id, id)`
- `UNIQUE (organization_id, case_id, id)`
- `FOREIGN KEY (organization_id, case_id, line_id) REFERENCES app.case_lines(organization_id, case_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `NOT NULL subject_key`

### app.mail_throttle_events

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `recipient_digest` | `bytea` | No | — |
| `ip_digest` | `bytea` | No | — |
| `event_kind` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `CHECK ((event_kind = ANY (ARRAY['code_send'::text, 'verify_failure'::text, 'login_failure'::text, 'recovery'::text])))`
- `NOT NULL event_kind`
- `NOT NULL id`
- `NOT NULL ip_digest`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.upload_requests(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL recipient_digest`
- `NOT NULL request_id`

### app.memberships

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `user_id` | `uuid` | No | — |
| `role` | `text` | No | — |
| `revoked_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `UNIQUE (organization_id, user_id)`
- `PRIMARY KEY (id)`
- `CHECK ((role = ANY (ARRAY['owner'::text, 'reviewer'::text, 'viewer'::text])))`
- `NOT NULL role`
- `FOREIGN KEY (user_id) REFERENCES app.users(id)`
- `NOT NULL user_id`

### app.organizations

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `name` | `app.short_text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `NOT NULL id`
- `NOT NULL name`
- `PRIMARY KEY (id)`

### app.owner_sessions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `user_id` | `uuid` | No | — |
| `secret_digest` | `bytea` | No | — |
| `credential_version` | `bigint` | No | — |
| `expires_at` | `timestamp with time zone` | No | — |
| `revoked_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((expires_at > created_at))`
- `NOT NULL created_at`
- `CHECK ((credential_version > 0))`
- `NOT NULL credential_version`
- `NOT NULL expires_at`
- `NOT NULL id`
- `PRIMARY KEY (id)`
- `CHECK ((octet_length(secret_digest) = 32))`
- `UNIQUE (secret_digest)`
- `NOT NULL secret_digest`
- `FOREIGN KEY (user_id) REFERENCES app.users(id)`
- `NOT NULL user_id`

### app.po_line_check_results

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `snapshot_analysis_id` | `uuid` | No | — |
| `po_line_key` | `text` | No | — |
| `check_type` | `text` | No | — |
| `execution_state` | `text` | No | — |
| `result` | `text` | Yes | — |
| `reason_code` | `text` | Yes | — |
| `compared_values` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK (((execution_state = 'completed'::text) = (result IS NOT NULL)))`
- `NOT NULL check_type`
- `NOT NULL compared_values`
- `NOT NULL created_at`
- `CHECK ((execution_state = ANY (ARRAY['not_run'::text, 'pending'::text, 'processing_failed'::text, 'completed'::text])))`
- `NOT NULL execution_state`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `UNIQUE (organization_id, snapshot_analysis_id, po_line_key, check_type)`
- `FOREIGN KEY (organization_id, snapshot_analysis_id) REFERENCES app.snapshot_analyses(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL po_line_key`
- `CHECK ((result = ANY (ARRAY['pass'::text, 'fail'::text, 'unable_to_evaluate'::text, 'not_applicable'::text])))`
- `NOT NULL snapshot_analysis_id`

### app.provenance_inputs

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `derived_id` | `uuid` | No | — |
| `input_id` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((derived_id <> input_id))`
- `NOT NULL created_at`
- `NOT NULL derived_id`
- `NOT NULL id`
- `NOT NULL input_id`
- `FOREIGN KEY (organization_id, derived_id) REFERENCES app.field_provenance(organization_id, id)`
- `UNIQUE (organization_id, derived_id, input_id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `FOREIGN KEY (organization_id, input_id) REFERENCES app.field_provenance(organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`

### app.purchase_order_line_versions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `po_version_id` | `uuid` | No | — |
| `source_row_id` | `uuid` | No | — |
| `po_line_number` | `integer` | Yes | — |
| `item_code` | `app.source_id` | Yes | — |
| `description` | `app.short_text` | Yes | — |
| `ordered_quantity` | `app.qty` | Yes | — |
| `unit` | `text` | Yes | — |
| `unit_price` | `app.price` | Yes | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, po_version_id) REFERENCES app.purchase_order_versions(organization_id, id)`
- `FOREIGN KEY (organization_id, source_row_id) REFERENCES app.source_rows(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL po_version_id`
- `NOT NULL source_row_id`

### app.purchase_order_versions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_record_id` | `uuid` | No | — |
| `schema_version` | `text` | No | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `po_number` | `app.source_id` | Yes | — |
| `supplier_id` | `app.source_id` | Yes | — |
| `po_date` | `date` | Yes | — |
| `currency` | `text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((jsonb_typeof(classifications) = 'object'::text))`
- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_record_id) REFERENCES app.source_records(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL schema_version`
- `NOT NULL source_record_id`

### app.receipt_line_versions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_row_id` | `uuid` | No | — |
| `receipt_id` | `app.source_id` | Yes | — |
| `receipt_line_id` | `integer` | Yes | — |
| `receipt_date` | `date` | Yes | — |
| `supplier_id` | `app.source_id` | Yes | — |
| `po_number` | `app.source_id` | Yes | — |
| `po_line_number` | `integer` | Yes | — |
| `item_code` | `app.source_id` | Yes | — |
| `received_quantity` | `app.qty` | Yes | — |
| `unit` | `text` | Yes | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_row_id) REFERENCES app.source_rows(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL source_row_id`

### app.rule_sets

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `business_pack_id` | `text` | No | — |
| `pack_version` | `text` | No | — |
| `rule_version` | `text` | No | — |
| `definition` | `jsonb` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL business_pack_id`
- `NOT NULL created_at`
- `NOT NULL definition`
- `NOT NULL id`
- `UNIQUE (organization_id, business_pack_id, pack_version, rule_version)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `NOT NULL pack_version`
- `PRIMARY KEY (id)`
- `NOT NULL rule_version`

### app.snapshot_analyses

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `snapshot_id` | `uuid` | No | — |
| `rule_set_id` | `uuid` | No | — |
| `execution_key` | `text` | No | — |
| `evaluator_version` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL batch_id`
- `NOT NULL created_at`
- `NOT NULL evaluator_version`
- `NOT NULL execution_key`
- `NOT NULL id`
- `UNIQUE (organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, batch_id, snapshot_id) REFERENCES app.batch_snapshots(organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, rule_set_id) REFERENCES app.rule_sets(organization_id, id)`
- `UNIQUE (organization_id, snapshot_id, execution_key)`
- `PRIMARY KEY (id)`
- `NOT NULL rule_set_id`
- `NOT NULL snapshot_id`

### app.source_findings

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_row_id` | `uuid` | No | — |
| `field_path` | `text` | Yes | — |
| `category` | `text` | No | — |
| `code` | `text` | No | — |
| `raw_value` | `text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((category = ANY (ARRAY['input'::text, 'unsupported'::text, 'structure'::text])))`
- `NOT NULL category`
- `NOT NULL code`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_row_id) REFERENCES app.source_rows(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL source_row_id`

### app.source_records

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `document_id` | `uuid` | No | — |
| `record_kind` | `text` | No | — |
| `source_record_id` | `text` | No | — |
| `schema_version` | `text` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `NOT NULL document_id`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, document_id) REFERENCES app.documents(organization_id, id)`
- `UNIQUE (organization_id, document_id, source_record_id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `CHECK ((record_kind = ANY (ARRAY['invoice'::text, 'supplier'::text, 'po'::text, 'receipt'::text, 'email'::text])))`
- `NOT NULL record_kind`
- `NOT NULL schema_version`
- `NOT NULL source_record_id`

### app.source_rows

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_record_id` | `uuid` | No | — |
| `record_number` | `integer` | No | — |
| `claimed_line_number` | `text` | Yes | — |
| `payload_raw` | `text` | No | — |
| `fields_raw` | `jsonb` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `CHECK ((jsonb_typeof(fields_raw) = 'object'::text))`
- `NOT NULL fields_raw`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_record_id) REFERENCES app.source_records(organization_id, id)`
- `UNIQUE (organization_id, source_record_id, record_number)`
- `NOT NULL payload_raw`
- `PRIMARY KEY (id)`
- `CHECK ((record_number > 0))`
- `NOT NULL record_number`
- `NOT NULL source_record_id`

### app.submission_files

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `submission_id` | `uuid` | No | — |
| `document_id` | `uuid` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `NOT NULL document_id`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, document_id) REFERENCES app.documents(organization_id, id)`
- `UNIQUE (organization_id, document_id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.upload_requests(organization_id, id)`
- `FOREIGN KEY (organization_id, request_id, submission_id) REFERENCES app.client_submissions(organization_id, request_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL request_id`
- `NOT NULL submission_id`

### app.supplier_versions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `source_record_id` | `uuid` | No | — |
| `schema_version` | `text` | No | — |
| `classifications` | `jsonb` | No | '{}'::jsonb |
| `supplier_id` | `app.source_id` | Yes | — |
| `supplier_name` | `app.short_text` | Yes | — |
| `email_domain` | `app.short_text` | Yes | — |
| `remit_to_address` | `app.short_text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((jsonb_typeof(classifications) = 'object'::text))`
- `NOT NULL classifications`
- `NOT NULL created_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, source_record_id) REFERENCES app.source_records(organization_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL schema_version`
- `NOT NULL source_record_id`

### app.upload_challenges

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `generation` | `integer` | No | — |
| `code_verifier` | `bytea` | No | — |
| `key_version` | `text` | No | — |
| `expires_at` | `timestamp with time zone` | No | — |
| `consumed_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((expires_at > created_at))`
- `CHECK ((octet_length(code_verifier) = 32))`
- `NOT NULL code_verifier`
- `NOT NULL created_at`
- `NOT NULL expires_at`
- `CHECK ((generation > 0))`
- `NOT NULL generation`
- `NOT NULL id`
- `NOT NULL key_version`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.upload_requests(organization_id, id)`
- `UNIQUE (organization_id, request_id, generation)`
- `PRIMARY KEY (id)`
- `NOT NULL request_id`

### app.upload_requests

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `batch_id` | `uuid` | No | — |
| `client_id` | `uuid` | No | — |
| `created_by` | `uuid` | No | — |
| `destination_email` | `text` | No | — |
| `secret_digest` | `bytea` | No | — |
| `expires_at` | `timestamp with time zone` | No | — |
| `revoked_at` | `timestamp with time zone` | Yes | — |
| `submitted_at` | `timestamp with time zone` | Yes | — |
| `failed_attempts` | `integer` | No | 0 |
| `code_generation` | `integer` | No | 0 |
| `last_sent_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL batch_id`
- `CHECK ((expires_at > created_at))`
- `NOT NULL client_id`
- `CHECK ((code_generation >= 0))`
- `NOT NULL code_generation`
- `NOT NULL created_at`
- `FOREIGN KEY (created_by) REFERENCES app.users(id)`
- `NOT NULL created_by`
- `NOT NULL destination_email`
- `NOT NULL expires_at`
- `CHECK (((failed_attempts >= 0) AND (failed_attempts <= 5)))`
- `NOT NULL failed_attempts`
- `NOT NULL id`
- `FOREIGN KEY (organization_id, batch_id) REFERENCES app.batches(organization_id, id)`
- `UNIQUE (organization_id, batch_id, id)`
- `FOREIGN KEY (organization_id, client_id) REFERENCES app.clients(organization_id, id)`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `PRIMARY KEY (id)`
- `CHECK ((octet_length(secret_digest) = 32))`
- `UNIQUE (secret_digest)`
- `NOT NULL secret_digest`

### app.upload_sessions

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `secret_digest` | `bytea` | No | — |
| `expires_at` | `timestamp with time zone` | No | — |
| `revoked_at` | `timestamp with time zone` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((expires_at > created_at))`
- `NOT NULL created_at`
- `NOT NULL expires_at`
- `NOT NULL id`
- `FOREIGN KEY (organization_id) REFERENCES app.organizations(id)`
- `UNIQUE (organization_id, id)`
- `NOT NULL organization_id`
- `FOREIGN KEY (organization_id, request_id) REFERENCES app.upload_requests(organization_id, id)`
- `UNIQUE (organization_id, request_id, id)`
- `PRIMARY KEY (id)`
- `NOT NULL request_id`
- `CHECK ((octet_length(secret_digest) = 32))`
- `UNIQUE (secret_digest)`
- `NOT NULL secret_digest`

### app.user_credentials

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `user_id` | `uuid` | No | — |
| `kind` | `text` | No | — |
| `password_hash` | `text` | Yes | — |
| `provider` | `text` | Yes | — |
| `provider_subject` | `text` | Yes | — |
| `version` | `bigint` | No | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((((kind = 'password'::text) AND (password_hash IS NOT NULL) AND (provider IS NULL) AND (provider_subject IS NULL)) OR ((kind = 'provider'::text) AND (password_hash IS NULL) AND (provider IS NOT NULL) AND (provider_subject IS NOT NULL))))`
- `NOT NULL created_at`
- `NOT NULL id`
- `CHECK ((kind = ANY (ARRAY['password'::text, 'provider'::text])))`
- `NOT NULL kind`
- `PRIMARY KEY (id)`
- `UNIQUE (provider, provider_subject)`
- `FOREIGN KEY (user_id) REFERENCES app.users(id)`
- `UNIQUE (user_id, kind)`
- `NOT NULL user_id`
- `CHECK ((version > 0))`
- `NOT NULL version`

### app.users

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `email_display` | `text` | No | — |
| `email_key` | `text` | No | — |
| `display_name` | `app.short_text` | No | — |
| `verified_at` | `timestamp with time zone` | Yes | — |
| `disabled_at` | `timestamp with time zone` | Yes | — |
| `credential_version` | `bigint` | No | 1 |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `NOT NULL created_at`
- `CHECK ((credential_version > 0))`
- `NOT NULL credential_version`
- `NOT NULL display_name`
- `NOT NULL email_display`
- `CHECK (((email_key = lower(btrim(email_key))) AND ((length(email_key) >= 3) AND (length(email_key) <= 320))))`
- `UNIQUE (email_key)`
- `NOT NULL email_key`
- `NOT NULL id`
- `PRIMARY KEY (id)`

### evaluation.labels

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `dataset_id` | `uuid` | No | — |
| `case_ref` | `uuid` | No | — |
| `expected` | `jsonb` | No | — |

Constraints:

- `NOT NULL case_ref`
- `FOREIGN KEY (dataset_id) REFERENCES evaluation.sealed_datasets(id)`
- `NOT NULL dataset_id`
- `NOT NULL expected`
- `NOT NULL id`
- `PRIMARY KEY (id)`

### evaluation.sealed_datasets

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `version` | `text` | No | — |
| `manifest` | `jsonb` | No | — |
| `seed_digest` | `bytea` | No | — |
| `frozen_at` | `timestamp with time zone` | No | — |

Constraints:

- `NOT NULL frozen_at`
- `NOT NULL id`
- `NOT NULL manifest`
- `PRIMARY KEY (id)`
- `NOT NULL seed_digest`
- `UNIQUE (version)`
- `NOT NULL version`

### workflow.job_attempts

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `job_id` | `uuid` | No | — |
| `attempt_number` | `integer` | No | — |
| `lease_token` | `uuid` | No | — |
| `started_at` | `timestamp with time zone` | No | — |
| `ended_at` | `timestamp with time zone` | Yes | — |
| `error_code` | `text` | Yes | — |

Constraints:

- `CHECK ((attempt_number > 0))`
- `NOT NULL attempt_number`
- `NOT NULL id`
- `UNIQUE (job_id, attempt_number)`
- `FOREIGN KEY (job_id) REFERENCES workflow.jobs(id)`
- `NOT NULL job_id`
- `NOT NULL lease_token`
- `PRIMARY KEY (id)`
- `NOT NULL started_at`

### workflow.jobs

| Column | SQL type | Nullable | Default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | — |
| `request_id` | `uuid` | No | — |
| `organization_id` | `uuid` | No | — |
| `case_id` | `uuid` | No | — |
| `input_payload` | `jsonb` | No | — |
| `input_fingerprint` | `text` | No | — |
| `schema_version` | `text` | No | — |
| `business_pack_id` | `text` | No | — |
| `pack_version` | `text` | No | — |
| `state` | `text` | No | 'queued'::text |
| `available_at` | `timestamp with time zone` | No | clock_timestamp() |
| `attempt_count` | `integer` | No | 0 |
| `attempt_limit` | `integer` | No | 3 |
| `lease_token` | `uuid` | Yes | — |
| `lease_generation` | `bigint` | No | 0 |
| `lease_expires_at` | `timestamp with time zone` | Yes | — |
| `progress` | `jsonb` | Yes | — |
| `result` | `jsonb` | Yes | — |
| `terminal_error` | `text` | Yes | — |
| `created_at` | `timestamp with time zone` | No | clock_timestamp() |

Constraints:

- `CHECK ((attempt_count >= 0))`
- `NOT NULL attempt_count`
- `NOT NULL attempt_limit`
- `NOT NULL available_at`
- `NOT NULL business_pack_id`
- `NOT NULL case_id`
- `CHECK (((attempt_limit > 0) AND (attempt_count <= attempt_limit)))`
- `CHECK (((state <> 'running'::text) OR ((lease_token IS NOT NULL) AND (lease_expires_at IS NOT NULL))))`
- `NOT NULL created_at`
- `NOT NULL id`
- `CHECK ((input_fingerprint ~ '^[0-9a-f]{64}$'::text))`
- `NOT NULL input_fingerprint`
- `NOT NULL input_payload`
- `CHECK ((lease_generation >= 0))`
- `NOT NULL lease_generation`
- `NOT NULL organization_id`
- `NOT NULL pack_version`
- `PRIMARY KEY (id)`
- `UNIQUE (request_id)`
- `NOT NULL request_id`
- `NOT NULL schema_version`
- `CHECK ((state = ANY (ARRAY['queued'::text, 'running'::text, 'completed'::text, 'failed'::text])))`
- `NOT NULL state`

