# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/intake-audit-provenance/spec.md) for behavior. The app_0010 publisher atomically stores `normalization_references` and a service outcome; app_0009 does the same for validation. Owner admission records its user and HTTP correlation identity. Service events currently generate independent correlation UUIDs. Existing `field_provenance` is append-only but requires a source-row or downstream target and cannot directly represent every normalization reference (notably unmapped rows and email-only metadata). Current validation and normalization state, role grants and safe content retrieval must survive.

This warrants a design because publication, authorization, migrations and historical adoption cross multiple modules. Relevant implementation is `backend/src/intake.py`, `intake_cleanup.py`, `apis/intake.py`, `authorization.py` and app_0008–0010 migration helpers/publication. Existing tests/verifiers provide upload, lease, tenant and citation fixtures.

## Goals / Non-Goals

**Goals:** One durable intake provenance identity per retained reference; atomic event lineage; inspectable history through existing read authority; bounded reads and resumable adoption.

**Non-Goals:** General audit search, access/download logging, UI delivery, client authentication, PDF extraction, case revisions and downstream business decisions. Read APIs do not read original private files or trigger processing. Finalization remains 027; later extraction/correction stories extend provenance under their own context.

## Decisions

### 1. Extend the existing provenance model

Add a nullable tenant-scoped normalization-reference target to `field_provenance`, supporting document-level, mapped and unmapped references. Expand its target constraint to accept that target without weakening existing case/revision requirements. Add typed processing context (normalization ID, adapter/schema/method versions) and enforce a unique tenant/reference mapping for intake records. Extend location representation to retain existing EML header/body offsets and permit a cited empty string (`end == start`) where normalization legitimately retained it. Preserve stricter legacy contracts for other provenance producers. An explicit mapping handles CSV, EML header and EML body without altering the source reference JSON.

A separate intake-only provenance table would duplicate the established field lineage model and complicate later evidence links. A view alone would not provide durable immutable method/context. Blind copying into today's schema loses references; fabricating source rows is unacceptable.

Each intake row uses method `deterministic_adapter`, adapter/schema versions from the actual normalization output, uncertainty `{status: not_applicable}` and no numeric confidence. Existing findings remain linked via source row/normalization context, including document-level and unmapped findings. Parsed sender/date values are interpretation context, never intake actor authority. Ambiguous values remain ambiguous. No AI provenance is fabricated.

### 2. Keep event bodies small and add typed lineage

Keep `audit_events` immutable. Add an append-only tenant-scoped event-context relation keyed by event ID, with batch/occurrence/document, normalization/validation identity and claim token where known; client/request/session links are nullable, tenant-checked and server-derived. Preserve original audit correlation UUIDs and expose stable evidence IDs for cross-stage tracing instead of replacing history. Distinguish request correlation from processing-attempt identity.

New writers insert event, context and transition in one transaction. Restrict inserts to current authorized owner paths or existing narrowly scoped service helpers; give no generic arbitrary event insertion authority. Service claim/outcome events identify their service and attempt; admission identifies its owner. Client-origin evidence derives identity from established occurrence/request/session relationships only. No new client routes are introduced. Review existing finalize-submission helper compatibility, but activation remains separate.

Define per-event metadata allowlists for admission/cleanup, validation claim/outcome and normalization claim/outcome; versions, safe reasons, counts and UUIDs only. Validate before writing. Log only event IDs/safe codes; tests use credential and raw-evidence sentinels. Historical metadata remains stored unchanged but inspection projects only allowlisted fields. Do not promise recovery of unknown historical claim tokens or original request correlation.

### 3. Publish provenance with normalization

Extend the app_0010-derived publisher through a forward migration: after each verified reference insert, insert its immutable provenance under the same claim/authority/reset fences and transaction. Use reference uniqueness and the current normalized-publication identity for replay safety. Add event context to claims, failure/deferred/retry outcomes and success, as well as validation transitions and owner admission/cleanup. Leases retain existing semantics. Inspection never writes opportunistic repair records.

