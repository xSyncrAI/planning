# Design

## Context

See [proposal](proposal.md) for motivation and [normalization requirements](specs/structured-evidence-normalization/spec.md) for behavior. User decisions on November 8, 2026: EML-only saved emails; fixed versioned CSV schemas; automatic post-validation normalization with persisted progress and restart recovery.

Observed foundation:

- `backend/src/intake.py` and `apis/intake.py` own scoped admission and batch inspection. `evidence_validation.py`, `evidence_parser.py`, `evidence_child.py` and `intake_storage.py` implement automatic security validation, isolated interpretation and locked private readers. The existing parser returns a small security verdict, not business output.
- `validated_reader` requires an authorized owner transaction. An unattended consumer cannot replay an owner cookie or manufacture a `Principal` to call it. Validation already uses narrow service claim/renew/finish helpers with current hash and policy checks.
- The [application schema](../../../../docs/architecture/ddl/002-app.sql) has immutable source records/rows/findings, supplier/PO/receipt/email versions and field provenance. Invoice typed fields live in `case_revisions` and `case_line_revisions`, requiring cases. Source rows require a source-record FK, so invalid invoice grouping keys need an explicit raw-row retention path.
- Existing `email_versions` stores raw headers and canonical body but lacks parsed metadata and lossless repeated-header storage. Fixture contract §§4–9 and the maintained HTTP citation rules define exact values and locations; 023 accepts structurally safe CSV without business mappings and EML with missing business metadata.
- Dependencies 016/022/023 are delivered; 022/023 remain In Review. Existing uncommitted deadline guidance in backlog/rendering/task-index files is unrelated and must be preserved.

## Goals / Non-Goals

**Goals:** An application-owned deterministic adapter layer; immutable, recoverable source-to-typed publication; downstream-readable source references without requiring full 026 audit history; observable safe progress.

**Non-Goals:** Additional services or general adapter framework; configurable mappings; PDF extraction or TXT email parsing; semantic email claims; business relationship confirmation; case materialization, batch readiness, client submission, evidence preview/download, complete provenance/reviewer history, analysis or payment authority.

## Decisions

### D1. A separate application-lifespan consumer on Linux/Compose

Add a normalizer alongside, rather than inside, the validator. Discover eligible admitted documents by database query, so a crash between validation and normalization cannot lose an in-memory notification. Use two bounded consumer slots, short claim/heartbeat/publication transactions and parsing outside transactions. No work is performed inside uploads. Native diagnostics/staging keep background normalization disabled; unsupported explicit enablement fails configuration. Compose/demo explicitly enable it after schema upgrade.

Alternative: synchronous normalization during upload would couple request deadlines to parsing and lose post-validation recovery. An operator-only command contradicts the confirmed automatic behavior. Durable analysis jobs remain unrelated.

### D2. Versioned durable work and atomic output

Add `document_normalizations`, scoped by organization/document/adapter version, with pending/running/retry_wait/succeeded/failed/deferred state, schema version, validated hash/policy, claim token, lease deadline, attempts, next-attempt time, safe reason, counts and completion time. Pending security validation can appear as pending normalization but is never claimable. Claim only proven admission with a current succeeded validation and matching document hash. Documents admitted before deployment but with this attestation are eligible; historical or unadmitted documents are excluded.

Use a 90-second lease, renewal every 20 seconds, two-second discovery polling and infrastructure backoff of 2, 4, 8, 16, 32 then 60 seconds. Database time governs leases. Stale tokens, changed attestation, disabled intake authority or reset fences reject publication. Security/content/mapping/limit errors are terminal for the version; transient DB/storage availability errors retry. Missing files, symlinks and hash mismatches are terminal integrity failures. Restart reclaims expired running work. Completed versions do not rerun automatically; a future adapter-version migration must explicitly preserve or replace prior interpretations rather than appending duplicate typed versions.

