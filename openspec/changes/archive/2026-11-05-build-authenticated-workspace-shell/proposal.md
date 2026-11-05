# Proposal

## Why

The account APIs are delivered, but React still renders an anonymous scaffold with no account context or session handling. [xSyncrAI-051](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-051--build-the-authenticated-material-ui-shell) supplies the authenticated foundation that 052's account pages will enter after sign-in.

## What Changes

- **BREAKING browser behavior:** gate the six workspace routes on current owner-session validation; provide loading, unavailable, signed-out, expired and no-membership states without exposing stale workspace content.
- Display real user, organization and membership context with responsive Material UI navigation/theme aligned to the [mock](../../../../mocks/index.html), while business pages retain honest unimplemented-content states.
- Add Redux Toolkit/React Redux session and workspace slices, addressing the existing state-management direction recorded with 002 without rewriting its historical delivery claim.
- Add a cookie-based session client, safe sign-out, fixed-expiry handling, stale-response protection and in-memory-only selection/proof handling.
- Preserve credential-free service diagnostics at public `/diagnostics`, also available from authenticated Overview. Update startup/verification instructions for this boundary.
- Provide a truthful `/login` handoff destination and shared session entry contract for 052. Registration/login/recovery forms and token landing pages remain 052; full server organization/role authorization remains 013. No mock sample identity, metrics or authentication bypass enters runtime.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `workspace-navigation`: Extend the scaffold contract with session-gated routing, current account/organization context, mock-aligned presentation, state management and truthful offline/error/empty behavior.
- `demo-connectivity`: Preserve the existing diagnostic interaction on a public route independent of owner authentication, while retaining its authenticated Overview entry.

## Impact

Targets frontend routing/layout/theme, a session API client and Redux slices, dependency lockfile, frontend/unit/browser checks and relevant local-development documentation. Reuse current 2.2.0 HTTP consumer contracts and existing backend APIs without schema, migration or HTTP-release changes. Dependencies 002/008/012 are Done; 014 is also Done for the subsequent 052 flow. Story 051 remains To Do during planning. The existing 002 Redux discrepancy and changed public navigation behavior are explicit; business-page and account-form delivery are not claimed here.
