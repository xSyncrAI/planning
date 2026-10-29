# tenant-identity-storage Specification

## Purpose

Define persistent identity and access boundaries for global xSyncrAI users, organization memberships, restricted client intake, and service-owned data. Story 005 delivers their reviewed design and reference DDL; runtime enforcement is verified in downstream stories.

## Requirements

### Requirement: Global user identity
The storage contract SHALL identify one user by a globally unique normalized email key, preserve the display email, and represent organization access through separate memberships. Credentials and user sessions SHALL belong to the user rather than an organization.

#### Scenario: User belongs to two organizations
- **WHEN** one user joins two organizations
- **THEN** both memberships reference the same user and each independently records access role and active or revoked state

#### Scenario: Membership revoked
- **WHEN** membership in one organization is revoked
- **THEN** the user identity and other memberships remain intact and that organization is no longer accessible through the revoked membership

### Requirement: Organization-consistent relationships
Organization-owned records SHALL carry organization identity, and their relationships SHALL reject references to a different organization. A valid user login SHALL NOT alone authorize access to organization records.

#### Scenario: Cross-organization case relationship
- **WHEN** a write links an organization A case to an organization B batch
- **THEN** the database rejects the relationship even when both object identifiers exist

### Requirement: Fail-closed row access
Tenant data SHALL require database row-level security and application authorization. Owner access SHALL require active membership; client access SHALL be limited to its verified upload request; worker access SHALL use a defined service scope. Missing or invalid context SHALL grant no tenant access, and context SHALL NOT leak between pooled transactions.

#### Scenario: Reused pooled connection
- **WHEN** a connection previously served organization A and a new transaction supplies no access context
- **THEN** the new transaction cannot read or mutate A's tenant records

#### Scenario: Revoked owner membership
- **WHEN** an authenticated owner with a revoked membership requests organization data
- **THEN** access is denied rather than granted solely by the organization identifier in the request

#### Scenario: Worker recovery
- **WHEN** a recovery worker enumerates dispatch work across organizations
- **THEN** it uses an explicitly scoped service capability and cannot thereby read credentials or grant reviewer authority

### Requirement: Separate service ownership
Application and workflow runtime identities SHALL access only their service-owned schemas. Runtime identities SHALL NOT own tables, bypass row security, or perform DDL. Cross-service references SHALL NOT require cross-schema foreign keys or direct workflow reads of application data.

#### Scenario: Workflow attempts direct business access
- **WHEN** the workflow runtime attempts to read application credentials or update a case decision
- **THEN** database privileges deny the operation

### Requirement: Evaluation isolation
Labels, expected provenance, manifests, split and family metadata, and seeds SHALL be inaccessible to application and workflow runtime roles and model inputs. Evaluation storage SHALL use a separate privileged boundary; authorized published metrics SHALL NOT expose sealed inputs or labels.

#### Scenario: Runtime tries to read ground truth
- **WHEN** either runtime identity queries evaluation labels
- **THEN** access is denied regardless of organization context

### Requirement: Protected authentication records
The design SHALL store password hashes or provider identities separately from user profiles, high-entropy secret digests instead of tokens, and invitation-bound keyed verifiers instead of plaintext short codes. Expiry, revocation and consumption SHALL be explicit, and audit SHALL exclude secret material.

#### Scenario: Resend verification code
- **WHEN** a new code generation replaces an earlier one
- **THEN** the earlier generation cannot be consumed and the invitation-wide failed-attempt count is preserved

### Requirement: Request-scoped client submission
Client sessions SHALL remain separate from owner accounts and permit only their request's uploads and receipt. One invitation SHALL permit at most one completed submission; finalization and invitation consumption SHALL be atomic and idempotent.

#### Scenario: Concurrent finalization
- **WHEN** two tabs finalize the same invitation concurrently
- **THEN** one submission is created, a valid retry returns its receipt, and no partial audit or consumed state is committed independently

#### Scenario: Revocation during upload
- **WHEN** an invitation is revoked before finalization
- **THEN** in-flight staged files cannot become usable evidence through that invitation
