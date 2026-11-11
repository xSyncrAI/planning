# Tasks

## 1. Authorized descriptor and immutable content preparation

- [x] 1.1 Add scoped document/validation descriptor lookup under existing READ authority, distinguishing 404 from 409 before file access; verify restricted-role PostgreSQL/RLS tests for all read roles, foreign/missing IDs and ineligible validation states. If a narrow grant/helper migration is needed, deliver upgrade/downgrade/catalog tests and database guide changes with it.
- [x] 1.2 Implement bounded immutable byte preparation through the validated private reader, checking snapshot size/hash and successful reader exit before returning; verify original-byte equality, maximum-size boundaries, missing files, symlinks, changed original bytes and corrupted captured snapshots in focused tests.
- [x] 1.3 Document reader authority, validation versus normalization eligibility and integrity failure handling in backend/INTAKE.md; verify the guide matches focused checks and does not claim finalization or business clearance.

## 2. Protected HTTP representation and resource lifetime

- [x] 2.1 Add the organization-scoped GET content route through OwnerRouter READ with typed UUID validation and correlated no-store errors; verify production route-policy coverage, 401/403/404/409/503 outcomes, credential substitution and denial-before-open spies without changing diagnostics.
- [x] 2.2 Implement detected-profile response headers, exact Content-Length and safe bounded filename encoding; verify PDF/TXT/EML/CSV bytes and headers, HTML-looking email text, hostile/Unicode filenames, path/MIME override attempts and full 200 behavior for range/conditional headers.
- [x] 2.3 Implement two per-process slots held through response completion, 30-second preparation and 60-second delivery budgets with bounded database I/O and cancellation-safe cleanup; verify saturation, pool stalls, deadlines, interrupted preparation, slow/disconnected clients and slot reuse without abandoned worker threads or live DB/file ownership during delivery.
- [x] 2.4 Add real session/PostgreSQL authority ordering and storage reset-race checks; verify revocation ordered before authorization denies and overlapping retrieval serializes correctly, reset excludes live original readers, and prepared responses no longer retain original storage ownership. Update backend/AUTHORIZATION.md with endpoint evidence and the remaining service/client boundaries.

## 3. HTTP contract and disposable end-to-end evidence

- [x] 3.1 Publish the content operation and all media/error/header contracts as a new immutable candidate using existing tools, synchronize consumer snapshots and update HTTP/architecture endpoint guides; verify aggregate contract checks and unchanged historical releases, documenting version classification in the migration note.
- [x] 3.2 Add a disposable Linux/Compose upload-to-validation-to-content verifier with real sessions and ClamAV; verify all four source profiles, malware exclusion, normalized/deferred/unsupported/mapping-failed originals, cross-tenant denial, restart persistence and missing/tampered storage without touching persistent developer environments. Document the reproducible command and safe cleanup in the intake guide.

## 4. Aggregate acceptance and review handoff

- [x] 4.1 Run backend make check, relevant database/authorization/validation/normalization verifiers, aggregate HTTP contract checks and affected consumer checks; record actual results and platform limitations, rerunning broader checks only for changed shared behavior or failures.
- [x] 4.2 Run strict OpenSpec, generated-backlog consistency, local-link and whitespace checks; update xSyncrAI-025 task/index/backlog status with acceptance evidence and pending review while preserving other story statuses. Verify the implemented endpoint against every scenario and the mock source-evidence use cases without claiming later UI delivery.

## Workflow follow-up

- Request user review, then separately archive/sync when authorized. Do not mark prerequisite stories complete based on this endpoint's acceptance alone.