Validate a complete bounded parser spool before publication. In one transaction, insert source records/rows, findings, typed versions, source references and completion summary, keyed to the normalization result. Roll back every insert on error. Stable per-result keys and uniqueness prevent duplicate publication across retries. Failed mappings have no typed partial result; preserved documents and safe diagnostics remain. A successful mapped document can have findings and unknown fields: succeeded describes processing completion, never business validity.

Alternative: row-by-row visible commits would leave apparently complete partial evidence. Updating security state to failed for a mapping error would conflate independent gates.

### D3. Narrow service authority and private byte access

Extend the existing app-capability service-helper pattern with claim, renew, descriptor and publish functions. Harden security-definer search paths, fixed role grants, tenant joins and database-side eligibility checks. Do not grant general table mutation or storage-key lookup, add admin runtime credentials, or impersonate an owner. An opaque live claim is required for scoped descriptor access and publication; ordinary owner inspection retains current server-authorized organization transactions and denial behavior.

Factor shared identity-checking private-reader mechanics from `validated_reader` for the normalizer's separately authorized service path. Both paths require current successful validation. Obtain a sealed snapshot of the recorded bytes and hold existing shared storage ownership through parsing and publication; recheck original bytes and attestation before commit. Reset/cleanup use the existing exclusive ownership protocol and database fence. A lost DB connection must not abandon a file-holding thread or child.

Alternative: feeding a synthetic principal into the owner reader would bypass its authorization premise. The existing app role is retained with constrained helpers instead of introducing a new broad role.

### D4. Fixed CSV dispatch and lossless field validation

Create a versioned adapter module for fixture contract §6 headers, exactly ordered as §8.1. Dispatch by the full header tuple, not filename or inferred data. Reject a BOM, blank/duplicate/reordered/extra/unknown headers, header-only documents, blank records and inconsistent row widths as `invalid_mapping`. No aliasing, automatic delimiter selection, trimming or numeric cleanup. Fixture files remain unchanged.

Retain exact raw record text separately from RFC 4180 parsed cells, including quoted multiline records and original line endings in the original document. Record counts follow the CSV parser's records, counting header 1; citations use parsed cell text without other normalization. Raw records are bounded by existing structural limits.

Apply fixture contract §§4–5 directly: exact case-sensitive identifiers; real ISO dates; source keys without NUL; integer capacities; decimal lexical rules and exact Decimal arithmetic; scale by meaningful precision; capacities; currency/unit/domain classifications. Store decimal strings in JSON and exact domain values in typed columns. Never use float or numeric-domain rounding to validate. Preserve all applicable findings with the contract's classification precedence. Missing nonstructural fields remain unknown; missing structural fields additionally make the group/line unusable. Unsupported in-capacity values remain attributable and classified, not business-approved.

Alternative: accepting arbitrary header reorderings or user mappings would need a separate mapping contract and UI; it is outside the agreed initial scope.

### D5. Source identity, grouping and pre-case persistence

Reuse `source_records`, `source_rows` and `source_findings` when a source group is representable. Invoice groups use exact `(document_id, source_invoice_record_id)`; reference groups preserve logical keys and every row occurrence. PO headers group by PO within a document with all conflicting headers preserved. Receipt and supplier row occurrences retain separate typed versions/locations, even if logical keys repeat. Generated technical source IDs for reference/EML containers are explicitly adapter-owned; source-provided business keys and Message-ID remain separate raw/typed fields.

Add a document/result-scoped immutable unmapped-row table for rows with missing/invalid grouping keys, carrying record number, raw record, parsed fields and findings. It avoids forcing an invented key into `source_records.source_record_id`. Valid siblings still normalize. Never group all missing keys together or truncate an over-capacity key into a valid one.

Add immutable normalized invoice header/line tables linked to source record/row and normalization result, with field classifications and the same decimal/text capacities as case revisions. Reuse supplier/PO/receipt typed-version tables through result associations. Add result associations/constraints sufficient to trace every output and retry safely. This keeps 024 independent of case creation; later finalization/case integration consumes these records instead of reparsing files.

