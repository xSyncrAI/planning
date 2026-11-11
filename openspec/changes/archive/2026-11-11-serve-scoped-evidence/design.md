# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/evidence-content-access/spec.md) for behavior. `OwnerRouter.operation` in `backend/src/authorization.py` authorizes inside `BusinessStore.run`, executes a synchronous callback in a thread pool, and accepts a returned Response. Its existing route prefix convention includes the selected organization. `validated_reader` in `backend/src/evidence_validation.py` checks validated/finalized state, current policy and matching attestation; `admitted_reader` checks private root/key containment, regular files, hash/size and reset exclusion. It verifies again on exit. Returning a lazy file response from that context would release ownership too soon or discover corruption after bytes were sent.

013/023/024 remain In Review despite delivered foundations. No production file route currently exists. The mock's Evidence Library and case Source evidence tabs illustrate later consumers, not implemented retrieval or a requirement to add UI in this story.

## Goals / Non-Goals

**Goals:** Reuse transaction-bound read authority and private-file checks, finish verification before response construction, keep original bytes intact, and bound memory, storage and database lifetime.

**Non-Goals:** General filesystem serving, HTML email rendering, source transformation, range/conditional caching, a PDF renderer, frontend pages, workflow service credentials, normalization changes, intake finalization or provenance audit delivery.

## Decisions

### Organization-scoped owner read route

Add GET `/api/v1/organizations/{organization_id}/documents/{document_id}/content` through `OwnerRouter` with READ permission. Owner/reviewer/viewer access is confirmed by the user; this interprets backlog “owners” as the owner-account boundary rather than a role-only restriction and matches maintained tenant policy. Use strict UUID parsing and the standard correlated error envelope. Resolve scoped document metadata first; absent/foreign document is 404 before private root access. Then check state, succeeded validation, current policy, matching hashes and detected-profile allowlist; ineligible scoped evidence is 409 `evidence_unavailable`. Storage/integrity/dependency failures become safe 503. Do not expose a fallback unscoped route.

Alternative: owner-role-only access would contradict the agreed baseline read policy. Workflow/internal evidence access needs a separate service boundary and stays outside this route.

### Fully prepared immutable response bytes

Inside the authorized callback, load the scoped descriptor and open the existing validated reader. Read at most the persisted bounded length plus one byte into immutable bytes, verify the captured bytes' size and hash against the attestation, and successfully exit the original-reader context before constructing the response. This snapshot verification is essential: checking only the original before/after copying could miss altered bytes in the copy. Return a byte-backed Response, never a filesystem path or lazy reader.

Keep database authority locks and original-file ownership through preparation; release both before ASGI delivery. This gives revocation the existing transaction serialization point: revocation ordered first denies preparation; a retrieval ordered first may finish snapshot preparation and deliver afterward. Previously issued bytes cannot be recalled. Reset excludes the active original-file reader using existing root locking; after release it may proceed without affecting the immutable response.

Alternative: reopening by path through FileResponse risks both identity changes and lifecycle races. Kernel-sealed memfd remains useful for untrusted parsers but is unnecessary for this immutable byte-backed response and would add Linux-only coupling to retrieval.

### Bound both preparation and response memory

The route-policy middleware must pass ASGI send through directly: a buffering middleware would acknowledge a body before the network send completes and release ownership too early. Preserve existing classification/denial behavior and verify the full middleware chain with a blocked send.

Use two nonblocking per-process content slots, each retained until the response body finishes sending or is cancelled. Acquire after credential preflight and before entering the authorized callback; release on every error, disconnect and ASGI send completion. This bounds resident response buffers as well as preparation: releasing a slot immediately after snapshot creation would permit unlimited buffers for slow clients. Saturation returns correlated no-store 503; it never waits indefinitely.

Use a 30-second total preparation budget including pool acquisition, authority lookup and copying; bound database waits/client I/O and check the monotonic deadline between bounded read chunks. A response timeout must not merely abandon a still-running worker thread. Preserve slot/reader ownership until that worker has stopped, with cancellation-safe cleanup and lifecycle tests. A blocked filesystem syscall remains an operating-system limitation; supported deployment is the local private volume, and shutdown/reset must wait for owned readers. No arbitrary remote/user-controlled file mount is introduced. Bound response delivery to 60 seconds, cancelling send and releasing the slot on timeout; delivery holds neither DB transaction nor original-file descriptor.

### Safe source representations

Use the attested detected profile, never caller MIME, to select PDF `application/pdf` inline; TXT/EML `text/plain; charset=utf-8` inline; CSV `text/csv; charset=utf-8` attachment. EML returns the original full message as text, not a canonicalized body. Preserve original CSV bytes; downloading does not assert that spreadsheet formulas are safe to execute.

Set exact Content-Length, Cache-Control: no-store, X-Content-Type-Options: nosniff and Referrer-Policy: no-referrer. Plain-text responses additionally use a restrictive sandbox/default-src-none CSP. Sanitize display filenames to bounded basenames, strip both separator styles and controls, escape quoted fallback correctly and encode retained Unicode with filename*. Use a generated document-based name if sanitization is empty or unsafe, with the detected-profile extension. Do not emit ETag, Last-Modified or Accept-Ranges. Ignore Range and conditional headers and return full 200 after the same checks. Do not explicitly add HEAD in this change.

Alternative: attachments for everything would prevent the agreed inline experience. CSV inline adds no value to the current mock and increases interpretation ambiguity.

### Contract and database integration

Document the additive content operation, binary media responses, response headers, 409 reason and standard 401/403/404/503 outcomes in the existing contract pipeline. Publish a new immutable candidate using repository tooling and synchronize consumers; do not mutate prior releases. Determine the version through existing compatibility checks, recording any conservative major classification in its migration note.

Verify descriptor/validation SELECT access with the restricted application role and real RLS, not an administrator. If existing privileges are insufficient, add the narrowest descriptor helper/grant through a new migration with explicit upgrade, downgrade and catalog verification; never grant cross-schema worker reads or broaden validator authority. No persistent environment is migrated during ordinary startup.

## Risks / Trade-offs

- Holding authority locks during bounded preparation can delay revocation: the per-file limit, two slots and database/I/O deadlines constrain this cost; client delivery occurs after lock release.
- In-memory buffering uses up to two 10 MB payloads plus bounded copying overhead per process: retain slots through delivery, avoid redundant copies and test slow-client cancellation. Multiprocess deployment must size aggregate capacity explicitly.
- Inline PDF uses the browser's PDF implementation: retain the current strict no-active-content security profile; this story does not implement a renderer or guarantee PDF extraction.
- Original CSV may contain formula-like text: preserve evidence and use attachment disposition; do not claim sanitization or create a modified original.
- Review status is not completion: record new endpoint acceptance without marking 013, 023 or 024 Done.

## Migration Plan

1. Implement route, bounded snapshot lifecycle and response policy; verify restricted-role access and add a forward migration only if required.
2. Run focused unit, real PostgreSQL and real Linux/Compose upload-to-validation-to-content checks with disposable synthetic data. Include bytes, headers, authority/revocation, storage tampering and reset/disconnect races.
3. Publish contract candidate/consumer snapshots, update owning API guides and architecture endpoint reference, and run aggregate compatibility/service checks.
4. Deploy only after any explicit new migration. Roll back the route/app revision and contract consumers together; preserve evidence and validation rows. Any new migration downgrade must refuse destructive loss and be verified on disposable databases.

No unresolved product decision remains. Concrete helper names and contract version are implementation details constrained by the requirements and repository tooling.
