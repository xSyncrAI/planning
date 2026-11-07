# Tenant identity runtime authorization delta

## ADDED Requirements

### Requirement: Owner business permission boundary
Every owner record/file operation SHALL require a valid current owner session and active membership in its selected organization. Baseline reads SHALL permit owner, reviewer and viewer; baseline writes SHALL permit owner and reviewer only. Unknown roles or operations SHALL fail closed. Endpoint-specific restrictions SHALL narrow rather than expand these permissions.

#### Scenario: Role and organization selection
- **WHEN** a viewer attempts a write, a member selects another organization, or a caller submits a forged role or user identifier
- **THEN** access is denied and no business state changes; browser claims never establish authority

#### Scenario: Independent memberships
- **WHEN** a user has viewer membership in A and owner membership in B
- **THEN** only the selected organization's current role determines permission, and B's role grants no write authority in A

### Requirement: Transaction-bound business authority
Business database operations SHALL validate session, credential version, enabled/verified user, membership and operation permission within the transaction performing the operation. Revocation and authorization SHALL have a defined ordering. Context SHALL derive from verified authority, remain transaction-local and grant no access after commit or rollback.

#### Scenario: Authority changes after request preflight
- **WHEN** logout, credential reset, disablement, expiry or membership revocation becomes effective before transaction authorization
- **THEN** the operation is denied despite an earlier successful request-level check

#### Scenario: Revocation races a mutation
- **WHEN** a protected mutation and revocation overlap
- **THEN** either the authorized mutation commits before revocation becomes effective or the mutation is denied; stale preflight authority cannot commit after effective revocation

#### Scenario: Pool reuse after failure
- **WHEN** an A-scoped transaction commits or rolls back and its connection serves B or an unscoped transaction
- **THEN** neither transaction inherits A's authority

### Requirement: Safe owner business failures and browser protection
Missing or invalid owner credentials SHALL yield 401 unauthenticated. Valid sessions lacking membership or role permission SHALL yield 403 forbidden. Foreign or missing resources within an authorized organization SHALL yield indistinguishable 404 not_found. Unsafe operations SHALL require exact trusted Origin and session-bound CSRF. Failures SHALL use safe correlated no-store errors; unavailable authorization storage SHALL yield 503.

#### Scenario: Foreign object identifier
- **WHEN** an A-authorized caller supplies a B-owned record or file identifier
- **THEN** the result matches a missing identifier, discloses no metadata or bytes and makes no change

#### Scenario: Invalid browser context or unavailable storage
- **WHEN** an unsafe owner operation lacks matching Origin/proof or authorization storage is unavailable
- **THEN** it fails respectively with 403 or 503 before business mutation, without exposing cookies, tokens or database details

### Requirement: Distinct client and business workflow authority
Upload-only, pre-login and account-action tokens SHALL confer no owner record/file or business workflow authority, including when placed in an owner-cookie field. Browser business workflow requests SHALL pass through authorized application operations. Workflow execution SHALL NOT grant owner authority, approve decisions or authorize payment.

#### Scenario: Upload-only caller attempts escalation
- **WHEN** an upload-only caller requests owner data, file bytes, analysis submission or a business decision
- **THEN** owner authentication fails and no business workflow is dispatched

### Requirement: Narrow public diagnostic exception
Health/discovery, public diagnostic UI and the existing application and internal sample demo-run endpoints SHALL remain credential-free and account-database-independent. The exception SHALL grant no tenant access, file handling, durable business analysis or decision authority. Account onboarding routes SHALL retain their existing purpose-specific protection.

#### Scenario: Signed-out connectivity check
- **WHEN** a signed-out caller runs the sample diagnostic with account storage unavailable
- **THEN** the existing diagnostic contract still applies and no owner or client authority is issued

#### Scenario: Diagnostic cannot become a business entry point
- **WHEN** a caller supplies organization, file or business-operation claims to the strict diagnostic payload
- **THEN** validation rejects the extra fields before dispatch and no tenant data is accessed

### Requirement: Explicit route coverage and downstream adoption
Application routes SHALL declare their access policy; unclassified owner business routes SHALL fail closed. Every delivered owner record/file route SHALL use the shared permission boundary and include denial evidence. Shared-boundary verification SHALL NOT establish acceptance of unimplemented endpoints. Later business workflow endpoints SHALL establish their service boundary before exposure to clients.

#### Scenario: New record or file route
- **WHEN** a business route is added without an access policy or bypasses shared authorization
- **THEN** route coverage checks fail and the route cannot silently inherit public diagnostic access

#### Scenario: Foundation verification before business delivery
- **WHEN** test-only routes demonstrate authorization before intake and case endpoints exist
- **THEN** evidence identifies that scope and keeps actual endpoint/file and client-session acceptance pending in owning stories