Repeated invoice line numbers and header disagreements produce findings and unusable affected structure, without choosing a header, splitting groups or summing lines. Preserve each conflicting value; conflicted header fields are unknown. Reference occurrences are never collapsed by business-key uniqueness. Record same-document key conflicts; cross-document matching/conflict eligibility is a downstream responsibility using all preserved occurrences. Identical receipt interpretations remain distinct evidence but must not be summed as independent supply by downstream matching. 024 does not confirm relationships or compute coverage.

Alternative: creating cases just to use case revisions would prematurely couple normalization to finalization and analysis. Discarding invalid rows because existing source-row FKs require keys would violate evidence retention.

### D6. EML metadata and reproducible citations

Use the supported 023 profile only: RFC 5322 single-part text/plain UTF-8/ASCII, no HTML/attachments or encoded-body expansion. Do not broaden its 7bit/8bit transfer-encoding acceptance. Preserve all raw header occurrences with original field name/order and raw field-value text; exclude the name and colon while retaining folding whitespace under `eml-v1`. Store unique raw From/Date/Message-ID/To/Subject in email versions; repeated fields are null in the unique view with an explicit ambiguity finding. Keep absent metadata null. From is parsed only when it yields exactly one valid mailbox; Date requires a valid timezone-aware value, retaining raw timezone and a parsed UTC timestamp. Unparseable or ambiguous values stay null with findings. Source Message-ID does not deduplicate documents.

Decode the supported body and convert CRLF and lone CR to LF only. Store full canonical body and `normalization_version`. Extend email persistence with parsed sender/date and repeated-header storage, without treating metadata as authenticated. Body references use Unicode code points; header references use stored raw unique values. Emit no header citations for repeated fields. Expose body/document references for later semantic extraction, without inventing claim spans or extracting business assertions now. TXT fails with `unsupported_layout`; PDF is deferred with `extraction_deferred` and no text parsing.

Alternative: flattening all headers or using the email library's display-normalized strings would lose repeated fields and invalidate offsets. Treating missing fixture-required headers as a security failure would contradict 023's intentionally broader security profile.

### D7. Minimal source references now, full provenance later

Persist immutable result-scoped field references: organization, occurrence/document/source record or raw-row identity, field path, CSV/EML location, exact cited text and deterministic adapter/schema version. For every present CSV value, location is the cell; missing cells retain their location and empty raw text without claiming evidential support for a value. Keep normalized citation text separate and optional. Reference shape follows current `EvidenceReference` conventions; parser output never accepts evaluation labels or plan IDs as metadata.

This is source attribution required by 024. Story 026 adds the full actor/client/request/method/uncertainty/event lifecycle and later correction/conclusion provenance. Add only normalization lifecycle events with safe counts/version/reason as needed by service helper auditing; never raw bodies or private values in logs/audit.

### D8. Isolated streaming adapter output

Extend the Linux isolation pattern with a separate normalization entry point and bounded output protocol; retain the validator's 4 KiB verdict protocol unchanged. Trusted modules/codecs load before syscall restrictions. The parser has no credentials, network, arbitrary file opening, subprocess creation or execution; enforce 256 MiB address space, 30-second CPU/wall limit and process-group kill/reaping. Feed the sealed validated snapshot on stdin.

Stream typed, schema-checked records/findings to a private temporary spool capped at 128 MiB total and 16 MiB per JSON-lines record. Enforce aggregate counts as well as bytes, permit no caller-chosen path and unlink/reap spools on all exits. The parent reads bounded records incrementally rather than materializing the whole result. Keep 023's input envelope (10,000,000-byte files; at most 100,000 CSV records, 256 columns, 64 KiB per cell). Output expansion or limit exhaustion yields `normalization_resource_limit` with no partial publication; supported input size does not promise unlimited expanded citations.

The short claim/descriptor steps surround, rather than contain, parsing. Publication streams the already validated spool into transaction-local staging via bounded batches, with a 60-second statement/transaction deadline, then uses the fenced helper to publish atomically. Database timeouts are retryable infrastructure failures; counts and payload-size checks also apply server-side so a forged service payload cannot bypass typed/tenant constraints. Renew the lease on a separate short-lived connection while work/publication runs. No long owner transaction is required.

