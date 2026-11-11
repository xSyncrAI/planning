# Tasks

## 1. Persistence and service authority

- [x] 1.1 Add the next application migration after app_0009 for result/work state, pre-case invoice interpretations, unmapped rows, field references, email metadata and result associations; update catalog/DDL and migration guide, verifying fresh and populated upgrade/downgrade/re-upgrade with existing evidence/source/validation data preserved.
- [x] 1.2 Add narrow claim/renew/descriptor/publication helpers with scoped grants, admission/attestation checks, leases and reset fences; verify direct mutation/foreign-tenant/forged-claim denial, concurrent claims and stale-token rejection in a focused disposable PostgreSQL normalization harness, documenting helper authority.
- [x] 1.3 Implement atomic result publication and stable retry identity across raw rows/findings/typed versions/references; verify injected mid-publication rollback and successful retry produce one visible result and no duplicate versions or cases, including malformed-key unmapped rows.

## 2. Deterministic CSV adapters

- [x] 2.1 Implement versioned exact-header dispatch for invoice/supplier/PO/receipt with lossless raw-record/cell capture; verify all four schemas, arbitrary filenames, RFC 4180 quoted multiline cells and mapping failures for BOM/header-only/blank/reordered/extra/duplicate headers and row-width errors; document the fixed mapping contract in the intake guide.
- [x] 2.2 Implement field lexical/date/identifier/integer/decimal validation and classifications from fixture contract §§4–5; verify capacity-boundary cases, trailing zeros, missing versus zero, excess precision, unsupported values and overlapping findings without float/rounding/truncation, retaining exact raw text.
- [x] 2.3 Implement document-scoped grouping, raw invalid-key retention and source references; verify repeated line numbers, conflicting headers, duplicate/conflicting reference keys, unconfirmed links, identical bytes in distinct ingestions and CSV header-counting citations, documenting the downstream conflict/finalization handoff.
- [x] 2.4 Connect CSV output to persistence; verify round-trip typed values, unknowns, findings and citation text across restart using development inputs without loading expected labels into runtime, and verify no case or batch-readiness side effects.

## 3. Saved-email adapter

- [x] 3.1 Implement EML raw header-occurrence preservation, unique metadata views and conservative sender/date parsing; verify absent/malformed/repeated/folded headers, timezone handling and duplicate Message-ID without identity merging, documenting missing metadata versus fixture-required fields.
- [x] 3.2 Implement canonical body and header/body source references under a recorded version; verify mixed CRLF/CR, Unicode code-point offsets, exact substring equality and repeated-header citation omission with persisted round trips.
- [x] 3.3 Add explicit TXT unsupported and PDF deferred results without parsing PDF or broadening 023 EML profiles; verify mixed-format sibling independence, unchanged security state and no semantic email/authority inference; update fixture contract O1/O3 and adapter scope documentation to the agreed decision.

## 4. Isolated automatic execution

- [x] 4.1 Implement the separate bounded Linux adapter process/protocol and parent spool reader while preserving validation verdict behavior; verify as non-root in the Linux check image real memory/CPU/wall/output bounds, schema-invalid output rejection, network/file/process denial, timeout kill/reaping and spool cleanup; document execution bounds and resource-failure semantics.
- [x] 4.2 Add service-authorized validated byte access and sealed snapshot integration without synthetic owner principals; verify modified/missing/symlink evidence rejection, current-policy attestation checks and shared reader/exclusive cleanup locking, preserving existing owner-reader tests.
- [x] 4.3 Add application-lifespan scheduling, bounded slots, heartbeats, backoff and restart discovery; verify crash after validation/before discovery, expired claim replacement, publication recovery, dependency outage/recovery and historical/unadmitted exclusion using persisted states rather than memory queues.
- [x] 4.4 Wire Linux/Compose/demo configuration, distinct readiness and bounded shutdown/reset quiescence; verify unsupported explicit enablement fails, native database-free diagnostics/staging still work, startup never migrates, active work cannot publish through reset and neighbors survive; update localdev and backend lifecycle guides.

## 5. Inspection and HTTP compatibility

- [x] 5.1 Add optional safe normalization summaries to existing authorized batch inspection with explicit states, versions, reasons and counts; verify restart persistence, 401/403/404/503 behavior, viewer read/denied write boundaries, foreign/missing equivalence and absence of raw text/paths/secrets in responses/logs.
- [x] 5.2 Publish the next immutable HTTP release and migration note, refresh workflow/frontend consumer snapshots through current contract tooling and document the inspection object; verify compatibility classification and aggregate `backend/.venv/bin/python scripts/contracts.py check`, with earlier release files unchanged.

## 6. Integrated acceptance and delivery evidence

- [x] 6.1 Extend disposable real-scanner Compose acceptance to upload all four CSV kinds and EML, inspect automatic progress and query retained records/references; verify exact values/citations, malformed field and mapping outcomes, TXT/PDF dispositions, two-organization denial and ordered upload replay without duplicate normalized outputs.
- [x] 6.2 Exercise competing consumers, expired claims, restart at claim/parse/publication boundaries, DB/storage/scanner outages and reset during active reading/publication; verify atomicity, reader quiescence and removal limited to harness-owned resources using the integration harness.
- [x] 6.3 Run backend `make check`, non-root Linux adapter/isolation checks, aggregate `database.verify` and focused normalization/validation/intake migration checks, affected localdev tests, workflow/frontend checks and aggregate contracts; record actual commands/results and explain any skips without claiming unexecuted acceptance.
- [x] 6.4 Refresh the architecture/intake handoff and concise task/index/backlog evidence for delivered behavior; verify strict OpenSpec validation, generated-backlog consistency, scoped local links/anchors and whitespace while preserving unrelated deadline guidance and other story statuses.

## Workflow follow-up

- Review the proposal before a separately requested xsyncrai-apply; all checkboxes above describe future implementation, not planning completion.
- Resolve outstanding delivery review for dependencies without treating this proposal as acceptance of 022/023.
- Request sync/archive separately after implementation and required review; do not start them automatically.
