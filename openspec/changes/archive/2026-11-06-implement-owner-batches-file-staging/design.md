# Design

## Context

See [proposal](proposal.md) for motivation and scope. `backend/src/apis/__init__.py` currently registers accounts, health and diagnostic routers only. `app.batches`, `app.ingestion_occurrences` and `app.documents` already exist with tenant RLS and generated-key metadata, but have no durable file order or transfer-attempt lifecycle. `backend/src/authorization.py` offers synchronous transaction callbacks; its guide prohibits streaming under authorization locks. Compose already mounts `/data/quarantine` and `/data/evidence`. Demo reset currently refuses every evidence file.

006 and 008 are Done. 013's archived foundation is available but the story is In Review; real batch/storage routes must contribute their own restricted-role and revocation evidence. The user confirmed whole-request admission on November 6, 2026. The remaining choices below are proposed implementation decisions, not prior product approvals.

## Goals / Non-Goals

**Goals:** implement a bounded, recoverable staging boundary using existing tenant authority and immutable retry semantics; make incomplete operations inspectable; preserve filesystem/database consistency during cleanup and demo reset.

**Non-Goals:** document scanning, detected-type claims, parsing, previews/downloads, case creation, analysis, client submissions, UI implementation, or automatic fixture submission. 054 owns the New batch UI; its batch name, ordered filename preview and future status display must use these API results. The mock's immediate fixed analysis result is a simulation, not a staging response.

## Decisions

### D1. Organization-scoped API and explicit wire contracts

Use `/api/v1/organizations/{organization_id}/batches`: POST creates `{name}` and returns 201 with batch identity/name/state; GET `/{batch_id}` returns batch state and ordered intake entries; POST `/{batch_id}/documents` accepts `multipart/form-data` with repeated `files` parts and one `Idempotency-Key` header. Part order defines submitted order. Reject unknown fields, missing/duplicate key headers, malformed metadata and empty file lists. No organization/user/role fields in bodies grant authority.

Successful upload returns 201 for first admission, 200 for replay, with the existing `IntakeOccurrence` representation. Batch inspection supplies document ID, ordinal, original filename, declared media type, server hash/length and state; omit private keys and paths. Pending and failed transfer entries have attempt identity/status/failure/cleanup fields, not a fabricated `IntakeOccurrence`. Reject malformed input with safe 422, unsupported declared format with 415, size/count bound with 413, transfer timeout with 408, storage/authority outage with 503; use existing 401/403/404 protections and correlated no-store envelopes. Add `intake_in_progress` and `intake_failed` 409 codes with safe retry guidance in endpoint contracts. A failed reserved operation requires a new key; this is distinct from replaying a previously admitted operation whose later validation failed.

Architecture's unscoped planned paths are illustrative; document this organization-qualified route choice during apply. Publish live OpenAPI and contract snapshots using the existing release/consumer checks, preserving released foundation files and its payload-equality semantics.

### D2. Streaming authorization without long database locks

Add a dedicated guarded streaming registration method alongside `OwnerRouter.operation`, sharing cookie, Origin, CSRF and error handling. Do not mark an ordinary unguarded route as owner-authorized. Preflight uses `BusinessStore.run` to check current authority and scoped batch existence and commit a transfer reservation before the request body can spill to disk. Multipart parsing must be incremental after that step; framework eager `UploadFile` parsing/spooling before authorization is unsuitable.

Stream outside the database transaction. Reenter the same transaction-bound permission boundary for admission, locking the batch, operation and attempt. Recheck expiry/revocation and CSRF there; a preflight principal cannot authorize admission. A denied final check leaves bytes private and non-admitted. A short-lived preflight grant permits only writing the reserved temporary attempt, never reading evidence or admitting it. Stop all runtime writers and confirm no mounted writer remains during reset; a database fence alone cannot stop an already reserved stream. Add this streaming path to route-inventory and real HTTP acceptance checks.

