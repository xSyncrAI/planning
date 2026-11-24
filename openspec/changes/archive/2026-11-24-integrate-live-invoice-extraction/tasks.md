# Tasks

## 1. Provider validation and versioned contracts

- [x] 1.1 Harden the existing OpenAI extraction adapter's usage, returned-model/status and failure recording; verify negative/boolean/missing usage, malformed metadata and record-construction failures with zero-call SDK mocks and standalone extraction regressions; document safe failure semantics.
- [x] 1.2 Add paired v4 request/result/capability and durable extraction-record schemas plus immutable contract candidates; verify closed schemas, encoded/decoded PDF size bounds, secret/label exclusion and unchanged v1/v2/v3 fixtures with aggregate contract checks; document required server configuration.

## 2. Isolated PDF preparation and pending publication

- [x] 2.1 Package the existing 046 parser as a shared narrow build input for backend and workflow images; verify identical P1/P2 fingerprints and actual Linux timeout/resource/credential-isolation behavior, including unsupported shapes; document build inputs and parser versioning.
- [x] 2.2 Add additive application preparation/interpretation storage and service grants with fenced atomic preparation publication; verify disposable PostgreSQL upgrade, runtime-role denial, crash/reclaim, hash/security/reset fencing and idempotent technical identities; update the intake guide.
- [x] 2.3 Extend readiness and atomic Start publication for supported prepared PDFs with unknown initial fields, stable case/line anchors and frozen server-owned extraction configuration; verify finalization independence, unsupported/unprepared/capacity blockers, separate identical uploads, request injection rejection, concurrent starts and exact-command replay; update ANALYSIS.md.
- [x] 2.4 Extend trusted correction snapshots/validation for known pending PDF field/line targets without changing original extraction; verify expected-version conflicts, correction lineage, unchanged revision semantics and stale-result fencing using database integration tests; document correction behavior.

## 3. Durable extraction ownership and budgets

- [x] 3.1 Add workflow extraction/call/reservation ledgers and scoped grants with organization/document/configuration uniqueness and fenced claims; verify disposable migration/role checks, concurrent claims and reuse across jobs/reruns without duplicate dispatch; document retention and safe recovery.
- [x] 3.2 Add supervisor-only extraction protocol and broker around the hardened 046 adapter with independent evidence/configuration verification; verify SDK mocks through the real protocol, child credential/DB isolation, size limits and lease-loss cancellation; document deployment/key placement.
- [x] 3.3 Enforce persistent document/batch/authorized-run call and maximum-spend reservations, finite deadlines and one permitted transient retry; verify explicit owner-only transient retry generations, unchanged automatic generations, concurrent budget races, unknown usage, cancellation, crash-after-dispatch, shared authorized-run allowance and indeterminate non-redispatch with zero-call recovery tests; document limits and operator-visible failures.

## 4. Complete-context pipeline and independent replay

- [x] 4.1 Extend authorized hydration and application mapping for bounded immutable PDF bytes/preparation plus existing CSV/EML sources; verify revoked authority, integrity failures, binary bounds, unsupported versions and historical dispatch replay; update SYNC.md and pipeline transport documentation.
- [x] 4.2 Build the PDF variant's canonical shared extraction set before deterministic matching/reconciliation/explanation; verify mixed CSV/PDF quantity/duplicate checks, retained rejection authority, stable shared findings, terminal failures and no omitted registry members with offline stage integration tests; update PIPELINE.md.
- [x] 4.3 Add workflow/supervisor replay of durable recorded proposals, citations, metadata and effective corrections without provider access; verify forged references, altered values with genuine citations, omitted blockers, parser mismatch and completed-record reuse with a provider that fails any unexpected invocation; document replay compatibility.

## 5. Guarded application import and existing inspection

- [x] 5.1 Implement independent application PDF verification and transactional interpretation/outcome adoption; verify tampering, wrong tenant/request/context, stale correction/rejection, duplicate/conflicting import and rollback after partial writes against disposable PostgreSQL; update result-acceptance documentation.
- [x] 5.2 Extend bounded case reads and source provenance for pending, accepted, blocked and failed PDF extraction; verify unknown fields, exact page/text citations, original-versus-corrected values, pagination and current read/content authority through API tests; update CASES.md and contract examples.
- [x] 5.3 Connect existing Batches/Evidence/Case UI to server readiness and truthful extraction state/metadata; verify single-action Start, refresh/lost-response recovery, pending unknowns, missing-field and outage messages, source navigation and keyboard access with controlled-provider browser acceptance; record mock flow coverage without adding 074 carousel or full decisions.

## 6. Integrated acceptance and rollout evidence

- [x] 6.1 Extend disposable real-service/browser acceptance for supported and missing-field PDFs, mixed registry checks, outage/restart/lease recovery, no-call reruns and idempotent persisted inspection; verify appropriate workflow/backend/frontend checks and aggregate contracts, retain synthetic evidence and update owning architecture/setup/rollout documentation.
- [x] 6.2 Prepare the concrete live smoke profile and synthetic fixtures, verify current official provider compatibility/pricing and show maximum total reservations; obtain explicit model/spend/request/retry authorization before any paid call and record it in the task evidence. This task remains open if authorization is absent.
- [x] 6.3 Run the authorized bounded real browser-to-provider-to-persisted-result smoke for supported and missing-field cases and honest provider-outage evidence; verify actual model/versions/citations/blockers/usage and total limits, distinguish injected offline outages and report any unmet acceptance without marking the story Done.
- [x] 6.4 Verify disabled-mode/historical compatibility and documented explicit upgrade/disable/forward-repair behavior; run strict OpenSpec validation, backlog consistency and local-link/diff checks, then update task/index evidence and review status without claiming large-batch or held-out evaluation.

## Workflow follow-up

- Review the implementation and live acceptance evidence before completion/archival; archive only on a separate user request.
- Increased batch capacity, distributed scheduling and large-batch performance verification remain separate future work.