### 4. Two scoped read endpoints

Use GET `/api/v1/organizations/{organization_id}/batches/{batch_id}/audit-events` and GET `/api/v1/organizations/{organization_id}/documents/{document_id}/provenance`. Register both as owner-session read routes; owner/reviewer/viewer follow existing transaction-bound authority and indistinguishable foreign/missing denial. RLS and grants apply independently of route checks. Do not grant workflow or client roles access.

Audit entries return event ID, time, actor kind and applicable actor identifiers, event type, request correlation and typed lineage plus safe metadata. Do not expose arbitrary organization audit events merely because their metadata mentions a batch. Provenance entries return immutable ID, reference/field/evidence identities, location, raw/normalized citation text, method/version, uncertainty and context timestamps. Include availability (`pending`, `available`, `failed`, `deferred`, `unavailable`) and safe processing reason. Security-ineligible documents return an empty `unavailable` envelope; validated failed/deferred normalization returns its explicit state and no fabricated citations. Current matching validation identity is required before returning any raw citation. Historical provenance remains stored when temporarily unavailable.

Default limit 50, valid range 1–100. Each page also has a 1 MiB serialized response cap. A large valid citation is returned through UTF-8-safe text fragments with explicit code-point offsets and a continuation cursor; clients can reconstruct it exactly. Metadata limits derive from admitted/parser bounds. Never silently truncate text or turn a legal citation into a permanent read error. Cursor binds endpoint, organization, resource, upper `(created_at,id)` boundary, last key and optional citation offset; validate all components and never use cursor contents as authority or SQL text. Invalid or wrong-scope cursor returns safe 422. Composite tenant/resource/time/ID indexes support keyset queries. A first-page upper boundary excludes subsequent inserts; requests still reauthorize each page. Errors use existing correlated error conventions and all responses are no-store. HTTP snapshots and consumer copies are updated through existing contract tooling; prior releases remain immutable.

### 5. Adopt historical output explicitly

Use the next application revision with a catalog snapshot, narrow grants and a resumable explicit backfill command. Deploy with consumers paused; upgrade, backfill existing references/events in bounded transactions, verify completeness, then enable the publisher and APIs. Backfill uses deterministic reference mapping with uniqueness and tenant constraints, records its own recording time and preserves original normalization time separately. Known historical event links derive from retained IDs only; unknowns remain null with `legacy_unknown` context. Do not parse original files or alter existing references, typed rows, actor identities or event bodies. Command retries fill only missing mappings and report counts; schema readiness and backfill completeness must be checked before enabling the new endpoints.

## Risks / Trade-offs

- Large body citations increase storage and transport cost -> immutable references remain authoritative, use bounded backfill and paged exact text fragments; verify response-byte ceilings with worst-case Unicode.
- Broadening a provenance target could weaken existing invariants -> enforce target-specific constraints and regression-test legacy case/derived targets and tenant foreign keys.
- Historical data cannot reconstruct every attempt -> expose unknown context, separate recording and processing timestamps and avoid manufactured events.
- Audit writes can fail intake transitions -> fail the transaction, preserving truthful history and existing retry recovery.
- Dependencies remain In Review -> retain their existing acceptance obligations; verify integration without changing their status.

## Migration Plan

Explicitly upgrade a disposable populated app_0010 database, run interrupted/resumed backfill, check old source/typed/event bytes and catalog, then test new writes with consumers enabled. Production/developer upgrade is an explicit later operation, never startup migration. Update `backend/INTAKE.md`, database migration guidance and owning architecture sections only where contracts change. Include backfill readiness in deployment checks. Rollback application activation first; preserve populated history through a forward correction. Destructive downgrade is disposable-only, provenance-guarded and must atomically refuse dependent references; verify downgrade/re-upgrade on eligible harness targets.

## Open Questions

None blocking. Concrete migration revision and internal helper names follow the current head at implementation time; public paths, authority, history semantics and bounded pagination are decided here.
