# xSyncrAI HTTP contracts

Story [008](../../tasks/xSyncrAI-008.md) publishes the HTTP foundation. The `CURRENT` pointer now names **9.2.1, the additive 042 summary/evaluation-availability candidate awaiting review**, following the merged 9.1.0 owner invitation and business pipeline contracts. Release **2.0.0 was reviewed November 2, 2026 for its follow-up scope only** (see the follow-up section below); its immutable manifest keeps the original `candidate` state. Candidates 1.1.0 and 1.2.0 have no recorded review. The earlier foundation review is **1.0.1, reviewed November 1, 2026**. Its immutable manifest retains the original candidate publication state; review is recorded in the task archive. Version 1.0.0 remains immutable; 1.0.1 adds explicit valid Swagger response examples without changing wire shapes. It introduces no account, upload, case, analysis-job or decision endpoint. The live diagnostic stays synchronous and database/model independent.

## Inspect the contracts

Start the environment with `./scripts/compose.sh`. Open:

- Application Swagger: http://127.0.0.1:8000/docs
- Workflow Swagger: http://127.0.0.1:8001/docs
- Their generated schemas: `/openapi.json` on the same ports.

Swagger describes delivered health/demo endpoints, response bodies, handled failures and correlation headers. Use **Try it out** with a canonical UUID in optional `X-Correlation-ID`, or leave it unset for server generation. Today the demo retains its existing operation `request_id` in request/result/error bodies. The existing 422 FastAPI validation body is documented as diagnostic-only legacy behavior.

Canonical release files are under [backend/contracts/releases/1.0.1](../../backend/contracts/releases/1.0.1/). `application.openapi.json` and `workflow.openapi.json` are live snapshots. `business-foundation.openapi.json` contains **planned components only**, `paths: {}` and an explicit planned-status marker. It can be imported into OpenAPI tooling to inspect schemas; it is not a set of working Swagger operations. It defines reusable types rather than a complete business graph payload.

## Check and publish

From repository root:

```sh
backend/.venv/bin/python scripts/contracts.py check
```

The aggregate command independently exports each service, compares snapshots, checks hashes/references and examples, and compares local consumer copies with canonical releases. It never writes a snapshot. Normal `make check` in either Python service and `npm run check` in the frontend also check their own local contracts. Export/check requires neither Docker nor a database/model provider.

To export a live service independently, use its own virtual environment from that service's directory:

```sh
.venv/bin/python -m src.contracts.export
```

Explicit publication creates a **new** release and copies consumer artifacts:

```sh
backend/.venv/bin/python scripts/contracts.py publish --version 1.1.0
backend/.venv/bin/python scripts/contracts.py sync-consumers --version 1.1.0
```

Do not run publication simply to suppress a failing check. Existing release directories cannot be overwritten. Candidate publication is not user review or approval. A new minor may add independent operations/components without changing old wire shapes. A breaking change requires a higher major plus `--migration-plan <file>`; its plan is preserved with the release. API path major versions, application build versions, payload `schema_version` and release versions are distinct.

The comparator resolves local references and conservatively checks existing operations, types, statuses, media types, headers, enums and object shapes. Closed response additions can break strict clients and are rejected as compatible changes. Unsupported/reference-recursive schema comparisons require review. This does not prove arbitrary JSON Schema semantic equivalence. Semantic model validators additionally enforce decimal/revision limits and cross-field state rules; schema-only consumers must implement the same invariants before using future business endpoints.

Consumer copies live in each application's `contracts/releases/<version>/` with local CURRENT and digest manifests. Workflow consumes both live snapshots and the foundation; frontend consumes the application snapshot and foundation. Each can check its own copy without importing another application's Python source. After eventual repository extraction, copy the canonical release subset/manifests through the same explicit update process; independent copies do not silently track another checkout.

## Correlation and bounded calls

`X-Correlation-ID` is a transport trace UUID, distinct from logical analysis `request_id` and `idempotency_key`. A single canonical lowercase UUID is preserved. Missing, malformed or duplicate headers generate a safe new UUID. It confers no authority. Both APIs return it on health/demo responses including validation and handled failures. The frontend creates a new trace per HTTP attempt; the application forwards it to the workflow. Safe service logs contain only the valid trace and status, not the submitted message or invalid header contents.

