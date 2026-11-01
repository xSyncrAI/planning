# Design

## Context

See [proposal](proposal.md) for motivation and scope. `backend/` and `agentic-workflow/` have independent FastAPI factories, versioned demo Pydantic models, default validation responses, and explicitly constructed failure JSON. `frontend/src/api/demo.ts` manually models and validates the same closed response shape. Current tests check behavior and route discovery, not released OpenAPI equality. Neither service has a contract release directory. The browser deadline is 10 seconds; the application workflow deadline defaults to 5 seconds with an existing 64 KiB diagnostic response bound.

005/006 already define numeric domains, UUID relationships, source identifiers, multiple revision dimensions and conservative stale-result storage. Fixture contract §17.5 leaves M2/M7/M9 HTTP alignment open. Session transport belongs to 009, full graph state and payloads to 043, and business endpoints to their owning stories. This is cross-service work with new publication and compatibility behavior, so a design is required.

## Goals / Non-Goals

**Goals:** Establish a reviewable release that each application can consume independently, exercise common correlation on a real existing route, and specify the exact foundation that downstream work needs.

**Non-Goals:** A complete API for all MVP features, new protected routes, choosing owner/session policy, database changes, runtime business-state derivation, receipt allocation, a full graph payload, new UI screens, workers, or asserting 016 owner sign-off. Examples are contract assertions, not evidence that future service mechanisms work.

## Decisions

### D1. Separate implemented snapshots from planned components

Create canonical releases at `backend/contracts/releases/1.0.0/` containing:

- `application.openapi.json`: generated from the application factory, with delivered routes and actual error/validation schemas.
- `workflow.openapi.json`: generated independently from the workflow factory.
- `business-foundation.openapi.json`: OpenAPI 3.1 reusable components, `paths: {}`, and `x-contract-status: planned`; no fake route handlers or security schemes that preempt 009.
- `examples/`: synthetic valid/invalid wire examples with expected validation/semantic assertions; these are public contract examples, never sealed evaluation labels.
- `manifest.json`: release version, artifact ownership/status and SHA-256 digests. The payload `schema_version` and FastAPI application version remain distinct from this release version.

Use service-local Pydantic declarations for implemented routes and backend-owned foundation models/schema export for planned components. Existing service Python environments export through separate subprocesses; never import both `src` packages into one interpreter. Use fixed export settings and deterministic JSON serialization so local application titles/environment paths do not create snapshot noise. Exporting requires no running server, database, or credentials.

