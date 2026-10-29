# Design

## Context

See [proposal.md](proposal.md) for motivation and story mapping. Current `backend/` and `agentic-workflow/` implement the credential-free diagnostic only; their dependency manifests contain neither database drivers nor SQLAlchemy/Alembic. No existing persistence schema needs migration. A manually started local PostgreSQL 18.6 container is development infrastructure, not completion of 006 or 007.

Inputs are the maintained [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [accounts/intake design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), [fixture contract](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), its [manifest](../../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md), and the active 016 specifications. Their fixture policies do not become general product policy through DDL.

## Goals / Non-Goals

**Goals:** Produce a reviewable model and executable reference DDL with concrete keys, decimal bounds, RLS/grants, immutable history, indexes and transaction recipes. Let 006 translate the design into separate Alembic histories without inventing ownership or losing raw evidence.

**Non-Goals:** Install database libraries; deploy to the existing `xsyncrai` database; implement auth, adapters, reconciliation, queues or UI; create team administration; implement another Business Pack, general policy editor or LangGraph checkpointing. SQL verification fixtures exercise storage invariants, not full service behavior.

## Decisions

### D1. Confirmed choices and proposed defaults

Confirmed by the user: raw records separated from typed business interpretations; organization-scoped relationships plus application authorization and RLS; global users with one email identity across organizations and independent memberships; application users do not need PostgreSQL logins. Existing project constraints retain app/workflow ownership and no payment authority.

The remaining details below are proposed design defaults for review, not owner alignment already obtained. 005 apply authors the concrete ERD/data dictionary and reference SQL to this design; changes that alter these contracts require updating the plan, not silent implementation drift.

### D2. Ownership and deliverable layout

One database, `app` and `workflow` schemas. Add a restricted `evaluation` schema for evaluation-only records; neither runtime receives schema usage or table access. No cross-service or evaluation foreign keys; references are UUIDs plus versioned contracts. Evaluation tooling reads approved operational results through a separate read-only capability and joins labels after processing. The application may read a separate allowlisted published-summary projection that contains no sealed labels, families, seeds or mappings; 019/042 define publication and endpoint authorization.

005 apply delivers:

- `docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md`: ownership matrix, ERD, complete column dictionary, constraints/indexes, transaction recipes, lifecycle and 016 crosswalk.
- `docs/architecture/ddl/README.md`: ordered execution, isolated verification and explicit non-migration status.
- `docs/architecture/ddl/001-ownership.sql`, `002-app.sql`, `003-workflow.sql`, `004-access.sql`: reference role/schema, table/domain and policy/grant definitions, with no real passwords.
- `docs/architecture/ddl/verify.sql`: meaningful positive/negative invariant checks with rollback and expected-failure handling.

Reconcile the architecture's generic `reference_records` and `app.evaluation_runs` suggestions to this typed/reference and restricted-evaluation design during apply. Update account documentation with global identity/memberships without choosing 009's onboarding flow. No current scaffold spec changes are needed.

### D3. Identity and tenant relationships

UUID primary keys; use application-generated UUIDs and explicit `TIMESTAMPTZ` creation/event timestamps, `DATE` business dates, positive integer revisions and `BIGINT` byte counts. Tenant tables carry non-null `organization_id`, a candidate key `(organization_id, id)` and composite FKs for tenant-owned relationships. Global users are the deliberate exception; a membership references a global user and its organization. Do not store another global user/profile copy for each workspace.

`users` holds display email, normalized email key, display name, verification and disabled state. `user_credentials` holds user ID, credential kind, password hash or provider/subject identifiers and credential version; never plaintext. `memberships` has unique `(organization_id, user_id)`, role and revocation state. An initially small role vocabulary supports owner/reviewer/viewer membership without implementing invitation/admin UI. Authorization semantics remain owned by 009/013/040.

Proposed email key v1: validate a supported mailbox, trim surrounding input whitespace and lowercase the address for uniqueness; preserve original display form, never remove dots or plus tags. This is an application identity convention, not a claim about SMTP local-part equivalence. 009 reviews accepted address forms and normalization before registration implementation. Changing it requires collision review, not automatic account merging.

Owner sessions and verification/reset tokens belong to the global user; session expiry/revocation and secret digest are first-class columns. Password recovery invalidates old sessions through a credential/session version or explicit revocations. Avoid cascaded deletes of identities that authored audit; disabling users/revoking memberships preserves history. Global account/login data is not tenant business data and needs separate self/service access, not a fabricated organization ID.

Alternative: one user row or PostgreSQL login per organization — rejected because login/recovery and organization revocation would become conflated.

### D4. RLS and service access paths

Use separate non-login schema owners and non-owner runtime roles; runtime roles have no `SUPERUSER`, `BYPASSRLS`, schema creation or role-switch privilege. Enable and force RLS on tenant business tables; apply both `USING` and `WITH CHECK`. Revoke unintended PUBLIC schema/function privileges and use fixed trusted search paths for privileged functions.

Policies distinguish these paths:

| Path | Context and permitted access |
| --- | --- |
| Owner HTTP unit of work | Server-authenticated user ID and selected organization; active membership checked independently of submitted IDs; role checked for mutations |
| Client upload | Server-validated upload session/request ID; only its own staged files/finalization/receipt; no owner case/evidence reads |
| Application dispatch/import worker | Dedicated service role with only analysis request/delivery/result capability, and explicit organization per work item |
| Workflow worker | Only workflow jobs/attempts under its own service privilege; scoped evidence fetched over application HTTP |
| Login/recovery and invitation exchange | Narrow functions/capabilities to look up a credential verifier or exchange a secret before user/org context exists; no broad tenant SELECT grant |

Set context with transaction-local configuration (`set_config(..., true)` or equivalent), never session-persistent `SET`. Missing/invalid context denies access. Check membership in a non-recursive, narrow helper rather than writing an RLS policy that recursively selects itself. Do not expose security-definer helpers returning arbitrary membership or credential tables. Helpers validate purpose and targets and are executable only by the intended service role; tenant organization creation uses a narrow bootstrap path to avoid needing membership before it exists.

Transaction context is asserted by trusted backend code, not an independently authenticated PostgreSQL end user. RLS limits accidental query omissions; a compromised backend role able to impersonate context is outside that guarantee. No API accepts raw database context or credentials from browser input. Separate role credentials/capabilities constrain client and worker paths; do not use a user-settable `is_worker` flag to bypass policies.

Cross-org work discovery uses a narrow role-granted claim/list function returning dispatch IDs, org IDs and scheduling metadata only. Per-item work then uses that explicit org context. This avoids unrestricted table scans being incompatible with fail-closed owner RLS. Define equivalent minimal lookup for pre-auth invitation/token exchange. Verify pooled reuse, missing context, revoked membership, client request substitution and worker privilege denial in reference SQL. 006 owns deployed grants; later services own verified middleware and pooling behavior.

Alternative: application predicates only — rejected by user choice. RLS alone is also insufficient: endpoint authorization, file authorization and transaction discipline remain required.

### D5. Intake, occurrences and raw records

Tables: `batches`, `ingestion_occurrences`, `documents`, `source_records`, `source_findings`, `field_provenance`. A batch owns occurrences; an occurrence owns documents; each document retains generated storage key, original display filename, hash, detected type, byte count, scan/validation/finalization state and failure/cleanup metadata. Optional byte-level deduplication never merges occurrence or document identities. Start with distinct storage objects to keep access and cleanup simple.

Scope an intake key by `(organization_id, intake_scope, idempotency_key)`; retain a versioned payload fingerprint. The scope names an owner batch operation or client upload request, not a global client-supplied string. Same key/same fingerprint returns the prior identity; changed content conflicts. Store no secrets in fingerprints or audit. Source invoice grouping is `(occurrence_id, document_id, source_invoice_record_id)`; rows of that record form one invoice. Separate documents/occurrences form separate source records even when source IDs or hashes repeat. Canonical fixture callers supply stable per-occurrence IDs; align this scope with 008/022/027 and 016 M2/M9.

Raw rows have surrogate UUID/row position, payload text/JSONB and raw field text; raw source line number is not their primary key. Store duplicate line numbers and header conflicts instead of violating an early business-key constraint. Preserve original file bytes separately; JSONB is an interpretation, not a byte-for-byte archive. Findings reference their source row/field and reason. Identical reference keys count once only in snapshot interpretation; conflicting occurrences all remain linked and make that key unusable. No supplier/invoice-number uniqueness and no global source-key uniqueness.

Normalized identifiers use exact case-sensitive text with proposed maximum 256 characters; names/descriptions/addresses allow 4096 characters. Over-limit raw values remain preserved and classified, not truncated. EML bodies/citation raw text follow file-size limits rather than a 4096-character name limit. Source values keep their original lexical text. Compare identifiers with deterministic case-sensitive collation, never case-folded email semantics.

### D6. Typed revisions, references and provenance

Tables: `cases` for current pointers/concurrency state, `case_revisions` for immutable headers, `case_lines` for stable line identity, and `case_line_revisions` for immutable line values. A source line position and claimed `line_number` are separate; malformed structure can have raw findings even when no usable line interpretation exists. All case lines retain `item_code`. The dictionary lists every invoice field from fixture §6.1, including tax/shipping/discount and raw supplier/PO references.

Typed `supplier_versions`, `purchase_order_versions`, `purchase_order_line_versions`, `receipt_line_versions` retain all fixture §6.2–6.4 fields. Their surrogate identities, source-occurrence links and versions permit multiple conflicting candidates for a logical key. Snapshot entries explicitly classify keys as usable, repeated-identical or conflicting; never choose the newest row silently. A reference version may retain unsupported negative quantities/currency with classification, but never count as usable evidence.

`evidence_links` records immutable candidate/confirmed/rejected link versions, method, actor and supporting references; snapshots select exact link versions. Source-provided IDs are text, not foreign keys pretending confirmation. An invoice's confirmed PO is singular for v0.1; line-to-PO links retain repeated mappings as unsupported rather than prohibiting intake. Business Pack/schema versions identify the interpretation; general platform evidence/case tables stay separate from procure-to-pay fields.

Provenance references an immutable interpretation or analysis subject through explicit FKs/association tables, not only an unchecked polymorphic UUID. Location kind has conditional shape checks: CSV positive record and column, PDF positive page and optional boxes, EML header or valid start/end offsets; raw cited text and normalized citation text separate. Derived claims reference snapshot, rule version and input provenance. Corrections preserve previous value and source, new value, actor and revision; append-only grants/triggers prevent rewriting published source/revision/provenance history.

Alternative: all reference business values in generic JSONB — rejected because money, items, relationships and shared quantity queries need typed constraints/indexes. JSONB remains appropriate for validated raw payloads, immutable snapshots and model outputs.

### D7. Decimals without coercion

Use domains over unconstrained PostgreSQL `NUMERIC` with finite/range and value-based scale checks, not typmod coercion. Proposed input bounds:

| Kind | Meaningful scale | Absolute bound (exclusive) |
| --- | --- | --- |
| Quantity | 3 | `10^12` |
| Unit price | 4 | `10^12` |
| Stated money | 2 | `10^16` |

For scale use equality to `trunc(value, scale)` so redundant zeros are accepted. Explicitly exclude `NaN`/infinities. Domains accept signed finite in-range decimals so unsupported negative values can be preserved with classification. Positive-domain eligibility is a business validation result, not a blanket raw-storage check. Malformed/excess-precision/overflow values retain raw text and null usable numeric value with a reason; inputs are never rounded. Missing header money is nullable without a zero default.

Intermediates, price variances and summed demand use unconstrained finite NUMERIC without the input-scale cap; expected money is deliberately rounded per line using the versioned fixture policy. Bounds do not imply every possible quantity-price product fits a stated-money field. Overflow/unsupported derived values remain explicit failed/unevaluable checks and never silent rounding. Decimal strings cross JSON/HTTP; Python uses Decimal in later services. No PostgreSQL MONEY or binary floating point for business amounts.

These bounds are conservative proposed storage capacity, not accepted business limits. 016/008 review range and error vocabulary. PostgreSQL fixed-scale coercion and the alternative unconstrained type are documented in [numeric types](https://www.postgresql.org/docs/18/datatype-numeric.html).

### D8. Snapshots, requests and shared checks

`batch_snapshots` contains immutable versioned JSONB with decimal strings, content fingerprint and immutable membership references: all relevant case revisions (including rejected cases), supplier/PO/receipt versions, conflicting keys/findings, exact links and confirmation state. Include eligible-receipt inputs and completeness/uncertainty basis; runtime derives candidates and eligibility without receiving labels. Snapshot version is unique per batch; freeze under a batch-row lock/context version check so concurrent mutations cannot produce a mixed registry. For the POC, freezing the whole small batch is simpler than selective dependency invalidation.

An input/link correction increments that case's input revision; a context-affecting write increments batch context version, marks affected accepted analyses stale, and durably records reevaluation work in the same transaction. Initially mark all non-rejected cases in the batch stale when shared context changes: conservative but coherent. An unchanged rerun reuses input and snapshot content; it creates a new request/run, not a new input revision. Rules changes also affect freshness. Case concurrency version is distinct and increases on authoritative writes.

`analysis_requests` stores immutable case revision, snapshot, pack/rule/schema versions, input payload/fingerprint and caller idempotency key. `analysis_deliveries` carries mutable dispatch, poll/import scheduling, retries and errors so retry state cannot mutate evidence. `analysis_results` retains returned/validated result and acceptance disposition. Cases hold separate active-request and accepted-result references constrained to their own organization/case; deferrable FKs or ordered updates handle circular pointers.

Use a `snapshot_analyses` identity for one analysis execution over shared context, with versioned rule/evaluator identity. `check_results` hold execution state separately from nullable completed result; `po_line_check_results` are unique by `(snapshot_analysis_id, logical_po_line_key, check_type)`. `check_participations` links cases/lines to shared checks and stores confirmed/potential/unbounded classification and uncertainty scope. Rerunning shared computation creates a new snapshot-analysis execution; per-case requests share its ID, and unchanged checks can reference a prior compatible execution explicitly. Do not key shared results only by snapshot: different rule/evaluator versions or executions must not collide. One shortfall is counted once; no receipt-allocation table or FIFO is introduced.

### D9. Issues, decisions and outcomes

`issues` stores stable case/check/subject identity; `issue_observations` stores immutable per-result detections and semantic-scope fingerprint. Include stable line identity where relevant. Duplicate scope includes sorted candidate case identities and material identity/evidence inputs, not run ID. Price scope includes compared invoice/PO values, links and rule version. Hash canonical versioned scope content and retain that content for inspection; a hash alone is insufficient rationale.

`case_decisions`, `decision_scopes` and decision-evidence associations are append-only. Resolution references an issue and the exact applicable scope. Applicability is derived from current observations and uncertainty: a new candidate/material change requires new review; temporary uncertainty suspends closure without destroying a scope that can apply again. Preserve machine fail and human disposition separately. Unsupported/input findings cannot be resolved as business exceptions. Reject is case-scoped and can occur before successful analysis; request-more records internal activity without claiming message delivery.

Keep processing, accepted-result identity, freshness and business outcome separate. A rejected case cannot be reopened by import. Unchanged queued/failed reruns retain prior current accepted analysis. While stale, preserve the last accepted outcome as history and block closure; the public current-outcome representation remains 008 M7's decision. Storage must not force a historical auto-clear to be current simply because an outcome column is non-null.

### D10. Intake security, transactions and audit

`clients`, `upload_requests`, `upload_challenges`, `upload_sessions`, `client_submissions`, `submission_files` retain organization/request ownership. Store bound destination email on the request so later client-profile edits cannot redirect it. Invitation expiry/revocation/submission state, challenge generation/HMAC/key version/expiry/consumption, request-wide attempts and send metadata, session digest/expiry/revocation and submission idempotency are first-class columns. Throttle buckets/events support invitation, recipient and IP limits without storing codes. Each completed submission is unique by request; files cannot reference another request's staging scope.

Lock the request for verify/resend/revoke/finalize; consume code once and preserve attempts across resends. Session expiry cannot outlive invitation expiry; cross-row checks use locked transactions or narrowly scoped functions, not an invalid cross-table CHECK. Finalization writes submission, file links, consumed request/session effects and audit in one transaction; file writes remain staged separately. Auth/token tables use dedicated self/bootstrap access and are never readable by workflow or broad tenant roles.

Decision transaction: check idempotency first (same successful payload retry returns prior receipt), authorize current membership/authority, compare expected case version, insert decision/scopes/evidence, update case and append history atomically. Result import similarly locks/compares active request, revisions/context and current decision/concurrency state; reject stale imports, persist once and atomically append events. Application code derives outcomes; SQL protects structure/concurrency, not a second reconciliation engine.

`case_events` covers case history; `audit_events` covers account/intake and actor kind (owner, client session or service), actor reference, org where applicable, correlation ID and safe metadata. Audit retains disabled actor identity, excludes secrets, and is append-only to runtime roles. Enrollment/auth failures can be org-less. Do not permit deletion of a parent to cascade away evidence or decisions.

### D11. Workflow jobs, indexes and verification

`workflow.jobs` has unique request ID, org/case contract references (no app FKs), immutable input/fingerprint and schema/pack versions; state, availability, attempt limit/count, lease token/generation/expiry, progress, result and terminal error. `workflow.job_attempts` retains attempt start/end/error metadata without model secrets. Lease renew/progress/result updates require current token/generation and unexpired lease; claims use short `FOR UPDATE SKIP LOCKED` transactions committed before HTTP/model calls. Same request/different input conflicts. Model calls can repeat; no exactly-once execution claim or durable node checkpoint claim.

Index tenant queue paths `(organization_id, outcome, created_at, id)`, batch/supplier filters, composite FK lookups, document/source relationships, candidate scope lookups, request/result identities, issue scope and chronological audit. Partial indexes cover eligible dispatch and jobs plus expired leases; predicates use stored states, not volatile current-time expressions. Do not add blanket JSONB GIN indexes without a query. Use named constraints and checked text statuses for an evolvable vocabulary; align public enum names with 008 before integration.

Verify reference SQL in a uniquely named disposable database/cluster, never the existing populated development database. Positive/negative fixtures cover two orgs, a global multi-org user, membership revocation, missing/stale pool context, client isolation, worker grants, evaluation denial, cross-org FKs, secret metadata shape, repeated receipts/source lines, duplicate invoices, decimal precision/overflow, immutable revisions and decision scopes, request/result uniqueness and expired leases. Roll back test data and verify catalog objects/constraints/policies. Use concurrent SQL sessions for code consumption and finalization races where transactional recipes are supplied; document service behaviors still pending. Do not claim SQL DDL alone implements stale-result acceptance or authorization middleware.

### D12. Interface alignment and story boundary

| Interface | 005 proposal | Required coordination |
| --- | --- | --- |
| M1 | D7 numeric domains, ranges and no coercion | 016/008 confirm capacity/classification |
| M2 | UUIDs vs source IDs, 256-char keys, occurrence/document namespace, logical conflicts | 016/008 confirm source scope/lengths |
| M3 | D8 immutable batch snapshot and registry | 016 confirms required reproducibility |
| M4 | Typed invoice/PO-line item codes | Record 016 alignment |
| M5 | Restricted evaluation schema and published-summary boundary | 006/019/042 own grants/publication |
| M6 | D9 stable issues, versioned semantic scope, temporary uncertainty | 016/040 confirm applicability |
| M7 | Independent stored state dimensions | 008 owns API enums/stale current outcome |
| M8 | D6 versioned raw/normalized citations | 016/024/026 confirm adapter shape |
| M9 | D5 scoped occurrence key and payload identity | 008/022/027 agree retry contract |
| R1/O1/O3 | Storage supports actor/evidence; raw TXT/EML retained | 040 owns authority; 024 owns supported parsing |

005 can deliver design/reference verification without implementing 006. Completion needs user review of its ERD/DDL and explicit accounting of unresolved inter-story interfaces. Do not mark 016 aligned or Done from this plan alone. Account policy values (009), API fields (008) and evaluation implementation (019) remain outside this change's authority.

## Risks / Trade-offs

- [RLS bypass through backend impersonation or privileged helpers] → Treat backend as trusted context issuer; use distinct roles, narrow helpers, fixed search paths and negative tests. RLS is not protection against a compromised context-issuing service.
- [More relational tables increase initial work] → Limit the domain to one pack and use JSONB for immutable payloads, not a generic extensibility framework.
- [Whole-batch invalidation increases reruns] → Accept for small synthetic batches; optimize dependency tracking later with equivalent semantics.
- [Email key convention may need revision] → Label v1 as proposed and settle with 009 before registration; no silent account merges.
- [Numeric caps and ID lengths narrow logical fixture inputs] → Preserve raw over-limit evidence and obtain owner review before fixture sign-off.
- [Reference SQL mistaken for deployed migrations] → Keep under documentation, label explicitly and execute only in isolated verification; 006 owns deployment.

## Migration Plan

No production or existing development database migration occurs in this change. Apply creates design deliverables and isolated SQL verification only. On review, 006 translates the accepted reference definitions into app/workflow Alembic histories and controlled role bootstrap. Preserve credential-free startup of existing diagnostics until database-dependent services are explicitly introduced. Rollback for 005 is removal/revision of unaccepted documentation; verification transactions roll back and disposable resources are scoped by their unique names.

## Open Questions

- 009 chooses onboarding/provider, session/token lifetimes, accepted email forms and transport; columns support expiry/revocation without fixing those lifetimes here.
- 008 chooses final public enum/field names and stale-current-outcome representation; D8/D9 already preserve independent state/history.
- 019/042 choose dataset tooling and published metric payloads within D2's isolation boundary.

These downstream policy/integration details do not change this design's storage boundaries. Any disagreement on numeric range, source namespace, RLS access paths or snapshot/issue semantics is a review change to this plan rather than a deferred implementation guess.
