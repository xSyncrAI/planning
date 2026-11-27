## ADDED Requirements

### Requirement: Same-authority foreground review recovery
After successful foreground revalidation of the same session, user, organization and role, the review workspace SHALL recover in-memory reading intent, focus/scroll and supported version-bound drafts. Private content and interaction SHALL remain gated during validation. Restored intent SHALL trigger authorized fresh reads; it SHALL NOT restore eligibility, extend expiry or automatically submit any command.

#### Scenario: Return to an inspected historical run
- **WHEN** a reader returns from another app and foreground validation succeeds for unchanged authority
- **THEN** the selected case/run, reading position and supported disclosure state are recovered without replacing it with current accepted findings

#### Scenario: Return to an uncertain owner command
- **WHEN** a dispatched command may have committed before foreground revalidation
- **THEN** unchanged-authority recovery preserves its original body/key as uncertain for explicit retry or receipt inspection, never as a new automatically submitted action

### Requirement: Private recovery fencing and disposal
Recovery snapshots SHALL remain bounded in tab memory, excluded from persisted stores, URLs, logs and development state inspection. They SHALL be inaccessible to private routes until successful authority validation, expire no later than server session expiry and be cleared on logout, page teardown, identity/session replacement, selected-role or organization changes and access loss. Earlier responses SHALL NOT repopulate a cleared scope.

#### Scenario: Membership revoked while away
- **WHEN** foreground validation removes the active membership or changes its role
- **THEN** the old private draft/reading snapshot is discarded, normal access handling applies and no hidden command is replayed

#### Scenario: Dependency error during validation
- **WHEN** current-account validation fails because the service is unavailable
- **THEN** no cached private content or interaction appears; explicit validation retry is offered and any still-bounded snapshot grants no authority

#### Scenario: Context changed under a preserved draft
- **WHEN** authority is unchanged but fresh case or eligibility reads show a version/scope change
- **THEN** an unsubmitted draft requires refreshed inspection and renewed review; an uncertain dispatched command retains exact-retry semantics and cannot be silently rebased
