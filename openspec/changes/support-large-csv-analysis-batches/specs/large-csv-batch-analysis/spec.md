# Spec Delta

## Purpose

Allow owners to analyze larger CSV invoice batches with bounded durable work, complete reconciliation context and truthful capacity feedback.

## ADDED Requirements

### Requirement: Supported large CSV envelope
The new analysis path SHALL support one batch of up to 100 invoices and 1,000 invoice lines with ten supplier rows, 100 PO lines and 100 receipt lines in four supported CSV documents within existing upload byte bounds. The system SHALL preserve all admitted members and expose the active capacity before submission. Older transports and PDF limits SHALL retain their existing semantics.

#### Scenario: Hundred invoice batch
- **WHEN** an authorized owner submits the generated 100-invoice set with valid configuration and available resources
- **THEN** all 100 invoices are accounted for in durable analysis without a three-case rejection or omitted rows

#### Scenario: Over capacity
- **WHEN** a batch contains 101 or 1,000 invoices
- **THEN** readiness refuses submission with the supported invoice limit and no jobs or provider requests are dispatched

### Requirement: Complete frozen reconciliation context
All case results SHALL derive from one complete immutable batch context. Bounded scheduling SHALL NOT partition business authority or exclude siblings from duplicate and shared-quantity checks. Unknown or failed sibling observations SHALL prevent clearance where their identity or demand matters. Shared findings SHALL retain stable identities and complete participation.

#### Scenario: Duplicate across work groups
- **WHEN** two invoices with the same confirmed supplier and invoice number are processed in different work groups
- **THEN** the complete-context duplicate check identifies both without requiring them in one provider request

#### Scenario: Shared receipt shortfall
- **WHEN** two 40-unit invoices processed separately share 50 received units
- **THEN** both case views refer to one shared 30-unit shortfall rather than two passing local checks

### Requirement: Bounded durable progress
Large-batch work SHALL have explicit finite per-job time, memory, input/output and retry bounds. Completed stage work SHALL be durably reusable under the same frozen identity. Progress SHALL distinguish queued, running, completed, failed and stale work. A partially processed batch SHALL NOT be represented as fully completed.

#### Scenario: Worker restart
- **WHEN** a worker stops after recording a completed matching observation
- **THEN** recovery reuses that observation and resumes incomplete work without duplicate accepted results or provider dispatch for the completed observation

#### Scenario: Correction during analysis
- **WHEN** an owner correction changes the relevant context while jobs are running
- **THEN** results for the old context remain historical and cannot replace current case outcomes

### Requirement: Unchanged provider authority and ceilings
Provider access SHALL remain advisory and evidence-scoped. All actual dispatches and uncertain reservations SHALL count against existing authorized request and spending ceilings, including concurrent jobs and retries. Scaling SHALL NOT reset or increase those ceilings. Insufficient allowance SHALL produce explicit budget status without fabricated completion or automatic fallback presented as live success.

#### Scenario: Competing reservations
- **WHEN** two jobs compete for the last permitted provider call
- **THEN** at most one obtains the reservation and the other records a bounded budget outcome without a call

### Requirement: Consistent capacity readiness
Readiness and submission SHALL use the same capability, workload and configuration checks. The UI SHALL show a useful invoice, line, reference, byte or budget reason when blocked, refresh changed readiness and disable Start analysis when capacity is exceeded. Submission SHALL recheck atomically and return actionable reasons for races.

#### Scenario: Capability mismatch
- **WHEN** the active worker supports only the legacy three-case path for a 100-invoice batch
- **THEN** the page states the active limit and does not claim the batch is ready

### Requirement: Large batch acceptance evidence
Offline acceptance SHALL exercise real intake, normalization, finalization, durable execution and authorized API/UI readback for the 100-invoice dataset with controlled provider responses. Evidence SHALL reconcile all case counts, retain intentional price differences and validate cross-group checks, restart and stale-result behavior. Live acceptance SHALL require separate explicit provider limits and authorization.

#### Scenario: Full offline run
- **WHEN** the supported dataset is processed through the real isolated services
- **THEN** 100 invoice outcomes are accounted for, ten authored price differences remain detectable and cleanup succeeds without affecting neighboring projects

### Requirement: Versioned compact CSV stages
The large-batch path SHALL use explicit internal stage versions supporting the full stated envelope, including one 1,000-line invoice. Shared evidence SHALL be serialized once in the reconciliation context, with every member bound to it. Semantic replay SHALL verify source bytes, fields, corrections, matching and derived results. Legacy stage versions SHALL retain their limits and interpretation.

#### Scenario: Thousand-line invoice
- **WHEN** one supported invoice contains 1,000 normalized CSV lines within the declared byte bounds
- **THEN** its repeated header/line fields are retained without the legacy 1,000-field proposal rejection or truncation

#### Scenario: Shared evidence corruption
- **WHEN** a compact stage receipt changes a reference value, citation or member identity while retaining its declared hash
- **THEN** semantic replay rejects it before any current outcome is accepted

#### Scenario: Legacy overflow
- **WHEN** an oversized workload is supplied to a legacy stage version
- **THEN** its original capacity validation still rejects the workload
