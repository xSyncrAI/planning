# Design

## Context

See [proposal](proposal.md) for motivation and story links. `backend/src/intake.py` creates admitted document rows only after durable private storage and current owner authorization. `intake_storage.py` uses generated keys, no-follow directory handles and shared locks; cleanup excludes admitted files. `apis/intake.py` already exposes document state/failure, but has no validation progress. `backend/migrations/versions/app_0008` owns current admission persistence. `localdev/manage.py` streams small dependency-test bytes to ClamAV; this is not a production bounded scanner adapter. Compose mounts private evidence only in the API and keeps scanner ports private. API lifespan currently owns account/business resources, without a consumer loop.

The [new validation contract](specs/evidence-validation/spec.md) complements existing owner admission and stable mapping contracts. The [environment delta](specs/local-development-environment/spec.md) explicitly replaces the previous blanket deferral of workers. Story 022 remains In Review; its archived implementation, not a new admission design, is the baseline.

## Goals / Non-Goals

**Goals:** durable automatic per-document work, narrow service authority, immutable byte identity, bounded hostile-input handling, observable outcomes, safe restart/reset.

**Non-Goals:** normalization or business-schema mapping, document previews/downloads, client invitation/finalization, analysis jobs, case creation, frontend screens or automatic payment authority. No accepted-evidence relocation is required; retaining validated files in private quarantine avoids introducing a second filesystem commit boundary.

## Decisions

### Automatic application-owned consumer

Run a supervised consumer task in the API lifespan on Linux/Compose when business intake and validation configuration are enabled. Native host startup retains diagnostics and staging with validation disabled; explicitly enabling validation on an unsupported platform fails configuration without a weaker fallback. It uses bounded thread/subprocess work rather than blocking the event loop. Database-free diagnostics keep validation disabled. Compose and demo enable it explicitly and start ClamAV; shutdown cancels polling and stops owned parser processes before closing database resources. Multiple API processes are safe because claims live in PostgreSQL. A separate daemon would add deployment/secrets/reset surfaces without improving this MVP boundary; the durable claim protocol allows that deployment later without changing behavior. This is a validation consumer, not the analysis worker of 039/045.

Discover eligible admitted documents by durable database query, including pre-023 admitted rows. Do not depend on an in-memory enqueue after upload commit. Poll every two seconds with bounded batches, initially two concurrent documents per API process. Per-document leases last 120 seconds with renewals every 20 seconds; all external work has a 60-second absolute attempt deadline. A monotonically changing claim token must match on renew/finish; an expired claim cannot publish. No database transaction spans scanning or parsing. Shutdown/crash leaves reclaimable work. Infrastructure retries use persisted exponential delays from five seconds to five minutes with jitter; no tight loop or eventual false success. Terminal content failures require a new upload to retry; no public override or force-clean endpoint is added.

### Narrow persistence and authority

Add a new explicit app migration after app_0008: validation work/outcome metadata keyed to organization/document, state, claim token/expiry, attempt count/next retry, policy version, detected profile, safe reason and scan metadata. Keep declared media type separate from detected profile. Preserve all existing document IDs/order/hash/fingerprint fields.

Provide fixed-search-path, PUBLIC-revoked security-definer claim/renew/finish operations with checks for admitted membership, current claim, permitted transition and reset/organization fence. The existing app runtime uses only these reviewed capabilities; no table-owner credentials or broad cross-tenant updates. Cross-organization discovery returns only bounded service work descriptors, never browser authority. Record claim/result audit with explicit system validation actor and correlation. Human session expiry after lawful admission does not cancel system validation; organization deactivation and reset do fence publication. Client intake authority checks remain for that later workflow.

Use document `staged` for pending work, `quarantined` while running or awaiting a dependency retry, `validated` for a successful security profile, and `failed` for terminal content/integrity failure. Separate validation status distinguishes pending/running/retry-wait/succeeded/failed; do not overload failure_code to imply a terminal scanner outage. No transition to finalized or batch ready is introduced. Do not mutate existing validated/finalized historical rows without explicit provenance; expose unknown validation provenance as ineligible for new downstream consumption.

### Byte identity and containment

Open only admitted generated keys through existing no-follow directory traversal; require regular files and persisted length/hash equality. Hold a shared root/file reader lock compatible with upload locks; reset takes exclusive ownership only after database fencing and consumer shutdown. Create a bounded Linux memfd snapshot, verify its recorded identity and apply irreversible write/grow/shrink seals. Stream that sealed descriptor to ClamAV, then rewind it for structural checks, so concurrent filesystem mutation cannot introduce unscanned parser bytes. Recheck the original private file before publishing success. Compare hash again before success; persist hash, profile, policy version and scanner metadata as the attestation. Downstream 024 must use an authorized accessor that verifies attestation and bytes before parsing; no public path or direct raw-key consumer is supported. Missing, altered, symlinked or unknown files fail with storage-integrity reasons. Retain admitted failures; existing non-admitted cleanup semantics and the retained storage-slot budget remain unchanged.

### Scan first and bounded format profiles

