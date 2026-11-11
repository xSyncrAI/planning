# Proposal

## Why

xSyncrAI-024 needs to turn security-validated CSV and saved-email evidence into durable, attributable records. Staging and security validation now exist, but no business adapters preserve typed values, mapping findings and source locations for finalization or later analysis.

## What Changes

- Automatically normalize validated documents in Linux/Compose, with persistent per-document progress, restart recovery, fenced claims and atomic publication.
- Support the four fixed, versioned invoice/supplier/PO/receipt CSV layouts from fixture contract v0.1; validate exact headers and retain raw records, classifications and cell citations without numeric coercion.
- Support single-part plain-text EML, retaining available sender/date/message/subject metadata and canonical body text with reproducible citations. TXT remains admitted and security-checkable but returns `unsupported_layout` for normalization.
- Store normalized invoices independently of cases; retain all conflicting source occurrences and unconfirmed business references.
- Add safe organization-scoped normalization summaries to existing batch inspection without exposing raw evidence or storage paths.
- Preserve admission identities, security states and replay behavior. PDF extraction, configurable mappings, semantic email interpretation, evidence delivery (025), full audit/provenance lifecycle (026), finalization/case creation (027), UI (054), matching and reconciliation remain separate.

## Capabilities

### New Capabilities

- `structured-evidence-normalization`: Versioned deterministic CSV/EML adapters, raw/typed persistence, source references and recoverable automatic normalization.

### Modified Capabilities

- `synthetic-fixture-inputs`: Resolve the product TXT layout decision to unsupported in the initial adapter version while preserving fixture expectations.
- `local-development-environment`: Include automatic normalization alongside security validation in supported Linux/Compose startup and lifecycle handling.

## Impact

Application API source/tests, explicit PostgreSQL migrations and narrow service helpers, private validated-reader integration, Linux parser isolation, batch inspection contracts and consumer snapshots, Compose readiness/reset verification and service guides. No new service, LLM, external integration or production dependency is planned. Existing immutable HTTP releases remain unchanged; publish the next contract release according to compatibility checks.

Story: [xSyncrAI-024](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-024--normalize-structured-records-and-source-metadata). Owning sources: [fixture contract §§4–9](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [intake handoff](../../../../backend/INTAKE.md). Dependencies: 016 Done; 022/023 delivered and archived, still In Review. Planning does not resolve those reviews or complete dependent stories.
