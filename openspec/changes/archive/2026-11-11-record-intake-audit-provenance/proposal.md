# Proposal

## Why

[xSyncrAI-026](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-026--record-intake-audit-and-field-provenance) needs an inspectable chain from intake actors and validation events to the exact source behind each normalized field. Existing citations and service events provide the foundation, but do not yet expose a cohesive, versioned intake provenance contract for later finalization and review.

## What Changes

- Persist deterministic field provenance from existing CSV/EML normalization references without reparsing, including method/version, location, timestamps and explicit uncertainty semantics.
- Preserve citations for malformed/unmapped rows and email metadata; represent deferred PDF extraction explicitly without invented field provenance.
- Connect allowlisted intake, security-validation and normalization audit events to stable tenant, occurrence, document and processing-attempt identities, preserving distinct owner, client and service actors.
- Add bounded organization-scoped GET APIs for batch intake history and document field provenance, available to current owner/reviewer/viewer memberships.
- Migrate existing retained evidence idempotently, preserving unknown historical context rather than manufacturing attribution.

## Capabilities

### New Capabilities

- `intake-audit-provenance`: Intake event lineage, deterministic source-backed field provenance and authorized inspection.

### Modified Capabilities

None. This specializes the existing versioned-provenance foundation and consumes the existing normalization references; it does not replace those contracts.

## Impact

Application migrations, normalization publication/helpers, intake and validation event writers, transaction-bound authorization, API routes and HTTP contract snapshots, disposable database/Compose verification and backend intake documentation. No new service or library is required. [Architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md) owns persistence boundaries; [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) owns actor and secret controls. The mock's Evidence Library, source-evidence citations and history flows guide future consumers; frontend implementation remains separate. Client-session creation, PDF/AI extraction, cases, corrections and finalization remain their owning stories. Dependencies 024/025 remain In Review; this proposal does not complete them.
