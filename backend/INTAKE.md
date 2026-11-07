# Owner batches and private staging

Story [022](../tasks/xSyncrAI-022.md) introduced application-owned batches and whole-request file admission. Admission establishes private staged identities; [023](../tasks/xSyncrAI-023.md) adds the automatic Linux/Compose security gate described below. Normalization remains 024 and the New batch UI remains 054. There is no evidence preview/download, business normalization, case creation or analysis route in this slice.

## Setup and migration

Use the [app-only business capability](AUTHORIZATION.md#explicit-local-setup-and-migration). Apply the current application head (`app_0008` admission and `app_0009` validation) explicitly with the existing `database.manage upgrade --history app --config ...` command. Startup never migrates or removes files. Configure `SYNCRAI_INTAKE_QUARANTINE_ROOT` as an existing absolute private directory writable by the API. Its ancestors must be real directories, not symlinks; on macOS use `/private/tmp/...` rather than `/tmp/...`. Intake returns a safe 503 if configuration or storage is unavailable; health and the sample diagnostic remain independent.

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

For 024, use `src.evidence_validation.validated_reader` inside an already authorized organization transaction. It requires a succeeded current-policy attestation matching the document hash and rechecks the actual private regular file bytes. It exposes no new HTTP download route. Validated means security profile passed; it does not mean normalized, finalized, batch ready, analyzed or business-cleared. Admitted evidence, including failed content, stays retained; transfer cleanup does not delete it. Use an administrative organization validation fence to stop publication before lifecycle operations; reset first stops API consumers and owns the exclusive storage locks.

See the [023 task record](../tasks/xSyncrAI-023.md) for executed acceptance evidence and review status.
