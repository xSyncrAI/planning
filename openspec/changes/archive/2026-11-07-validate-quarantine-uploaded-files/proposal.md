# Proposal

## Why

[xSyncrAI-023](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-023--validate-and-quarantine-uploaded-files) must turn privately staged uploads into safely gated inputs. Story 022 bounds admission but intentionally leaves every document unscanned; downstream normalization cannot consume those candidates yet.

## What Changes

- Run validation on Linux/Compose; retain native host startup for diagnostics and staging with validation disabled.
- Automatically validate admitted documents in a recoverable application-owned background process, separate from upload requests and database transactions around external work.
- Scan immutable bytes before structural parsing, enforce supported detected-content policies and resource bounds, and persist per-document outcomes and safe reasons.
- Preserve whole-request admission, ordered identities and replay semantics; allow later per-file validation success/failure.
- Retry infrastructure failures without treating files as clean; fence stale workers, reset and storage changes.
- Expose validation progress through authorized batch inspection and wire real validation into local/demo startup and dependency verification.
- Keep normalization (024), client intake, frontend delivery (054), previews/downloads, analysis workers and reconciliation outside scope.

## Capabilities

### New Capabilities

- `evidence-validation`: durable automatic validation, scanning, detected-content policy, safe outcomes and downstream eligibility.

### Modified Capabilities

- `local-development-environment`: permit and verify the automatic evidence validator while deferring analysis workers and preserving database-free diagnostics.

## Impact

Backend validation runner, private file access, batch inspection contracts, additive application migration and narrow database capabilities; Compose/demo lifecycle and reset fencing; locked parser dependencies if required; isolated service/database/scanner acceptance. Existing owner intake requirements remain unchanged. The prerequisite [022 task](../../../../tasks/xSyncrAI-022.md) is archived but still In Review; its delivered foundation is available, and its review status is not changed here. Product/security policy follows [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) and the [intake handoff](../../../../backend/INTAKE.md).