For manual verification, open Overview, click **Run demo**, and inspect the request/response `X-Correlation-ID` in browser Network tools. Correlated API/workflow entries can also be found in `docker compose logs api workflow`. The UI body still displays the separate diagnostic operation UUID. Stop the workflow and repeat to verify an error with a correlation header; API liveness stays available.

The browser's current deadline is 10 seconds, with a configurable positive finite application-to-workflow deadline defaulting to 5 seconds. The diagnostic has a 64 KiB upstream response bound and no automatic retry. These are not analysis-job execution deadlines. A future mutation timeout does not establish whether a write committed; recover using its durable retry identity or status. Owning endpoints must declare bounded backoff/retry behavior; authentication and revocation still apply during retries.

## Planned scalar representations

| Component | Wire rule |
| --- | --- |
| ApplicationId | Canonical lowercase hyphenated UUID, separate from source IDs |
| SourceIdentifier | Exact case-sensitive `[A-Za-z0-9_./-]`, 1–256 characters |
| OpaqueKey | Exact Unicode string, 1–256 characters, excluding NUL; no trim/folding |
| Revision | Positive decimal integer string up to 9223372036854775807; never a JavaScript number |
| Quantity | Signed plain decimal string, meaningful scale ≤3, absolute value <10^12 |
| UnitPrice | Signed plain decimal string, meaningful scale ≤4, absolute value <10^12 |
| StatedAmount | Signed plain decimal string, meaningful scale ≤2, absolute value <10^16 |
| DerivedDecimal | Exact finite plain decimal string without the stored-input range caps |
| CalendarDate / UtcTimestamp | Valid YYYY-MM-DD / timezone-aware UTC timestamp ending Z |

No numeric JSON amount, exponent, plus sign, whitespace, grouping/currency marks, NaN or Infinity is accepted as a usable decimal. `40.0000` is valid quantity and canonicalizes to `"40"`; `40.0001` is rejected rather than rounded. Zero emits `"0"`, including negative zero. Unknown is null rather than zero. Rendering currency with two decimal places is a UI choice, separate from the value representation. Negative values fitting these domains can be preserved as typed but unsupported business input; transport validity is not business approval. Raw invalid values and findings remain separate evidence.

## Planned case, check and evidence components

CaseState separates `processing`, `analysis_freshness`, `current_outcome`, `last_accepted_outcome`, and `can_close`, alongside distinct case/input/context revisions. Processing uses not_started/queued/running/completed/failed. Current outcome uses pending/awaiting_review/auto_cleared/human_resolved/rejected, with null reserved for stale non-rejected accepted analysis.

| Situation | Freshness | Current outcome | History / closure |
| --- | --- | --- | --- |
| New or first failed run | null | pending | No accepted outcome; cannot close |
| Accepted current analysis | current | Last accepted outcome | Closure still requires applicable current clearance/resolution |
| Changed inputs/context | stale | null | Last outcome retained; cannot close |
| Failed unchanged rerun | current | Last accepted outcome retained | Failed attempt visible; prior eligibility unchanged |
| Rejected at any point | Unchanged | rejected | History retained; rejection final |

CheckObservation keeps execution_state (not_run/pending/processing_failed/completed) separate from result (pass/fail/unable_to_evaluate/not_applicable). Result exists exactly when completed. Issue category is business/input/unsupported; processing failure is a separate execution/failure dimension. Structural source findings become input issues at the case boundary. Completed unsupported compatibility may fail while dependent checks are unable_to_evaluate.

EvidenceReference uses application occurrence/document/source-record UUIDs and distinct source keys, optional typed source identity, hash and CSV/PDF/EML locations. Raw citation text and optional normalized text are separate. Fixture occurrence/document keys map through the harness's recorded runtime UUIDs; fixture IDs, answer labels, family/split metadata and seeds are forbidden runtime fields. Identical hashes in separate ingestions retain separate identities.

AnalysisMetadata carries immutable logical request identity, case/input/context/concurrency dimensions and schema/Business Pack/rule/graph/model/prompt version references. It is not a full snapshot, submission/result envelope, graph state or implemented durable endpoint. Those remain 038/043 and other owning stories.

## Planned errors and retry identity