### D3. Durable operation and attempt model

Add an additive app migration after the actual current head (observed app_0007); do not edit historical SQL. Introduce organization/batch-scoped intake-operation records with unique `(organization_id, intake_scope, idempotency_key)`, state `receiving/admitted/failed`, fingerprint version/value, admitted occurrence reference, safe failure code, absolute deadline and timestamps. Operation scope is exactly `owner-batch:<batch UUID>`.

Introduce transfer attempts with operation reference, generated attempt UUID/key prefix, kind initial/replay, deadline, state and cleanup status. Persist document ordinal on admitted documents with unique `(organization_id, occurrence_id, ordinal)` and tenant-consistent relationships. Store admitted ordered mapping explicitly through ordinal, never timestamps/names/hashes. A reservation is not an occurrence admission. On admission, create the occurrence and all document rows, mark operation admitted and write an application audit event in one authorized transaction. No change to a batch's analysis context or ready state is inferred from staged uploads.

Use xs_app RLS and narrow grants for these app-owned records; auth/workflow/evaluation roles gain no intake access. Add catalog/parity and populated-upgrade checks. Existing document states remain unchanged; transfer lifecycle lives separately. Leave historical documents with a nullable ordinal rather than inventing historical submission order; deployed scaffold data is not assumed empty. If an old occurrence lacks a verifiable payload/order, reject its new runtime replay safely rather than inventing an ordered mapping.

### D4. Equality, concurrency and terminal failure

Fingerprint v1 is SHA-256 over UTF-8 canonical JSON with sorted object keys, no insignificant whitespace and a version marker, containing immutable normalized operation metadata (batch UUID) and an ordered array of exact accepted filename, declared media type, computed SHA-256 and integer length. Multipart boundary, transport correlation and idempotency key are excluded. Filename values preserve accepted Unicode text; media types use lower-case type/subtype and reject parameters. Do not trim filenames or trust client digests. Persist the canonical payload/version so equality remains reproducible across releases.

The unique operation identity serializes initial reservation. A live receiving operation returns 409 `intake_in_progress` with bounded retry guidance; it never creates a competing occurrence. A failed operation returns 409 `intake_failed`; clients inspect it or use a new key. Requests rejected before reservation do not consume a key. For admitted replay, reserve a separate bounded replay attempt, hash the uploaded bytes in private temporary storage, compare with the persisted canonical payload, then return the stored mapping or 409 `idempotency_conflict`. Never mutate admitted files/validation state on replay. Serialize concurrent replay attempts per operation; a live competing replay returns in-progress. A new key always creates a distinct operation and occurrence.

A receiving operation expires after a proposed 5-minute absolute transfer deadline; expiry is checked in admission and recovery. No lease renewal extends that bound. Crashes before admission produce a terminal failed operation and cleanup-eligible files, even if all bytes arrived. Crashes after admission replay successfully. This intentionally avoids guessing whether a partially received original payload equals a retry.

### D5. Private storage and bounded resources

Use quarantine layout `owner-intake/v1/<attempt UUID>/<generated file UUID>`; no user string becomes a path. Keep successful admitted bytes in their generated quarantine location until 023 owns validation/promotion. Write exclusively, reject symlink traversal, enforce root containment through safe directory/file handles, and fsync files/directories before admission commit. Never serve either private root statically. Maintain a small server-generated attempt manifest anchored to the committed reservation for attribution/recovery; it contains generated identities and safe size/hash data, no evaluation labels.

Proposed owner-envelope defaults reuse documented client defaults without claiming they were already owner policy: 10 files, 10,000,000 bytes per file, 50,000,000 aggregate file bytes, 1,000,000 additional multipart bytes, bounded headers/filename lengths, and a 5-minute transfer deadline. Count actual chunks including unknown-length bodies; reject before crossing bounds. Reject absent/unrecognized extensions and declared media types outside the PDF/CSV/TXT/EML mapping, allowing octet-stream only when the supported extension declares the candidate format. This is an admission filter only; 023 must detect type and scan before any parser. Configure concurrency and aggregate reserved disk quotas with fail-closed capacity rejection so parallel requests cannot bypass resource bounds.

