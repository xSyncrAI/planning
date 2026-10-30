# database-lifecycle Specification

## Purpose

Provide a reproducible PostgreSQL installation and upgrade lifecycle that preserves xSyncrAI's reviewed storage model, independent service ownership and restricted runtime access without making diagnostic startup depend on a database.

## Requirements

### Requirement: Complete reviewed baseline
Explicit initialization SHALL create the reviewed application, workflow and restricted evaluation schema objects from empty PostgreSQL using versioned migrations and controlled role setup. The resulting catalog and behavior SHALL match the reviewed 005 baseline except for documented migration metadata and deployment-role additions.

#### Scenario: Initialize a fresh database
- **WHEN** the documented initialization commands run against an empty supported PostgreSQL database
- **THEN** all 51 reviewed business/evaluation tables and their domains, constraints, functions, policies and grants exist, with migration metadata accounted for separately

### Requirement: Independent schema histories
Application, workflow and restricted evaluation storage SHALL have independently recorded migration histories. A service's ordinary migration credentials SHALL NOT read or alter another service's schema or evaluation labels. Migration coordination SHALL NOT require cross-service foreign keys.

#### Scenario: Upgrade application only
- **WHEN** an application revision is applied using its migration credentials
- **THEN** workflow and evaluation histories and objects remain unchanged and their protected data remains inaccessible

### Requirement: Immutable revision inputs
Published migrations SHALL execute immutable revision-owned definitions rather than loading mutable reference documentation. Their source provenance SHALL be recorded, and implementation changes SHALL use new revisions rather than rewriting applied history.

#### Scenario: Documentation changes later
- **WHEN** reference documentation changes after a baseline revision is published
- **THEN** replaying the published revision still installs its original definitions

### Requirement: Separate bootstrap and runtime authority
Privileged role creation, login provisioning and initial schema-creation authority SHALL be explicit administrative operations. Runtime identities SHALL NOT create roles, perform DDL, own tables, bypass row security or assume migration/helper ownership identities. Ordinary upgrades SHALL NOT require superuser credentials.

#### Scenario: Runtime attempts escalation
- **WHEN** a service login attempts DDL or assumes a schema owner, helper owner or migration identity
- **THEN** PostgreSQL denies the operation

### Requirement: Explicit capability identity
Each runtime login SHALL be limited to its intended capability and SHALL explicitly assume that capability within a transaction before protected operations. Omitting that step SHALL fail closed. Capability identity and tenant context SHALL be cleared at transaction completion.

#### Scenario: Client login omits capability selection
- **WHEN** a client login attempts file insertion without assuming the client capability
- **THEN** access is denied rather than inheriting enough privileges to bypass the staged-file guard

#### Scenario: Client attempts evidence promotion
- **WHEN** a client login assumes its capability and tries to insert validated evidence
- **THEN** the operation is rejected while a correctly scoped staged upload remains permitted

### Requirement: Real-login isolation verification
Database acceptance tests SHALL authenticate using the actual restricted login credentials, in addition to catalog and capability-role checks. They SHALL verify cross-service denial, evaluation denial, intended capability selection and transaction-local tenant isolation.

#### Scenario: Workflow login accesses application data
- **WHEN** the workflow connects through its real login and queries application records
- **THEN** PostgreSQL denies access, including when an arbitrary organization identifier is supplied

### Requirement: Repeatable and failure-safe upgrades
Repeating an upgrade to an already reached revision SHALL preserve data and avoid duplicate objects. Failed transactional revisions SHALL NOT advance their recorded history or leave partially installed definitions. Bootstrap retries SHALL validate existing role properties rather than silently accepting excessive privileges.

#### Scenario: Upgrade interrupted by SQL error
- **WHEN** a revision fails after beginning transactional object changes
- **THEN** the changes and revision update roll back and a corrected retry can proceed from the prior revision

### Requirement: Preservation across forward upgrades
Forward upgrades SHALL preserve existing synthetic business records and scoped access behavior. Unsupported or unexpected database ownership, revision state or baseline drift SHALL produce an actionable failure rather than silently stamping the database current.

#### Scenario: Upgrade populated database
- **WHEN** a supported forward revision is applied to a database containing synthetic evidence and decisions
- **THEN** those records remain intact and protected access still works

### Requirement: Explicit target and secret handling
Database tooling SHALL require an explicit connection target and keep administrative, migration and runtime credentials separate. Secrets SHALL remain outside tracked files and normal logs. Destructive verification/reset SHALL be restricted to explicitly designated disposable databases or containers.

#### Scenario: Verification targets persistent developer data
- **WHEN** a destructive test/reset command is given the ordinary persistent development target
- **THEN** it refuses the target instead of deleting or reinitializing the database

### Requirement: Diagnostic startup compatibility
Adding database tooling SHALL preserve independent database-free startup, liveness and diagnostic behavior of both existing APIs. Migrations SHALL run only through explicit commands, not automatically when an API process starts.

#### Scenario: PostgreSQL unavailable
- **WHEN** either diagnostic API starts without database settings or a running PostgreSQL server
- **THEN** its existing liveness and credential-free demo behavior remain available as previously specified

### Requirement: Restricted evaluation installation
Evaluation definitions SHALL be installed under a separate privileged migration identity. Application/workflow runtime and migration identities SHALL have no access to sealed labels, manifests or seeds. Installing empty evaluation tables SHALL NOT create or expose held-out data.

#### Scenario: Service migrator attempts label access
- **WHEN** either service migration login queries evaluation labels
- **THEN** PostgreSQL denies access even though that login can upgrade its own service schema
