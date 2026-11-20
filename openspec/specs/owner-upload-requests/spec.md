# owner-upload-requests Specification

## Purpose

Allow an authenticated owner to create a client-bound expiring invitation and inspect its private metadata before downstream email and upload capabilities are delivered.

## Requirements

### Requirement: Owner-bound invitation creation
The system SHALL bind each invitation to one client identity, destination email, organization, staging batch and creating owner. Creation SHALL require current owner authority, trusted browser origin and session-bound CSRF. Client, request and secret-free audit lineage SHALL commit atomically.

#### Scenario: Valid creation
- **WHEN** an authorized owner creates an invitation for an existing staging batch in the selected organization
- **THEN** creation returns its identifiers, normalized destination email, server timestamps and a one-time invitation token

#### Scenario: Foreign or closed batch
- **WHEN** creation targets a foreign/missing batch or a non-staging batch
- **THEN** it returns respectively indistinguishable 404 or 409 without persisting a partial client, request or audit event

#### Scenario: Insufficient authority
- **WHEN** a reviewer, viewer, signed-out caller, upload-only caller or invalid browser context attempts creation
- **THEN** it is denied before publishing an invitation

### Requirement: Expiring digest-only invitation secrets
The system SHALL generate a high-entropy invitation token, persist only its digest and expire the invitation after 24 server-controlled hours. The token SHALL appear only in its successful creation response. Reads, audit metadata and errors SHALL omit both the token and digest.

#### Scenario: Later inspection
- **WHEN** the creating owner lists or inspects an invitation
- **THEN** no token or digest is returned and expired, submitted or revoked state is shown accurately without changing the stored history

#### Scenario: Invalid command
- **WHEN** a command contains an invalid email, blank/oversized client name, extra fields or a caller-supplied secret/lifetime
- **THEN** it is rejected with a safe correlated error and no invitation is created

### Requirement: Private bounded invitation reads
Only the creating owner SHALL list or inspect an invitation through the public API. Reads SHALL recheck current authority, constrain organization and creator, use bounded pagination and return no-store responses.

#### Scenario: Different owner or organization
- **WHEN** an authenticated owner inspects another owner's invitation, even in the same organization
- **THEN** the response matches a missing invitation and lists exclude it

#### Scenario: Pagination context changes
- **WHEN** a cursor from a different organization, owner or batch filter is supplied
- **THEN** the query is rejected instead of reading another context

### Requirement: Invitation metadata grants no client authority
Creating an invitation SHALL NOT send email, create a client session, accept files, change analysis eligibility, approve exceptions or authorize payment.

#### Scenario: Invitation exists before downstream delivery
- **WHEN** an invitation has been created
- **THEN** its existence alone grants no owner data access or working client-upload capability