Future business error shape is `{"error":{"code":"...","correlation_id":"<UUID>","details":[]}}`. Optional details contain only a field path and stable code. No raw source text, account secrets, exception internals or account-existence disclosure is allowed. Diagnostic errors remain their existing body shape.

| Status | Stable codes |
| --- | --- |
| 400 | invalid_request |
| 401 | unauthenticated |
| 403 | forbidden |
| 404 | not_found; same generic result for inaccessible organization resources |
| 409 | idempotency_conflict, version_conflict |
| 422 | validation_error |
| 429 | rate_limited; owning endpoints define bounded Retry-After behavior |
| 500 | internal_error |
| 502 / 503 / 504 | upstream_failed / dependency_unavailable / dependency_timeout |

009 still chooses session transport, expiry, CSRF policy and any applicable authentication challenge scheme. This catalogue does not implement those routes.

The reusable retry identity uses `idempotency_key: OpaqueKey`, scoped by authorized organization plus server-derived intake scope: `owner-batch:<batch UUID>` or `client-request:<upload request UUID>`. RetryIdentity represents authorized server context; callers cannot acquire authority by posting these IDs. Same scope/key/payload returns the original occurrence; changed payload returns 409 idempotency_conflict. A new key makes a separate occurrence even for identical bytes.

Payload equality includes the ordered file list, server-computed SHA-256/byte length and validated filename/type metadata; changing order/name/type/content changes equality. Computed fingerprints are never trusted from caller claims. 022 now implements canonical v1 serialization and owner staging; 023 owns validation and 027 retains client finalization enforcement. Client finalization also retains the single-submission and revocation rules from the accounts/intake design.

For decisions, reauthorize before replay. A same-key/same-command replay returns the original outcome even if its own prior action incremented the version. Same key with changed command is idempotency_conflict; a new key with a stale expected_case_version is version_conflict. Workflow retries preserve logical request UUID and immutable input, while new revisions/reruns use new UUIDs. These agreements do not implement exactly-once processing or make the synchronous diagnostic idempotent.

## 016 alignment handoff

These are **008's delivered contract choices**, not another owner's recorded agreement. On November 2, 2026, 016's story owner accepted them for fixture v0.1 after a cross-check, recorded in [fixture contract §17.6](../product/xSyncrAI-Fixture-Contract-v0.1.md#176-acceptance-of-the-delivered-008-http-foundation-recorded-2026-11-02). On the same day, 016's owner accepted the reviewed release 2.0.0 for its ordered document mapping and citation conventions, which closes that gap; 016's documentation deliverable then passed final review and is Done. This acceptance does not approve the inherited registration or verification functionality.

| Open item | Concrete component / examples | Runtime enforcement owner |
| --- | --- | --- |
| M2: source IDs vs runtime UUIDs | ApplicationId, SourceIdentifier, OpaqueKey, EvidenceReference; CSV/identical-hash examples | 022/024/026 |
| M7: stale outcome representation | CaseState null current_outcome plus last_accepted_outcome; stale/unchanged-failed/rejected examples | 036/039/041 |
| M7: dimension and field names | CaseState and CheckObservation; incomplete/unsupported checks | 036/039/043/048 |
| M7: decimal strings and capacity | Quantity, UnitPrice, StatedAmount, DerivedDecimal; exact/excess/range/unknown examples | 024/048 |
| M7: distinct versions/identity | AnalysisMetadata and Revision; old-input versus new-request examples | 038/039/041/043 |
| M9: intake retries | RetryIdentity, IntakeOccurrence and retry truth-table examples | 022/027 |

