# Proposal

## Why

[xSyncrAI-015](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-015--test-the-complete-owner-account-lifecycle) needs repeatable evidence that the delivered account components work together across two synthetic organizations. Separate mocked HTTP/UI tests and restricted PostgreSQL verifiers do not prove the complete browser, email and persistence journey.

## What Changes

- Add an isolated acceptance harness using real application HTTP, restricted PostgreSQL runtime capabilities, local Mailpit and the built React frontend.
- Add browser coverage for registration, explicit verification mail request/confirmation, login, recovery and logout for two independently registered organizations.
- Add integrated negative checks for cross-organization access, expiry, reset/session revocation, logout replay and CSRF rejection with unchanged state.
- Document reproducible execution, safe cleanup, mock-aligned review evidence and the boundary between foundation authorization tests and future endpoint acceptance.

## Capabilities

### New Capabilities

None. This is test tooling for existing behavior; `skip_specs: true` intentionally omits delta specifications.

### Modified Capabilities

None. Existing owner-account-policy, owner-account-onboarding, workspace-navigation and tenant-identity-storage requirements remain authoritative.

## Impact

Planned changes affect acceptance tooling/tests, frontend test dependencies and lockfile, execution documentation and the story task record. Playwright with Chromium is the proposed browser runner; browser installation is an explicit prerequisite. No public API, runtime authorization policy, migration or business endpoint is added. The [account design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) owns account behavior; [mock account flows](../../../../mocks/README.md#owner-login-and-account-preview) guide appearance and interactions. Story 013 stays In Review; its archived foundation can support test-only authorization probes without claiming real file/client/workflow acceptance.
