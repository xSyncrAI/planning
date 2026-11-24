# Owner batches and private staging

Story [022](../tasks/xSyncrAI-022.md) introduced application-owned batches and whole-request file admission. Admission establishes private staged identities; [023](../tasks/xSyncrAI-023.md) adds the automatic Linux/Compose security gate and [024](../tasks/xSyncrAI-024.md) adds post-validation structured CSV/EML normalization. The New batch UI remains 054. Evidence preview/download and case/analysis APIs remain separate work.

## Setup and migration

Use the [app-only business capability](AUTHORIZATION.md#explicit-local-setup-and-migration). Apply the current application head (`app_0008` admission, `app_0009` validation, `app_0010` normalization, `app_0011` provenance and `app_0012` finalization) explicitly with the existing `database.manage upgrade --history app --config ...` command before deploying this batch-inspection API and consumer. Startup never migrates or removes files. Configure `SYNCRAI_INTAKE_QUARANTINE_ROOT` as an existing absolute private directory writable by the API. Its ancestors must be real directories, not symlinks; on macOS use `/private/tmp/...` rather than `/tmp/...`. Intake returns a safe 503 if configuration or storage is unavailable; health and the sample diagnostic remain independent.

`SYNCRAI_INTAKE_STORAGE_SLOTS` defaults to 20 (1–1000). Each retained attempt consumes one slot, conservatively reserving at most 50 MB of file bytes plus small metadata; admitted attempts retain their slot. This bounds simultaneous transfers and retained disk use. Capacity rejects with 503 `intake_capacity`. At least two full upload envelopes of free disk are required before opening an attempt. Expired temporary attempts release their slots only through explicit cleanup. Raising the slot count increases the operator's disk budget.

## HTTP operations

All paths begin `/api/v1/organizations/{organization_id}/batches`. Select the organization from `/auth/me`; it grants no authority by itself. Every operation uses the current owner cookie and selected membership. Unsafe operations require the exact trusted Origin and session-bound `X-CSRF-Token`.

| Operation | Input | Result |
| --- | --- | --- |
| POST base path | JSON `{"name":"Synthetic intake batch"}` | 201 persisted batch ID, name, organization and `staging` state |
| GET `/{batch_id}` | Authorized batch selector | Scoped intake operations, attempts, safe failure/cleanup states and ordered document metadata |
| POST `/{batch_id}/documents` | `Idempotency-Key` and multipart repeated `files` parts | 201 first admission or 200 replay, with occurrence ID and ordered document IDs |

Use the same browser session/CSRF handling as [owner business authorization](AUTHORIZATION.md). A multipart client sends one `files` part per selected file, in selection order; its generated boundary is transport metadata. Inspect live `/docs` for request schemas and error envelopes. No body role, user, organization or client-provided hash establishes authority.

Declared extensions/media types are PDF (`application/pdf`), CSV (`text/csv` or `application/csv`), TXT (`text/plain`) and EML (`message/rfc822`). `application/octet-stream` is allowed with one of those extensions. These are candidate formats only. Filenames are metadata and never paths; file contents are never interpreted by intake.

Bounds: 10 files, 10,000,000 bytes per file, 50,000,000 aggregate file bytes, 1,000,000 framing bytes, bounded headers (8 KiB per part), filenames (1024 characters) and a five-minute absolute transfer lifetime. Creation JSON has a 32 KiB/10-second bound. Actual chunks are counted even without Content-Length.

## Identity, failures and replay

One upload request admits all files together. Admission persists occurrence/documents/order/audit and operation state in one authorized database transaction after private bytes are durable. A successful response establishes identity, not scanning or usable evidence. Duplicate filenames or bytes receive separate document IDs. A different key creates a distinct ingestion.

Retry scope is the authorized organization plus `owner-batch:<batch UUID>` plus key. Canonical fingerprint v1 includes the batch UUID and ordered exact accepted filenames, normalized declared media types, computed lengths and SHA-256 hashes. Boundary/correlation/key are excluded. Replay compares the uploaded payload and returns the original ordered mapping, including after restart or later scan failure. Reordered or changed files/metadata return 409 `idempotency_conflict`.

A committed transfer reservation precedes every file write. Database authorization is repeated for admission; revoked/expired authority cannot publish bytes. A live competing transfer returns 409 `intake_in_progress`; retry after the active request finishes. A failed reserved transfer returns 409 `intake_failed`; inspect its status and use a new key to try a new upload. Expired/crashed transfers become terminal failures during write recovery or cleanup. Inspection preserves the persisted transfer state and its deadline until recovery runs. Legacy pre-022 occurrences with no proven ordered mapping are not replayed using invented order.

Malformed requests return safe 422, unsupported declarations 415, resource limits 413, timeout/disconnect 408 and dependency/storage failure 503. Existing 401/403/404 denials apply before private file access. Responses are correlated and no-store; paths, generated storage keys, contents and credentials are omitted.

## Explicit cleanup

Run from `backend/` with its virtual environment. Set private environment values for `SYNCRAI_BUSINESS_DATABASE_FILE`, `SYNCRAI_INTAKE_QUARANTINE_ROOT`, `SYNCRAI_OWNER_SESSION` and `SYNCRAI_OWNER_CSRF` using a current owner/reviewer session. Do not put credentials on the command line or commit them.

```bash
.venv/bin/python -m src.intake_cleanup --organization <organization-uuid>
```

The command reauthorizes one organization through the same app capability, audits counts, and removes only expired non-admitted or replay attempts. A live writer holds shared filesystem ownership, so cleanup refuses removal while a writer is active. Missing files are idempotent success; symlinks/unknown entries and failed deletion remain visible as cleanup failures. Admitted evidence and its mapping remain retained. A crash between filesystem removal and database update is recoverable by rerunning this command. Nothing is deleted at API startup.

## Demo reset and rollback

Demo reset must stop all writers and prove the fixed project/database/volume identities before inventory/removal. The file inventory is tied to attempt IDs captured while the database is fenced. The first removal is a destructive boundary: interruption keeps the database fenced and journal intact until the same reset command finishes. Unknown entries or neighbor volumes are never adopted. See [demo tooling](../localdev/README.md#demo-environment).

Disable intake/cleanup writers for rollback and retain rows/files. Prefer an additive corrective migration for persistent environments. Downgrade testing is limited to harness-owned disposable databases; the new migration never rewrites historical migration/catalog files.

## Verification and downstream handoff

Run backend `make check`, root `backend/.venv/bin/python scripts/contracts.py check`, `backend/.venv/bin/python -m database.verify_intake`, and the aggregate database verifier. These harnesses own their PostgreSQL containers and use synthetic bytes only. Demo file/reset acceptance also uses disposable projects.

054 should preserve the mock's batch name and ordered filename preview, show API staging/failure state, and never imitate its fixed immediate analysis result. 023 validates/scans these private staged identities before any downstream parsing or promotion. 024 consumes only that validated boundary. Runtime inputs contain no evaluation labels or held-out material. No clearance authorizes payment.

## Automatic validation (023)

Apply `app_0009` explicitly before running this API revision. In Linux/Compose, `SYNCRAI_VALIDATION_ENABLED=true` enables two supervised validation slots in the API lifespan; configure `SYNCRAI_VALIDATION_SCANNER_HOST` (default `scanner`) and `SYNCRAI_VALIDATION_SCANNER_PORT` (3310). The runtime installs libseccomp2. Native macOS supports diagnostics and staging with validation disabled; unsupported enablement fails configuration rather than relaxing isolation. No host Docker socket or administrative credentials enter the application.

After admission, durable claims drive `staged` -> `quarantined` -> `validated` or `failed`. Scanner dependency errors retain quarantine and retry automatically, with capped exponential backoff. Work leases expire after 120 seconds and renew every 20 seconds; old claim tokens cannot publish. Shutdown waits for bounded in-flight work and parser reaping; Compose allows 75 seconds. API startup never migrates. `/health/live` stays independent; `/health/validation` reports disabled, starting, ready or unavailable separately and exposes no private work descriptors. A ready state requires actual scanner and parser probes, not an open port.

Batch inspection adds optional `validation` metadata per document: pending/running/retry_wait/succeeded/failed, safe reason, detected profile and policy version. Pending inspection reports a known live dependency outage without inventing an attempted or terminal file result. Unknown historical attestation remains null; admission/replay IDs and ordering are unchanged. Contract candidate 5.0.0 preserves earlier candidates and documents both readiness statuses; 4.0.0 introduced optional inspection metadata. Their migration notes explain the conservative major-version classification.

Security profile `evidence-v1` scans a hash-verified, kernel-sealed in-memory snapshot before structural checks and rechecks the original file before publication. PDF accepts strictly parsed non-encrypted documents without active actions, embedded files or remote references (at most 200 pages). CSV accepts bounded UTF-8 comma-separated syntax (100,000 records, 256 columns, 64 KiB fields); business mapping is 024. TXT is UTF-8 without NUL/binary controls; EML is single-part plain UTF-8/ASCII text without HTML/attachments or encoded bodies, with bounded headers. Empty/malformed/mismatched/unsupported/unsafe inputs receive distinct safe reasons. No untrusted HTML is rendered. Parsers run in disposable Linux subprocesses with 256 MiB address-space, 30-second CPU/wall, bounded output, no inherited environment credentials and syscall denial for network creation, new file opening, process creation and execution.

Owner-scoped downstream reads use `src.evidence_validation.validated_reader` inside an already authorized organization transaction. Unattended 024 work uses a separately authorized live-claim descriptor and the same private reader mechanics, plus a sealed snapshot; it does not fabricate an owner principal. Both paths require a succeeded current-policy attestation matching the document hash and recheck actual private regular-file bytes. They expose no HTTP download route. Validated means security profile passed; it does not mean normalized, finalized, batch ready, analyzed or business-cleared. Admitted evidence, including failed content, stays retained; transfer cleanup does not delete it. Use an administrative organization validation fence to stop publication before lifecycle operations; reset first stops API consumers and owns the exclusive storage locks.

See the [023 task record](../tasks/xSyncrAI-023.md) for executed acceptance evidence and review status.

## Structured normalization (024)

024 adds a separate automatic Linux/Compose normalizer after the
security gate. Explicitly upgrade to `app_0010` using the administrative migration
procedure before enabling `SYNCRAI_NORMALIZATION_ENABLED=true`; startup never
migrates. Native diagnostics/staging keep normalization disabled. This section
describes its runtime contract; [024 verification](../tasks/xSyncrAI-024.md) owns
delivery evidence and review status.

`structured-v1` / `fixture-v0.1` recognizes invoice, supplier, PO and receipt
CSV by the exact ordered header tuples in [fixture contract §6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#6-record-schemas).
Names do not choose adapters. UTF-8, comma delimiters and RFC 4180 quotes are
required. BOMs, unknown/extra/duplicate/reordered headers, header-only files,
blank records and inconsistent row widths fail with `invalid_mapping`; no
partial normalized document is published. No mapping editor or aliases exist.

Raw records and parsed cell text remain separate from typed values. CSV record
1 is the header; the first data row is record 2, including when quoted cells
span physical lines. Cell citations remove only CSV quoting escapes. Numeric
validation uses exact decimals, scales 3/4/2 and capacities below 10^12/10^12/10^16
for quantities/prices/money. It accepts redundant zeros without rounding and
retains every applicable finding. Missing tax/shipping/discount remain unknown.
Malformed/excess-precision/out-of-capacity values remain raw with unknown typed
values; unsupported in-capacity values remain classified and unapproved.

Invoice grouping is document plus valid source record ID. Missing/invalid
grouping keys retain individually attributable unmapped rows. Conflicting
headers and repeated line numbers produce findings, never arbitrary selection,
summing or extra invoices. Reference row occurrences remain separate, with
same-document key conflicts visible; downstream matching must not double-count
identical receipt interpretations or treat conflicting versions as confirmed.
Normalized invoice tables precede cases: successful normalization creates no
case, ready batch, finalized evidence or analysis request. Later finalization
and provenance work consumes the retained values/references without reparsing.

Saved email supports only the security-approved single-part plain-text EML
profile, retaining 7bit/8bit UTF-8/ASCII restrictions. Available From/Date/
Message-ID/To/Subject metadata and all raw header occurrences survive. Unique
header values preserve whitespace/folding excluding the name and colon;
missing values remain null and repeated fields have explicit ambiguity findings
with no unique-header citation. Parsed sender requires one valid mailbox;
parsed date requires a timezone. The raw value remains even if parsing fails.
EML canonical body changes CRLF/lone CR to LF only; body/header offsets count
Unicode code points with exclusive ends. Sender metadata confers no authority;
semantic claims are not extracted. TXT reports `unsupported_layout`; PDF reports
`extraction_deferred`, preserving their independent security-validation result.

Batch inspection adds optional `normalization` with state, adapter/schema version,
safe reason and record/finding counts. Record count means input CSV data rows
(including retained unmapped rows), or one email; unknown counts are null.
States are pending/running/retry_wait/succeeded/failed/deferred. Success can
carry findings and unknown values; it is not business validity. Responses omit
raw rows, bodies, paths and service credentials. The owner organization/role
boundary and existing denial responses remain authoritative.

The normalizer has two slots, 90-second database leases with 20-second renewal,
two-second discovery and retry backoff capped at 60 seconds. It holds private
reader ownership through sealed-snapshot parsing and publication, rechecks
current hash/policy/claim/fence and publishes all output atomically. Parsing has
256 MiB address-space, 30-second CPU/wall and 128 MiB total/16 MiB record output
bounds with no network/file/process access. Output expansion fails explicitly;
large valid input is not permission for unlimited citation expansion. Database
publication has a 60-second deadline on a separate connection.
Normalizer-owned database connections also enforce client I/O deadlines and
close a stalled connection on the owning thread rather than waiting indefinitely
for server cancellation. Control waits are at most ten seconds, connection/pool
admission five seconds, and publication has an overall sixty-second budget;
pooled connections reset these bounds before reuse. Shutdown stops
new claims and reaps readers/children before reset removal. Compose provides
180 seconds for both consumers to quiesce. `/health/normalization` reports
normalizer readiness separately from API liveness and security validation.

## Authorized original content (025)

`GET /api/v1/organizations/{organization_id}/documents/{document_id}/content`
uses the current owner session and selected organization's read permission:
owner, reviewer and viewer may retrieve their organization's evidence. No
client path, storage key, filename or MIME override is accepted as authority.
Missing credentials return 401; forbidden membership returns 403; foreign and
missing documents have the same correlated 404 before private storage access.
Other credential classes confer no owner authority.

A document must be admitted, validated/finalized, and have a succeeded
`evidence-v1` attestation matching its hash and detected profile. Otherwise it
returns 409 `evidence_unavailable` without opening bytes. Normalization pending,
failure, findings or deferred extraction do not prevent retrieval of a safe
original. Retrieval creates no cases, finalization, analysis or clearance.

Preparation verifies the attributable regular file and a complete immutable
copy, including exact size/hash and the reader's exit checks, before returning
any bytes. Missing, changed or symlinked storage returns safe 503. The original
reader and database transaction close before HTTP delivery. Revocation ordered
before authorization denies access; a preparation ordered first may deliver its
verified copy after revocation. Reset cannot remove files during an active read;
a completed copy does not retain original storage ownership.

The detected profile selects PDF inline as `application/pdf`, TXT/EML inline as
`text/plain; charset=utf-8`, and CSV attachment as `text/csv; charset=utf-8`.
EML retains original headers/body; no active email HTML is rendered. CSV stays
original evidence, including formula-like text; download is not spreadsheet
formula sanitization. Safe bounded filenames include an ASCII fallback and
encoded Unicode. Responses set exact Content-Length, no-store, nosniff and
no-referrer; plain text also has a restrictive sandbox CSP. Range and conditional
headers still receive a fully checked complete 200; no cache validator or partial
response is emitted. No explicit HEAD operation is provided.

Two content slots per API process bound both preparation and buffered delivery.
Saturation yields safe 503. Preparation has a 30-second budget with bounded
PostgreSQL client I/O and chunked private reads; delivery has a 60-second budget.
Disconnect/cancellation releases resources after owned preparation has stopped.
OS-level blocked filesystem syscalls cannot be forcibly interrupted; supported
storage is the local private volume and reset waits for live readers. Slow HTTP
clients retain a bounded response buffer, never original-file or database locks.

Verification uses disposable synthetic data only:

```bash
backend/.venv/bin/python -m database.verify_content
backend/.venv/bin/python -m scripts.verify_content_demo
```

The first command checks real sessions, restricted PostgreSQL roles/RLS,
revocation ordering, private storage and reset exclusion. The second creates a
unique Compose project, runs real ClamAV validation and independent normalization,
retrieves all source profiles, checks tenant/malware denial and restart/tampering,
and removes only its own project resources. Neither migrates developer data.
See [025 delivery record](../tasks/xSyncrAI-025.md) for executed results and limits.

## Intake audit and field provenance (026)

Apply `app_0011` explicitly using the database migration target profile, with
validation/normalization consumers paused during adoption. Run from the root:

```bash
backend/.venv/bin/python -m database.manage upgrade --config /private/path/target.json --history app
backend/.venv/bin/python -m database.provenance_backfill --config /private/path/target.json --batch-size 100
```

The second command requires the migration capability, commits bounded batches and
can be interrupted and resumed. Repeating it reports zero adopted rows when
complete. It reads retained database references, never original private files.
Do not enable consumers or provenance inspection until adoption completes.
No startup migration/backfill runs. Persistent target upgrades are operator actions.

New references publish immutable `field_provenance` inside the normalization
transaction. CSV records/columns and EML canonical Unicode offsets retain exact
cited text. Unmapped rows and email metadata have explicit reference targets;
no business identity is invented. Method is `deterministic_adapter` version `1`,
with actual adapter/schema versions and uncertainty `not_applicable`, without a
confidence score. Findings remain associated through source/normalization context.
`created_at` is the provenance recording time; `source_processed_at` records known
processing context. Historical event attribution that cannot be recovered stays
`legacy_unknown`; old events and evidence are not rewritten.

Authenticated owner/reviewer/viewer read routes:

- `GET /api/v1/organizations/{organization_id}/batches/{batch_id}/audit-events`
- `GET /api/v1/organizations/{organization_id}/documents/{document_id}/provenance`

See [candidate 6.2.0 examples](contracts/provenance-6.2.0.md) for response fields and errors.
Each returns `availability`, safe `reason`, `items` and `next_cursor`, with no-store.
Use `limit` (default 50, range 1–100) and the returned opaque `cursor` for the next
page. Every page reauthorizes. Pages capture an upper timestamp/ID boundary and
use keyset ordering. Citation fragments include code-point start/end, total raw
and normalized lengths and `complete`; concatenate fragments of each provenance
ID to recover exact text. Each serialized page stays below 1 MiB. Deferred PDF
has no fabricated fields; security-ineligible documents return no raw citations.
Missing adoption returns 503. These database-only reads do not open original files.

Audit metadata contains only allowlisted IDs, safe reason codes and counts;
credentials, storage paths and raw evidence are excluded. Actor identities remain
separate from service processing identities. Inspection does not finalize intake,
create a case or authorize business outcomes. UI remains a later story.

Verify with `backend/.venv/bin/python -m database.verify_provenance` from the root.
The verifier uses only harness-owned disposable PostgreSQL. Downgrade is refused
on ordinary targets and when provenance has downstream references; use a forward
correction to preserve populated history. Roll back feature activation first.

## Explicit owner intake finalization (027)

Apply `app_0012` explicitly before deploying this API; startup never migrates.
Current owner/reviewer WRITE memberships may POST
`/api/v1/organizations/{organization_id}/batches/{batch_id}/finalize` with the
owner cookie, trusted Origin, `X-CSRF-Token` and a new `Idempotency-Key`:

```json
{"included_document_ids":["11111111-1111-4111-8111-111111111111"],"excluded_document_ids":[]}
```

Use real admitted UUIDs from batch inspection. Both arrays are required, unique
and disjoint; together they must cover every admitted document. At least one
included document must have current successful `evidence-v1` validation. Only
terminal security-failed documents can be explicitly excluded. Pending validation,
omissions, invalid attestations and live initial transfers return 409
`batch_not_ready`. Failed non-admitted uploads remain inspectable and recoverable
but do not block a valid admitted inventory. Request JSON is bounded to 32 KiB
and ten seconds. Duplicate/invalid UUIDs return 422; oversized bodies return 413.

201 returns an immutable receipt with ID, batch ID, `ready` state, actor user ID,
commit timestamp and canonical included/excluded arrays. Same organization/batch/
key and equal sets return the identical receipt with 200, including after restart;
array order does not affect equality. Changed sets return 409
`idempotency_conflict`. Another key after finalization returns 409 `batch_closed`.
Every attempt and replay rechecks current authority. Receipt, membership,
document promotion, batch readiness and safe audit history commit together.
The existing audit-events API exposes the attributable `batch_finalized` event.

Finalization freezes ready membership. New uploads are refused before file
staging, but admitted-upload replay still returns the exact original ordered
mapping, including excluded documents. Batch GET adds nullable `finalization`;
its included set defines ready evidence. Full intake inventory still includes
excluded files and staging/failure/cleanup history. Exclusions do not delete files,
change their original identities, grant content access or erase security failures.

`ready` means intake finalized. Security-valid PDFs can still await extraction;
TXT/normalization failures remain explicit. Finalization does not create cases,
start analysis, confirm matches or authorize payment. All later original readers
still verify private byte integrity; finalization neither moves files nor claims
filesystem/database atomicity. Existing normalization consumers can finish after
finalization. Legacy ready batches remain inspectable without invented receipts.

Use the existing explicit cleanup command above for expired non-admitted attempts
and replay temporary files. It retains all admitted originals, including exclusions;
failed deletion is visible and retryable, and a crash after removal can be safely
retried. No startup deletion or new unattended cleanup authority is introduced.

Story 054 owns the New batch/progress/Batches/Evidence Library browser integration.
Show real intake and normalization states and obtain explicit failed-file
exclusion; the mock's fixed immediate analysis results are simulation mechanics.
See [027 evidence](../tasks/xSyncrAI-027.md) and contract candidate 7.0.0.

## Persistent intake browsing (054)

Authorized owners, reviewers and viewers can use:

- `GET /api/v1/organizations/{organization_id}/batches`
- `GET /api/v1/organizations/{organization_id}/documents?batch_id={batch_id}` (batch filter optional)

Both return `{items, next_cursor}` with a default page size of 25; `limit` accepts 1–100. Follow the returned `cursor` without interpreting it. Ordering is descending creation time/UUID; pages are not a frozen snapshot. Refresh begins a new traversal. Cursors are bounded and bound to collection, organization and filter; invalid/scope-mismatched input returns 422. Foreign/missing batch filters both return 404. Every page reauthorizes current read access and returns no-store correlated responses.

Batch rows include identity, organization, name, state and creation time. Document rows include admitted identity, batch/occurrence/ordinal, filename/media declaration/byte count, safe security and normalization summaries, and `unfinalized`/`included`/`excluded` disposition. Failed and excluded admitted files remain visible; non-admitted temporary transfers appear only in batch inspection. Collection metadata grants no content authority. Continue to use the content endpoint for safe original access and the detail endpoint for attempt history and finalization receipts.

The React `/batches`, `/batches/{batch_id}` and `/evidence?batch_id={batch_id}` pages use these APIs. Intake finalized means admission is closed with a retained receipt; it does not start reconciliation. No new table, grant or backfill is required: collection queries use current application SELECT authority and organization indexes. Verify with `backend/.venv/bin/python -m database.verify_collections` on a harness-owned disposable database, and the collection assertions in `database.verify_finalization`.

For example, an empty library returns `{"items":[],"next_cursor":null}`. A batch page has this shape (synthetic identifiers):

```json
{"items":[{"id":"30000000-0000-4000-8000-000000000001","organization_id":"20000000-0000-4000-8000-000000000001","name":"Synthetic intake","state":"staging","created_at":"2026-11-12T00:00:00Z"}],"next_cursor":null}
```


## PDF structural preparation boundary (072)

`src.pdf_preparation.prepare` invokes 046's canonical Linux child without provider
credentials. The backend image explicitly packages only `extraction_child.py`,
`extraction_pdf.py` and `extraction_values.py` from workflow source under
`/opt/syncrai-pdf`; it does not vendor a second layout algorithm or install the
workflow service. Both environments use pdfplumber 0.11.10. The child retains
046's memory/CPU/syscall restrictions, a 15-second deadline and 256 KiB output
limit. The parent validates the closed structural output and always reaps an
unfinished child. Unsupported hosts fail explicitly.

Preparation supplies exact text regions and technical line positions, not valid
business values or clearance. The caller remains responsible for current
security/byte authority and fenced durable publication. This helper and build
input alone do not enable PDF readiness, create cases or dispatch paid extraction;
those integration tasks remain tracked in 072. The executable Linux probe is
`tests/pdf_preparation_linux.py`; native parent-boundary tests use controlled
children and make no provider calls.


Explicit migration `app_0022` installs separate preparation work/results and
immutable technical source/line anchors. The normalizer starts one independent
PDF preparation slot; old schemas leave that slot unavailable without changing
CSV/EML normalization. Deferred PDF normalization is never relabeled successful.
Only current admitted, security-validated, hash-matching PDFs can be claimed.
Claims expire and fence obsolete workers, including expiry during publication
lock waits. Infrastructure failures retain bounded retry scheduling; unsupported
layouts and invalid/private bytes remain inspectable failures. Publication creates
no cases, normalized business values, analysis outcomes or model calls.

Run `backend/.venv/bin/python -m database.verify_pdf_preparation` from the root for
owned disposable PostgreSQL verification of upgrade, crash/reclaim, post-lock
fencing, atomic anchors, runtime-role denial and retained history. Deploy through
explicit database upgrade, never startup migration. Populated downgrade is
refused; disable the consumer and use forward repair while retaining evidence.
PDF Start analysis remains blocked until the subsequent 072 integration lands.
