## ADDED Requirements

### Requirement: Analysis retry survives a same-tab reload

The workspace SHALL keep an uncertain Start analysis or Rerun checks command through a same-tab
reload when session storage is available. It SHALL restore a retry only for the verified
owner, active organization and matching target. The workspace opens in the first active
organization by ID after reload.

#### Scenario: Retry after a reload
- **WHEN** an owner's analysis response was lost and the same tab reloads into that organization's matching target
- **THEN** after session verification the workspace offers an explicit retry, or displays the original receipt if readiness has confirmed it
- **AND** an explicit retry sends the identical body and idempotency key with a fresh CSRF proof
- **AND** reload never submits a command automatically

#### Scenario: Reload opens a different organization
- **WHEN** a multi-organization owner's saved command belongs to a different organization from the one selected after reload
- **THEN** the workspace does not offer that retry in the selected organization
- **AND** an explicit switch to the command's organization clears the saved retry

#### Scenario: Another scope after a reload
- **WHEN** the reloaded session belongs to another account, or the user is no longer an owner of that organization
- **THEN** the saved command is removed and no retry is offered

#### Scenario: Authority ends
- **WHEN** the owner signs out, the session is rejected or expires, the account is replaced, or the owner changes organization
- **THEN** every saved analysis command is removed