The [fixture contract's open alignment](../product/xSyncrAI-Fixture-Contract-v0.1.md#175-owner-decisions-and-remaining-alignment) remains the source of its owner-review state. Publishing examples is not verification of the later runtime enforcement mechanisms.

## Owner verification candidate 1.2.0

Candidate 1.2.0 adds POST `/api/v1/auth/verification/request` and POST `/api/v1/auth/verification/confirm`, preserving registration and prior immutable releases. Request acceptance is neutral; invalid links use a route-specific `invalid_verification_token` code in the shared envelope shape. See the [verification guide](../../backend/VERIFICATION.md) for browser protections, delivery/retry behavior and the 052 UI handoff. Candidate publication awaits review and does not deliver account pages.

## Intake mapping and citation follow-up: candidate 2.0.0

Archived change [`clarify-intake-document-mapping`](../../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/proposal.md) published these rules as candidate 2.0.0 on November 2, 2026. **Review (November 2, 2026, commit `7ce65d1`):** the user accepted the ordered document mapping and replay contract, the CSV and EML citation conventions, and the associated release and consumer tooling. The review was code and artifact inspection; the reviewer did not rerun the service suites. Runtime intake, persistence, and retries, and the registration (1.1.0) and verification (1.2.0) functionality the release inherits, are not approved by this review. The release manifest keeps its original `candidate` state. The release is a major with a [migration plan](../../backend/contracts/migration-plans/2.0.0.md), preserved in the release. The comparator classifies the `document_ids` `uniqueItems` constraint as breaking, and validators narrow `EvidenceReference` without changing its shape ([compatibility assessment](../../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/design.md#compatibility-assessment-implementation-november-2-2026)). Contract release 2.0.0 introduces no `/api/v2`: live routes stay under `/api/v1`, `/internal/v1`, and health. Its application and workflow snapshots are byte-identical to 1.2.0's. It therefore carries the owner registration (1.1.0) and verification (1.2.0) operations unchanged, and publishing it approves neither those candidates nor their functionality.

- **Ordered mapping:**
  - An `IntakeOccurrence` lists exactly one distinct document UUID per admitted file, in the order of the payload's ordered file list, the list used for payload equality.
  - A replay with the same retry identity and payload returns the same occurrence and identical list.
  - Same-named and byte-identical files keep distinct entries.
  - Admission establishes identity and mapping only. It does not establish scanning, validation, or permission to parse, and later quarantine or failure keeps the ID and position.
  - Partial admission is outside the component's guarantee.
  - Intake (022, 027) persists enough to reproduce the mapping, by a mechanism it chooses, and defines the ordered file list for staged flows.
- **CSV citations:** `record` is 1-based and counts the header as record 1, so the first data row is record 2. `text_raw` is the RFC 4180-parsed field value. The 1.0.1–1.2.0 `csv-evidence`, `same-hash-new-occurrence`, and `no-label-leak` examples are schema-valid but semantically incorrect: they cite record 1 for a data value. Their working copies now use record 2, and released copies stay unchanged.
- **EML citations:** offsets are 0-based code points, start inclusive and end exclusive. Body offsets index the LF-canonical decoded body. Header offsets index the field's raw value exactly as the email version stores it under its normalization version, excluding the name and colon. `text_raw` equals the slice.
- **Repeated headers:** a name-only header location is valid only for a field that occurs once, compared case-insensitively. A repeated field is not cited, is reported explicitly as ambiguous, and is never resolved by choosing an occurrence.
- **Checks:** `examples/intake-mapping.json` and `examples/citations.json` are required for 2.0.0 and later releases, including by the workflow consumer. `check.py` evaluates them against synthetic sources. Schema-only consumers cannot enforce slice equality.

Owner session candidate 2.1.0 adds login/logout/me, owner-cookie security metadata, CSRF/Origin headers and bounded Retry-After. The existing publisher advances CURRENT and consumer copies to the immutable candidate; its manifest remains candidate pending review. See [session API guide](../../backend/SESSIONS.md) and [012 evidence](../../tasks/xSyncrAI-012.md). Historical releases remain immutable.

Recovery candidate 2.2.0 adds protected request/confirmation APIs, generic request responses, invalid-reset-token errors and bounded confirmation Retry-After. CURRENT and consumer copies track the immutable candidate under the existing publisher. See [recovery API guide](../../backend/RECOVERY.md) and [014 evidence](../../tasks/xSyncrAI-014.md).

Owner account UI candidate 2.3.0 adds empty-body POST `/api/v1/auth/csrf` for no-referrer documents, requiring exact Origin without prior proof or Referer fallback. GET and existing mutations are unchanged. The existing publisher advanced CURRENT and all consumer copies to the immutable candidate; review is still required. Deploy this backend before the no-referrer frontend. No database migration is needed, and historical release snapshots remain unchanged. See [052](../../tasks/xSyncrAI-052.md).

## Owner intake candidate 3.0.0

022 publishes organization-scoped batch creation/inspection and ordered multipart staging. The owner endpoint carries its key in `Idempotency-Key`; `RetryIdentity` remains the server-authorized component representation and grants no caller authority. See [intake endpoints and failures](../../backend/INTAKE.md). Candidate 2.4.0 introduced these paths; 3.0.0 completes the typed inspection response, with an [explicit migration note](../../backend/contracts/releases/3.0.0/migration-plan.md) because narrowing its previous unconstrained schema is a contract break. Both candidates remain immutable. Existing account/diagnostic/workflow contracts and the ordered occurrence foundation semantics are preserved. Publication is not final review or scanning/normalization delivery.


### Evidence validation inspection and readiness (023)

Candidate 4.0.0 adds optional per-document validation metadata to batch inspection. Candidate 5.0.0 explicitly documents 200/503 validation readiness with the same typed body; [its migration note](../../backend/contracts/releases/5.0.0/migration-plan.md) explains conservative new-major classification of existing operation/schema changes. Prior candidates remain immutable. Ordered upload mapping and retry equality are unchanged. See [the intake guide](../../backend/INTAKE.md#automatic-validation-023) for the Linux/Compose security gate and [023 delivery evidence](../../tasks/xSyncrAI-023.md) before asserting completion. Contract publication alone does not establish business reconciliation or review acceptance.

### Structured normalization inspection and readiness (024)

CURRENT candidate 6.0.0 adds optional nullable per-document `normalization`
summaries to authorized batch inspection and independent 200/503
`/health/normalization` readiness. Its [migration note](../../backend/contracts/releases/6.0.0/migration-plan.md)
explains the conservative major release and strict-consumer update. The API
build requires explicit app_0010 upgrade for batch inspection and the enabled
consumer; startup never migrates. Earlier releases remain immutable and
consumer snapshots carry the same provenance-checked contract.

Progress, safe reasons, versions and nullable counts expose processing status;
source bodies, rows and private paths are not returned. Normalization success
can retain field findings and unknown values. Ordered admission/replay and
security validation keep their existing meanings. See the [runtime contract](../../backend/INTAKE.md#structured-normalization-024)
and [024 verification/review record](../../tasks/xSyncrAI-024.md).

## Scoped original evidence content (025)

Candidate 6.1.0 adds the owner-session READ operation
`GET /api/v1/organizations/{organization_id}/documents/{document_id}/content`.
The binary response uses verified original bytes: PDF inline, TXT/EML inert
UTF-8 plain text inline and CSV attachment. Responses include exact length,
safe filename disposition, no-store, nosniff and no-referrer. Range/conditional
headers return the same full checked 200, with no cache validators.

401/403/404 preserve existing authority/scope meanings; 409
`evidence_unavailable` means the scoped document lacks eligible security
validation. Normalization failure/deferment alone does not deny original access.
Storage integrity/dependency/capacity failures yield safe 503. No private path
is accepted or exposed. See [intake content guide](../../backend/INTAKE.md#authorized-original-content-025)
and [025 acceptance evidence](../../tasks/xSyncrAI-025.md). Historical candidates
remain immutable and publication does not establish implementation completion.


## Owner intake finalization candidate 7.0.0

[Candidate 7.0.0](../../backend/contracts/releases/7.0.0/) adds the protected
organization-scoped batch finalization POST and nullable inspection receipt.
It preserves all prior candidates; publication is not review approval. The
[migration guide](../../backend/contracts/finalization-7.0.0.md) explains the
explicit app_0012 prerequisite, canonical set retries, safe failed-file exclusion
and closed-batch admission behavior. See the [intake guide](../../backend/INTAKE.md#explicit-owner-intake-finalization-027) for examples.

### Intake collection candidate 7.1.0 (054)

Adds authorized `GET /api/v1/organizations/{organization_id}/batches` and `GET /api/v1/organizations/{organization_id}/documents` with optional document `batch_id`, `limit` (1–100; default 25), and bounded continuation `cursor`. Each response contains `items` and nullable `next_cursor`. Current read authority, tenant filtering, no-store and safe metadata projections apply on every page. The [intake guide](../../backend/INTAKE.md#persistent-intake-browsing-054) owns pagination, metadata and error behavior. Existing mutation and original-content contracts are unchanged. The locally published synchronized candidate is additive and awaits review; publication is not acceptance evidence.


## Durable skeleton transport (045)

Candidate 7.3.0 adds authenticated `POST /internal/v1/runs`,
`GET /internal/v1/runs/{request_id}` and separate workflow `/health/ready`.
The transport version is `durable-skeleton-v1`, with a closed 044 BusinessRequest
snapshot under `input`. It is distinct from the future integrated application
analysis envelope. Submission commits before 202; identical validated replay
preserves the job/budget and changed payload returns 409. Status separates queue
state from business observations and retains explicit demonstration/stub limits.

The internal bearer principal is a trusted local service/operator capability,
not an owner session or browser credential. Disabled processing returns 503 while
diagnostics remain independent. The 1 MiB pre-parse body cap, semantic lineage
checks, three-execution limit and result/state invariants supplement OpenAPI.
Errors use sanitized codes and the transport correlation UUID. Historical releases
are unchanged. See [operational contract](../../agentic-workflow/README.md#durable-skeleton-jobs-045).

## Owner correction candidate 7.4.0 (037)

Adds owner-only atomic case correction commands, bounded correction/revision inspection, immutable effective evidence membership and shared batch invalidation. Closed requests require expected version, scoped idempotency identity, rationale and citations. The [API guide](../../backend/CORRECTIONS.md) owns limits, typed relationships, retry/no-op semantics, migration and the 038/039 handoff. Schema and semantic examples travel with both independently checked consumers. Earlier releases remain immutable; publishing this candidate does not approve it or its inherited functionality. No analysis dispatch, rerun, result import or correction UI is added.

## Owner correction metadata replacement 8.0.0 (037)

Replaces intermediate 7.4.0 with explicit already-enforced Origin/CSRF header declarations and collection-query metadata limited to collection routes. The comparator treats these declarations as breaking relative to 7.4.0, so the [migration plan](../../backend/contracts/migration-plans/8.0.0.md) accompanies a major candidate; the new capability remains additive relative to 7.3.0. Both candidates and all historical snapshots remain immutable. CURRENT and both consumers now select 8.0.0. This is pending review and introduces no analysis submission/import or correction UI.


## Owner analysis submission candidate 8.1.0

Adds owner-only batch start and case rerun commands, server readiness/configuration and bounded immutable submission/request metadata recovery. The comparator reports additive application paths/components and no breaking changes; workflow and foundation shapes are unchanged. Historical releases remain immutable and both consumers carry provenance-checked copies. Deploy `app_0014` and explicitly install the organization policy before enabling starts; see [analysis setup](../../backend/ANALYSIS.md). This candidate does not approve inherited releases, dispatch/import results, execute the workflow, grant clearance or authorize payment.


## 039 business transport candidate

Candidate **8.2.0** adds authenticated workflow business capability/submission/status
schemas and organization-scoped application submission execution counts plus
paginated execution metadata. Original 038 request metadata, diagnostic and durable
skeleton contracts remain unchanged. Independent consumer copies retain manifest
provenance. The business capability returns unavailable until 050 installs its
executor; schema publication is not evidence of business reconciliation. See
[operation, exact limits and source/result mapping](../../backend/SYNC.md).


## Summary and evaluation availability candidate 9.2.1 (042)

Adds organization/batch aggregate reads and a separate authorized batch evaluation-availability response. Counts preserve current case-state semantics, explicit denominators, overlapping case-per-type attention counts and exact invoice values by currency with missingness coverage. Evaluation values and dataset/run metadata remain unavailable/null; no label grants or measured-result publication are included. See the [API guide and Overview handoff](../../backend/SUMMARY.md). Both consumers independently check executable summary examples. Candidate 9.2.0 is preserved; 9.2.1 corrects the empty-batch example's queue-filter scope without changing schemas. Publication does not approve this candidate or inherited releases.

## Matching assistance candidate 10.0.0 (071)

Adds explicit v3 integrated transport/configuration and closed investigation
records, retaining all historical v1/v2 decoders and release bytes. The owner
case API adds a bounded matching-assistance read with current/historical identity,
model participation and guarded citation links. Public commands reject provider
configuration. Raw prompts, tool transcripts and private reasoning are excluded.
See [migration and compatibility](../../openspec/changes/integrate-live-agentic-matching/contract-migration.md)
and [sync/import authority](../../backend/SYNC.md). Publication and offline tests
do not establish paid live acceptance or approval of inherited contracts.

### Expanded matching candidates 11.0.0 / 12.0.0

The explicitly selected larger profile permits eight case requests, 24 batch/
execution attempts and a 32,768 input ceiling while preserving original defaults.
12.0.0 completes the matching-assistance reader's eight-call metadata capacity;
intermediate 11.0.0 and historical releases remain immutable. Install wf_0005 and
compatible readers before expanded publication. Frozen historical limits remain
authoritative; schema maximums do not increase existing jobs' budgets.

### Citation selection candidate 13.0.0 (071)

Adds matching-prompt-v2 beside historical/default v1. The new provider profile
uses constrained case-local citation labels and retains a replay-verifiable
binding to immutable hashes. Browser source/citation authority is unchanged;
raw provider/tool audit is not exposed. app_0021 and compatible readers must be
installed before selecting v2. Published earlier releases remain unchanged.

## Scoped owner decisions (040)

The [18.1.0 candidate](../../backend/contracts/releases/18.1.0/migration-plan.md) adds organization/case-scoped decision context, POST/list decisions and immutable receipt reads. Owners alone can submit decisions; general reviewer write permission does not confer this authority. Exact retries retain the original commit snapshot; readers obtain current case state separately. Request-more is local tracking and sends no message. See the [API and migration guide](../../backend/DECISIONS.md) for bounds, stale-version/scope errors and explicit app_0028 deployment. This API delivery does not enable the 058 decision controls or authorize payment.

## Review queue cohorts and counts (075)

The case collection accepts optional `cohort=review_required`, mutually exclusive with `status`, selecting effective `awaiting_review` and `awaiting_information` cases. Search, type, supplier and batch compose with that cohort; all filters bind the cursor. Unsupported/duplicate/conflicting selectors return 422. Existing single-status and unfiltered reads keep their semantics.

`CaseCollection.total_count` is a nonnegative exact integer string counting all matches before cursor pagination, including on later or empty pages. Count and rows share the existing authorized repeatable-read transaction; dependency/time-budget failures return safe unavailability. Separate summary reads are live observations, not an atomic snapshot with the table. Counts introduce no provider calls or business writes.

Contract candidate 20.0.0 introduces `CaseCollection` and the required count field; its retained migration plan specifies backend-first rollout and frontend-first rollback. Existing tolerant readers can ignore the additive field. The updated client reports unavailable against older servers.

### Prioritized case check outcomes (076)

`GET /api/v1/organizations/{organization_id}/cases/{case_id}/check-outcomes`
is an additive, read-only `check-outcomes-v1` projection. Existing `/checks`,
`/explanation` and history contracts retain their behavior. Pages accept `limit`
(1–100, default 25) and an observation-bound cursor. Every read reauthorizes current
membership and uses one database snapshot; changed case/result/revision or resolution
observations reject a continuation with 409. Responses are no-store and bounded to 1 MiB.

`totals` contains exact integer strings for reported/applicable/passed/review_needed/
not_evaluated/human_resolved/not_applicable. The applicable denominator includes all
reported checks except explicit not-applicable results. Shared checks count once in
this case, not once per participating line. This does not establish that every possible
rule executed. Unknown legacy identities, absent analysis or an empty reported cohort
leave totals null with an explicit coverage reason; dependency failure returns 503.

Items are globally ordered by review-needed, not evaluated, human-resolved, passed,
then not applicable before pagination. Public item IDs are scoped deterministic
identities; `storage_check_id`, `shared` and `canonical_check_id` retain their separate
namespaces. Explanations join only through persisted canonical identities. Missing
explanations remain explicit. Citation links identify the existing case-level collection,
not invented per-check evidence associations.

Only completed deterministic passes increase `passed`. An applicable explicit resolution
of an individual completed failed business check supplies a human-resolved badge and
scoped receipt link while retaining `result=fail`; case status, rejection and requests
for information cannot establish that badge. Stale results retain historical comparisons
and totals without current resolution authority. Reads never run models or change
business decisions; reconciliation clearance does not authorize payment.