Alternative: reusing the tiny verdict output would truncate real data; unrestricted parsing inside the API would lose the established isolation/resource boundary.

### D9. Safe inspection and contracts

Extend each document in existing authorized batch GET with optional `normalization`: state, adapter_version, schema_version, safe reason, record_count and finding_count. States are pending/running/retry_wait/succeeded/failed/deferred; zero versus unknown counts are explicit. Reasons are stable enumerated codes, never exceptions/raw headers. Absence means normalization is disabled/not scheduled, not success. No raw row/body/provenance download endpoint is introduced. Existing document state and validation object keep their meanings; batches remain staging.

Use existing 401/403/404/503 handling and no-store/correlation behavior. Missing or foreign objects deny before file access. Publish the next immutable application contract plus migration note and synchronize frontend/workflow snapshots through existing scripts. Compatibility tooling determines release classification; earlier releases remain byte-identical. Native frontend behavior needs no new page in this change.

Experience references: [New batch and source evidence](../../../../mocks/index.html), [walkthrough](../../../../mocks/README.md). They show eventual intake and citations, not a mapping editor. Their simulated outcomes and displayed record labels do not override header-counting citation semantics. UI and browser visual acceptance remain 054 and subsequent evidence/review UI work.

## Risks / Trade-offs

- Large expanded citations can exceed bounds: fail visibly and atomically; test boundaries and streaming memory in Linux before delivery.
- Two background consumers increase DB contention: cap concurrency, use short independent leases, and test competing claims, unavailable DB and restart recovery.
- Legacy source rows may not have result associations: preserve them unchanged, exclude unproven admission and avoid retroactively inventing mappings.
- Broader EML security acceptance than fixture metadata requirements: preserve incomplete metadata with findings; keep the full body useful without inventing facts.
- Cross-document conflicts are unresolved until downstream matching: retain every occurrence and unconfirmed keys; no normalization success claims business usability.
- New pre-case invoice storage adds a later integration step: document the result-to-case handoff and test no case is created here.
- Dependency reviews remain open: report 022/023 In Review and do not change their status or acceptance evidence.

## Migration Plan

1. Add the next explicit application migration after current `app_0009`, including work state, normalized invoice/unmapped-row/reference storage, typed/email associations and narrow helper grants. Preserve existing immutability and tenant constraints. Update the reviewed catalog/DDL and migration verification as implementation work; do not migrate at API startup.
2. Verify fresh initialization plus populated app_0009 upgrade, downgrade/re-upgrade and catalog equality in disposable PostgreSQL. Downgrade removes only new normalization output/helpers/associations while preserving admitted bytes, original source data and validation records. Any destructive removal of new output requires explicit administrative migration intent; first stop/fence consumers. Prove no existing typed rows are accidentally cascaded away.
3. Enable normalizer in the same supported Linux/Compose environments as validation after explicit upgrade, with distinct readiness. A startup probe checks schema/helpers and isolated adapter execution; DB-free diagnostics remain independent. Demo reset and shutdown quiesce both consumers using existing fence and storage locks; extend shutdown grace for the bounded publication phase rather than allowing premature removal.
4. Update backend intake/setup, architecture persistence/handoff and localdev guides, and resolve fixture contract §§8.4/17.2 O1/O3 to this versioned adapter decision. Keep runtime documentation truthful until implementation passes acceptance. Do not modify fixture labels, regenerate presentations or change other stories' scope.
5. Run backend checks, non-root Linux isolation/adapter tests, aggregate and focused database checks, contract/consumer checks and real-scanner Compose acceptance. Exercise every format, mixed outcomes, two organizations, exact citations/values, rollback, competing claims, crash recovery, source replay, dependency outage and reset races on harness-owned resources only.

## Open Questions

No blocking product decision remains. Internal helper/table names and exact next contract version are implementation details constrained by this design and current compatibility tooling. If verification requires changing the supported layouts, preservation semantics or execution model, return for a planning revision before implementing the different behavior.
