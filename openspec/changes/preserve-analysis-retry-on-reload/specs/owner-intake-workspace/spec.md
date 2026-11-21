## ADDED Requirements

### Requirement: Analysis retry survives a same-tab reload

The workspace SHALL keep an uncertain Start analysis or Rerun checks command through a same-tab
reload. It SHALL restore it only after the session check verifies the same signed-in owner,
organization and target, and SHALL submit it only after an explicit retry.

#### Scenario: Retry after a reload
- **WHEN** an owner's analysis response was lost and the owner reloads the same tab
- **THEN** after the session is verified, the workspace offers a retry of that command
- **AND** an explicit retry sends the identical body and idempotency key with a fresh CSRF proof
- **AND** no request is sent automatically

#### Scenario: Another scope after a reload
- **WHEN** the reloaded session belongs to another account, or the user is no longer an owner of that organization
- **THEN** the saved command is removed and no retry is offered

#### Scenario: Authority ends
- **WHEN** the owner signs out, the session is rejected or expires, the account is replaced, or the owner changes organization
- **THEN** every saved analysis command is removed