This follows [the architecture's contract ownership](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md). A full catalogue of proposed endpoint paths was considered but would either invent endpoint details or imply routes exist. A component-only foundation is sufficient for the unresolved cross-story representation decisions. OpenAPI permits components without implemented paths; see [official structure guidance](https://learn.openapis.org/specification/structure.html).

### D2. Local consumer artifacts and explicit release lifecycle

The workflow keeps the released application evidence/analysis foundation it consumes under `agentic-workflow/contracts/releases/1.0.0/`; the frontend keeps the application/foundation subset under `frontend/contracts/releases/1.0.0/`. Copies include a manifest and are updated explicitly by a root contract-release command. No shared Python package or fourth repository is introduced. Service-local checks read their local artifacts; an aggregate repository check additionally verifies provenance/digests against the canonical release.

Provide separate check and explicit release/update operations. Check mode never writes snapshots. Once accepted, `1.0.0` is immutable; candidate artifacts are compared with that release and accepted changes are published under a new version. Initial apply can iterate on the unreviewed first release, but may not overwrite an already reviewed release to make a failing check pass. Document copy/update steps for eventual sibling checkouts without moving repositories in this story.

A conservative comparator normalizes non-wire descriptions/order, resolves local references, and checks operation availability, request/response/status/media-type/header contracts and closed schema shapes. Existing schemas/statuses cannot silently change under a compatible version; closed response additions and consumed enum expansion are breaking for today's strict consumers. Independent new operations/components can be additive in a reviewed minor release. Unknown composition/reference features fail with review-required, not a compatibility claim. This is a bounded contract gate, not a proof of arbitrary JSON Schema semantic equivalence.

### D3. Exact scalar vocabulary

Publish the following reusable types and validate semantic boundaries beyond what a regex can express:

| Type | Proposed wire contract |
| --- | --- |
| Application UUID | Canonical lowercase hyphenated UUID string; never cast a supplier/invoice/source key to UUID |
| SourceIdentifier | Exact case-sensitive `app.source_id` character set `[A-Za-z0-9_./-]`, length 1–256; raw invalid source text remains separate |
| OpaqueKey | String of 1–256 Unicode characters excluding NUL; exact comparison, no trimming or case folding |
| Revision | Positive base-10 integer string up to PostgreSQL signed bigint maximum; avoids JavaScript integer precision loss |
| Quantity / UnitPrice / StatedAmount | Signed finite plain decimal strings; meaningful scale 3/4/2 and absolute value below 10^12 / 10^12 / 10^16 respectively |
| DerivedDecimal | Finite exact plain decimal string; no stored-input range cap is silently applied to derived arithmetic |
| Dates / timestamps | Calendar dates and timezone-aware UTC timestamps; no naive datetime interpretation |

Decimal input lexical form is `-?(0|[1-9][0-9]*)(\.[0-9]+)?`; no plus sign, exponent, whitespace, currency/grouping marks, nonfinite values or numeric JSON tokens. Trailing zeros do not add meaningful precision: `40.0000` is valid quantity, `40.0001` is not. Canonical output removes redundant trailing fractional zeros and emits zero as `"0"`. Unknown is explicit null, never zero. UI currency formatting is separate. Signed domain support preserves known unsupported business inputs; transport validity does not make a negative quantity business-valid. Raw input findings retain the original text.

Do not cap derived totals using storage input domains or use floats to implement comparisons. Source records, fixture occurrence/document keys and transport retry identities retain their own namespaces even where they share an opaque-key representation.

### D4. Transport correlation with unchanged demo bodies

Use `X-Correlation-ID` on both APIs' delivered health/demo responses, including 422 and handled failures. Accept one canonical UUID header; generate a new UUID when missing, malformed or duplicated. The frontend sends a fresh correlation UUID per HTTP attempt and the application forwards it through its existing workflow client. Each response echoes its local request correlation. Test concurrent requests for context isolation. No raw header values or submitted messages enter new diagnostic logging, and correlation is never authorization.

Existing demo JSON `request_id` remains the diagnostic operation UUID. The new header is a transport trace and can differ from it. Future logical analysis `request_id` is durable across retries; transport correlation changes for each attempt. Do not change existing request/result/error JSON or their body correlation checks, add diagnostic retries, or require databases/models. The application continues validating workflow result UUID/content as today; upstream header propagation is tested without inventing new response-body errors.

Declare typed demo failure models and response metadata for 500/502/503/504 as applicable. Retain FastAPI's existing 422 body as an explicitly documented diagnostic-only legacy format; it is not the error contract for future sensitive routes. [FastAPI additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/) explains why explicit JSONResponse failures need response declarations.

### D5. Planned error catalogue and timeout rules

The planned business envelope is `{"error":{"code":"...","correlation_id":"<UUID>","details":[]}}`. Details, when present, contain only a field path and stable code; no raw input, passwords/tokens, source text, stack traces or internal addresses. It deliberately differs from the frozen diagnostic error body, which retains its operation `request_id`. The catalogue is a future business contract, not a claim that auth endpoints now exist.

| Status | Foundation codes / meaning |
| --- | --- |
| 400 | `invalid_request` for request/protocol shape outside field validation |
| 401 | `unauthenticated` for missing/invalid/expired authentication, without choosing a session transport |
| 403 | `forbidden` for an authenticated caller denied an action |
| 404 | `not_found`; authorized resource lookups conceal other-organization resources with the same generic response |
| 409 | `idempotency_conflict` or `version_conflict`; distinct retry recovery |
| 422 | `validation_error` with safe field/code details |
| 429 | `rate_limited`, with bounded Retry-After semantics |
| 500 | `internal_error`, no internal diagnostics in the body |
| 502 / 503 / 504 | `upstream_failed`, `dependency_unavailable`, `dependency_timeout` |

Keep current diagnostic timeout defaults (application workflow call 5 seconds, browser 10 seconds) and the existing configurable finite positive workflow deadline. Future endpoints declare bounded policies in their own contracts; do not reuse these numbers as an analysis execution deadline. Timeouts do not prove mutation rollback. Never auto-retry non-idempotent mutations; future idempotent retry examples retain the logical identity/payload and use bounded backoff/status recovery. 429/503 retry advice never bypasses authentication or revocation. Cookie/header transport, CSRF behavior and any applicable WWW-Authenticate scheme are finalized with 009, not guessed in a security definition here.

### D6. Business-state foundation and executable invariants

Use explicit CaseState fields: `case_id`, `case_version`, `input_revision`, `batch_context_version`, `processing`, `analysis_freshness`, `current_outcome`, `last_accepted_outcome`, `can_close`. Versions are Revision strings. Proposed values follow existing storage/fixture vocabulary:

- `processing`: not_started, queued, running, completed, failed.
- `analysis_freshness`: null when no accepted analysis exists; otherwise current or stale.
- `current_outcome`: pending, awaiting_review, auto_cleared, human_resolved, rejected, or null while a non-rejected accepted analysis is stale.
- `last_accepted_outcome`: null or the accepted pending/awaiting_review/auto_cleared/human_resolved value; rejection is independent of this history.
- `can_close`: false without a current accepted clearance/resolution, when stale, or when rejected. It does not grant payment authority.

Executable examples enforce: new/first-failed case is pending; changed-input stale case exposes null plus history and cannot close; unchanged failed rerun leaves the accepted current outcome intact; rejection overrides processing/freshness without erasing history. These are schema/semantic validation assertions, not implementation of import or outcome derivation.

CheckObservation has separate `execution_state` (not_run/pending/processing_failed/completed), nullable `result` (pass/fail/unable_to_evaluate/not_applicable only when completed), and issue category (business/input/unsupported where an issue exists). Source structural findings map to input issues at the case boundary; processing failures remain an execution/failure dimension, not an invented stored business issue category. Completed unsupported compatibility can be fail; dependent checks can be unable_to_evaluate. Do not turn an incomplete check into pass/fail.

### D7. Evidence and analysis components with explicit limits

Provide reusable application UUID references for occurrence/document/source record, exact source identifiers and source record keys, and source-location variants for CSV record/column, PDF page/optional boxes, and EML header/body offsets. Include raw cited text and optional normalized text, with synthetic-only examples. Runtime references use application document identity; harness occurrence/document keys are translated through the harness's returned-UUID mapping, not copied into application UUID fields. Content hash never becomes record identity.

AnalysisMetadata carries `schema_version`, logical `request_id`, organization/batch/case IDs, `input_revision`, `batch_context_version`, `expected_case_version`, and Business Pack/rule/graph version references. Model/prompt versions are nullable when unused. This component is not a complete submission/result payload. Concrete graph state, full immutable snapshot bodies, provider details and stage contracts remain 038/043; no permissive `Any` payload is advertised as a finished analysis contract. Runtime schemas exclude fixture IDs, labels, splits/families and seeds.

### D8. Retry scope and conflict precedence

Use a body `idempotency_key: OpaqueKey` for planned intake mutation identity; this preserves opaque fixture keys without an ASCII-only HTTP header restriction. Organization and intake scope are derived from authenticated server state. Define owner intake scope as `owner-batch:<batch UUID>` and client intake scope as `client-request:<upload request UUID>`; contexts remain separate. An IntakeOccurrence component exposes the occurrence UUID and document UUIDs, not storage login or filesystem details.

Replay examples use the tuple (authorized organization, intake scope, idempotency key). Same key plus the same immutable normalized metadata and ordered file SHA-256/length list returns the original occurrence identity; changed payload gives 409 idempotency_conflict; a new key creates a separate occurrence even for identical bytes. Filename/type metadata and file order participate in the declared fingerprint; computed digest identity is not trusted from a caller. Later 022/027 implement staging/finalization and canonical fingerprint serialization, following this documented tuple and equality definition.

For future decisions, same scoped key/same original command replays its original outcome after reauthorization; a new command with stale `expected_case_version` gives version_conflict; same key/different command gives idempotency_conflict. A valid replay is not invalidated solely by the version increment its own original action caused. Client revocation and current authorization are always checked before replaying protected information. Workflow retries use the same logical request UUID and immutable input; new revisions/reruns use new logical request UUIDs. No exactly-once execution claim or diagnostic idempotency is added.

### D9. Explicit alignment without changing 016's status

During apply, add a concise mapping in the new HTTP contract guide from 016 M2/M7/M9 to the above schemas, examples and owning enforcement stories. Link it from 016's task/contract as an 008 proposal/delivery reference, preserving that story's existing decisions and status. Do not tick another owner's alignment task or assert agreement on their behalf. Review of 008 establishes its own contract release; 016 still records its owner's agreement through its own workflow. No need to author or expose held-out fixture data.

## Risks / Trade-offs

- Strict consumers make even some response additions breaking -> explicit shape comparison and tested version policy rather than a broad promise of automatic backward compatibility.
- Schema validation cannot prove state derivation or retries -> semantic examples verify the agreements; runtime enforcement stays with owning stories.
- Planned schemas can look implemented -> separate component-only document, release status metadata and no registration in runtime routers.
- Copied artifacts drift -> manifests, explicit update tooling, local consumer checks and an aggregate digest check.
- Foundation becomes a premature full graph/API -> keep components reusable and bind them to complete operations only in their later stories.
- Another owner's 016 agreement is outstanding -> provide exact mapping and record review separately; never equate publication with owner sign-off.

## Migration Plan

1. Add correlation plumbing and complete live schema metadata with tests preserving existing body/status behavior and database-free startup.
2. Add foundation models/export, synthetic examples and semantic checks; verify against delivered storage capacities without schema changes.
3. Publish the first unreviewed candidate, verify all consumers and compatibility-policy fixtures, then accept the immutable release through review. Document one command for contract checks and a browser diagnostic correlation check.
4. No database deployment, worker rollout or data migration is needed. Rollback is limited to the newly introduced headers/tooling/artifacts while keeping the prior diagnostic bodies usable. Future incompatible contract versions require a separate migration plan.

## Open Questions

Only tooling patch versions and the exact location of small consumer-check entry points remain to select during apply. They do not change the agreed artifact ownership, wire choices or task boundaries. Product-wide account/session policy and full graph schemas are explicitly deferred to their owning stories rather than treated as 008 blockers.