Use a dedicated adapter for ClamAV INSTREAM with bounded response framing, chunk lengths, configured host/port, five-second connection timeout and the shared absolute deadline. Only an explicit clean response succeeds. FOUND is terminal malware detection; errors, missing signatures, stream-limit responses, truncation and timeouts are retryable scanner failures. Capture sanitized engine/signature version where supported; raw signature names are not exposed in HTTP/logs. Scanner scan limit must cover the existing 10,000,000-byte per-file envelope and must not silently skip content.

The user approved Linux/Compose execution on November 7, 2026 after native macOS rejected RLIMIT_AS and its stricter Seatbelt profile aborted. No native macOS parsing fallback is supported. The runtime image installs libseccomp2; after loading trusted parser code, a seccomp filter denies network creation, new file opening, process creation and execution, and process inspection. The child receives only the evidence stdin and bounded result stdout, with no inherited environment credentials.

All structural parsing follows clean scan in a disposable Linux process with no network, bounded output, 256 MiB address-space and 30-second wall/CPU budget. Preserve the 60-second outer deadline; kill/reap process groups on timeout and shutdown. Use locked maintained parsing dependencies as needed, selected during implementation and recorded in service setup; no parser subprocess may inherit credentials. Reject rather than render, execute, repair, decrypt or fetch content.

Initial policy v1 defaults proposed for review:

| Declared profile | Post-scan acceptance |
| --- | --- |
| PDF | Header plus strict complete structural parse; reject encryption, actions/JavaScript, launch/remote references, embedded files, rich media and malformed/trailing non-whitespace content. At most 200 pages; inspect the complete object graph within resource bounds. |
| CSV | UTF-8, optional BOM, no NUL; strict comma-separated quoting and bounded records/fields, at most 100,000 records, 256 columns and 64 KiB per field. Business headers/mappings and numeric semantics remain 024. |
| TXT | UTF-8, optional BOM, no NUL or binary control bytes except tab/newlines; reject binary/container signatures. No HTML rendering. |
| EML | Bounded RFC message structure with UTF-8 plain-text single body; reject multipart, attachments, HTML and ambiguous transfer encoding; bound headers to 64 KiB total and 8 KiB each. Preserve bytes for later metadata normalization. |

CSV/TXT/EML have no uniquely trustworthy magic signature: declarations select a candidate profile only after binary/signature exclusion and profile validation. Store the validated profile rather than claiming generic MIME sniffing proves safety. Formula-like CSV cells are never evaluated; spreadsheet export protection belongs to its consumer. Empty files fail `empty_file`. Codes distinguish `type_mismatch`, `malformed_content`, `unsupported_content`, `unsafe_content`, `malware_detected`, `validation_resource_limit`, `storage_integrity`, `scanner_unavailable` and `scanner_error`. The last two remain retryable. Scanner success is not proof of general safety; the restricted structural profile is also mandatory.

### Inspection and integration contract

Add optional/nullable validation metadata to the existing typed DocumentState; preserve current endpoints, upload responses, status codes, occurrence mapping and retry semantics. Publish a new immutable contract candidate through existing exporter/compatibility/consumer provenance tooling; never edit 3.0.0 snapshots. Test old responses and additive new fields with frontend/workflow consumers. No new polling page is built here.

Experience references are [New batch and validation progress](../../../../mocks/index.html) and the [mock walkthrough](../../../../mocks/README.md). Their immediate fixed matching/review outcomes are simulation, not acceptance evidence. 054 owns appearance and real progress rendering; 023 supplies truthful scoped API states. The mock client-upload MiB calculation is not adopted: existing owner bounds remain decimal bytes as documented in 022.

## Risks / Trade-offs

- Restricted PDF/email profiles reject some otherwise legitimate files -> report stable unsupported reasons and keep raw evidence private; broader formats require a later explicit policy change.
- Hostile parsers and compressed objects can exhaust resources -> isolated process, no credentials/network, bounded memory/time/output, fail closed, regression fixtures.
- API reload or several replicas multiply polling/concurrency -> bounded per-process work, durable leases and token fencing; document deployment concurrency budget.
- Filesystem and database cannot commit together -> no relocation in this story, immutable attestation, reset locks and conditional outcome commit.
- Long scanner outage retains capacity -> visible retry-wait and readiness failure, capped retry frequency; never delete admitted evidence as transfer cleanup.

## Migration Plan

1. Disable validation while applying the additive application migration using existing explicit admin tooling; do not migrate on startup. Verify fresh and populated upgrades plus disposable downgrade/upgrade.
2. Publish additive inspection contracts, deploy disabled-capable runtime and configured scanner, then enable local/demo validation. Startup verifies configuration and reports dependency readiness separately from liveness.
3. Discover prior admitted staged documents through normal claims. Verify restart/reclaim, mixed outcomes, replay and reset before declaring delivery.
4. Roll back by disabling/quiescing the validator and retaining metadata/files. Prefer corrective additive migrations for persistent targets; do not downgrade or reset developer data automatically.

## Open Questions

No blocking scope or implementation questions remain. The implementation locks pypdf 6.21.4 and verifies the stated policy and isolation on Linux/Compose; the structural defaults above are implemented policy v1 for delivery review.
