# Spec Delta

## ADDED Requirements

### Requirement: Credential-free business skeleton
The workflow SHALL execute a validated synthetic business sample through bounded stages without credentials, network services or a database. Results SHALL distinguish stub observations from computed observations and identify demonstration mode. Stub observations SHALL NOT establish production clearance eligibility.

#### Scenario: Valid sample
- **WHEN** the supplied sample is executed with the default adapters
- **THEN** every stage completes in order, sample line arithmetic is computed from supplied decimal values, the result validates, and model/prompt versions are null

#### Scenario: Stub limitations
- **WHEN** sample matching and non-arithmetic checks use declared stubs
- **THEN** those observations are identified as stubs, the advisory result reports the limitation, and production clearance eligibility is false

### Requirement: Validated skeleton boundaries
The skeleton SHALL reject unknown or unsupported input before execution and preserve immutable request identities and revisions. Completed output SHALL validate schema, correlation, authorized source membership, exact cited text and acyclic derived lineage. Invalid completed output SHALL yield a processing failure without a completed result.

#### Scenario: Corrupt result
- **WHEN** an adapter produces a mismatched revision, invented source reference or cyclic derived reference
- **THEN** final validation rejects completion

#### Scenario: Evaluation metadata supplied
- **WHEN** runtime input contains labels, expected outcomes, split/family metadata or generator seeds
- **THEN** closed input validation rejects it before stage execution

### Requirement: Skeleton review and failure behavior
The skeleton SHALL retain independent computed checks when required fields or links are missing, return explicit review blockers, and preserve the distinction between incomplete and completed unable_to_evaluate checks. Explanation failure SHALL use a grounded deterministic fallback while time remains.

#### Scenario: Missing PO and invoice date
- **WHEN** the sample lacks a PO link and invoice date but has valid arithmetic inputs
- **THEN** arithmetic still executes, dependent checks are unable_to_evaluate, and review blockers prevent eligibility

#### Scenario: Unsupported explanation claim
- **WHEN** an explanation stub invents a citation or fails
- **THEN** valid checks survive with a deterministic summary and explicit warning

### Requirement: Executable provider budget verification
Credential-free adapters SHALL exercise the existing provider caps and deadline with controllable time. Malformed extraction responses SHALL fail without repair; transient failures alone SHALL permit one retry. Attempt metadata SHALL record actual dispatches without claiming a real model call.

#### Scenario: Call cap
- **WHEN** six attempts have been dispatched across extraction, matching and explanation
- **THEN** a seventh dispatch is denied before adapter execution

#### Scenario: Deadline
- **WHEN** the 180-second deadline expires before final validation completes
- **THEN** no completed output is emitted

#### Scenario: Invalid extraction response
- **WHEN** the extraction adapter returns malformed schema
- **THEN** processing fails without a retry or repair call

### Requirement: Standalone business sample invocation
A separate one-shot command SHALL read one bounded JSON request, emit one validated JSON result on success, and return nonzero with sanitized stderr and no completed stdout on failure. Existing message diagnostic HTTP/CLI behavior SHALL remain compatible. The sample command SHALL NOT persist jobs or mutate application business state.

#### Scenario: Independent walkthrough
- **WHEN** the documented sample command is run without provider keys or running services
- **THEN** it exits zero with one schema-valid demonstration result

#### Scenario: Invalid command input
- **WHEN** stdin is invalid, oversized or execution fails
- **THEN** the command exits nonzero without leaking evidence or stack traces