Alternative considered: buffer the complete request in memory, or hold an authorization transaction while streaming. Both create avoidable resource/lock pressure. Partial admission would require a new result contract and was explicitly declined.

### D6. Explicit cleanup and recovery

Provide an explicit maintenance command, never startup deletion. It first marks expired receiving operations failed through an authorized maintenance scope and acquires exclusive attempt ownership; live transfers are excluded using an interprocess attempt lock also held by writers. Cleanup retries unlinking only non-admitted initial attempts and replay temporary files under verified roots. Admission and cleanup ownership must serialize; an expired writer cannot admit. A lock holder is stopped or released before deleting its files. Preserve the admitted attempt and original ordered mapping indefinitely for this slice.

Recovery identifies reserved attempts even if manifest creation or its DB update failed, using committed generated prefixes. Unknown paths/symlinks are refused and reported without following them. Disk failure after reservation leaves cleanup pending; missing already-deleted temporary files are idempotent success. Failed cleanup remains inspectable. Cleanup logs counts/IDs/codes, never contents or caller-supplied paths. Maintenance capability must be narrowly app-scoped and audited, not a new workflow or HTTP authority bypass.

### D7. Demo reset extension precedes enabling demo writes

Preserve the 021 target proof, fixed project/database, exact confirmation, single-operator lock, D7 service stop/quiet checks, database fence and non-demo-account count. Add every intake/cleanup writer to the inventory. Stop and verify writers, including existing streams, before inventory. Recheck mounted containers after inventory. API restart after a fence cannot write because no reservation can commit; a previously reserved process must have been stopped.

Inventory fixed roots using a one-shot helper whose volume identity comes from the proven Compose project, never a database path or caller target. Attribute files only to generated intake layout and reservation/manifests; refuse malformed/unattributable entries before destruction. Record a durable inventory and `removing-files` reset phase before the first unlink. That first unlink becomes the destructive point: never release the old database/services afterward, even if the original database still exists. Remove inventoried files idempotently, check for unexpected additions, then replace/migrate the database under the existing fence. Empty-volume postcheck must pass before runtime access and service restoration. Extend journal classification/recovery so a rerun can finish without relying on deleted rows. Tests must interrupt every file/removal/database boundary and prove neighbor-project sentinels survive.

Setup still only prepares host fixtures; it does not submit them. Update status wording to distinguish prepared files from separately submitted runtime intake. No seeded evaluation data or live data is introduced.

## Risks / Trade-offs

- Additional operation records and replay temporary bytes increase disk use; bounded concurrency/quotas and explicit cleanup contain it.
- Failed transfers consume their reserved key; explicit terminal status and new-key guidance make this observable while avoiding accidental partial resumption.
- Reset now deletes attributable evidence; prove containment and fault recovery in disposable projects before enabling demo writes.
- Scanning is downstream; keep every admitted file staged with no preview/parser/analysis route, even when its extension appears supported.
- 022 does not complete all 013 acceptance; record only the real batch/storage evidence delivered here.

## Migration Plan

Implement and verify additive migration, contracts, transport and private storage in disposable targets first. Complete reset extension and fault tests before enabling demo intake. Apply migrations explicitly; startup never migrates or cleans up. Missing business database/private-root configuration fails intake safely without breaking public health/demo diagnostics. Document host and Compose configuration and maintenance commands. Roll back by disabling intake and cleanup writers and retaining bytes/rows; use additive corrections on persistent databases. Destructive downgrade tests run only in disposable harnesses.

## Open Questions

None blocking the plan. The numeric owner envelope, operation failure codes and maintenance command spelling are proposed defaults to review with this artifact; changing behavior requires updating the corresponding spec/design before apply.
