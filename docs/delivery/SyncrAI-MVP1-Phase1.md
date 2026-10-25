# xSyncrAI — MVP 1, Phase 1: Foundations and Secure Intake

Status: planned delivery scope. Secure client uploads are a required Phase 1 feature, not stretch scope. This phase establishes the evidence intake boundary used by the later reconciliation workflow. It does not claim any backend or security control has already been implemented.

## Phase objective

An authenticated owner can collect synthetic evidence through direct upload or an external client request. A client verifies a short-lived code, submits only to their designated request, and receives a receipt. The owner sees a validated, traceable submission ready for reconciliation.

## Deliverables

| Deliverable | Phase 1 behavior | Acceptance evidence |
| --- | --- | --- |
| Service foundation | React/Material UI frontend, FastAPI application API, FastAPI/LangGraph service skeleton, PostgreSQL schemas/roles, and migrations | Local environment starts; health checks pass; service database permissions are isolated |
| Owner access | Proposed owner registration, email verification, login/recovery, and organization-scoped access | Unauthenticated and cross-organization actions fail |
| Internal intake | Owner uploads supported synthetic files to a batch | Accepted/rejected files and validation reasons are visible |
| Client upload requests | Owner binds an invitation to one client, email, organization, and intake batch | Owner can create, inspect, and revoke their own requests only |
| Expiring verification | Bound-email code delivery, code verification, attempt limits, and resend throttling | Wrong, expired, consumed, and superseded codes fail; resend does not reset attempts |
| Restricted upload session | Verified client can submit files to that request only | Session expiry, revocation, and request completion block further uploads; no case/account access |
| Validated file intake | Size/count/type checks, generated storage keys, quarantine, safe parsing boundary, and scanning | Invalid or unscanned files cannot become usable evidence |
| Submission receipt and owner inbox | One finalized submission per request with a receipt and client-labeled intake entry | Duplicate finalization returns the same result; owner can inspect file validation status |
| Audit and provenance | Record source/client/request identifiers, actor, timestamps, validation, and revocation/submission events | History is traceable without logging invitation secrets or codes |
| Reconciliation handoff | Owner explicitly starts processing only for validated evidence | Client upload alone neither starts reconciliation nor approves an exception |

## Proposed security defaults

- Invitation: 24 hours, owner-revocable.
- Email code: 8 digits, single use, expires after 10 minutes.
- Verified session: 30 minutes, capped by invitation expiry.
- Failed attempts: five per invitation across resends.
- Resends: 60-second cooldown, five sends/hour per invitation, plus recipient/IP throttles.
- Files: up to 10, 10 MB each, 50 MB total; supported PDF, CSV, TXT, and EML only.

All checks run server-side with server time. Secrets use secure generation and stored verifiers, sessions use scoped secure cookies, and public intake uses TLS. The [secure client-intake specification](../architecture/SyncrAI-Client-Intake.md) is the detailed control and endpoint reference. These default values remain configurable proposals; delivery must not omit the enforcement itself.

## Implementation order within Phase 1

1. Define contracts, PostgreSQL migrations, service roles, owner identity, and organization boundaries.
2. Implement direct intake, staged file storage, validation/quarantine, and audit records.
3. Implement client-bound invitations, mail delivery adapter, code consumption, throttling, and scoped sessions.
4. Implement client file staging/finalization, owner inbox, revocation, and receipt views.
5. Verify abuse cases and the validated-evidence handoff using synthetic records.

Local development uses Mailpit to capture real server-generated verification and recovery messages. Tests use an injected clock to exercise expiry without sleeping. Codes are not hardcoded or returned by runtime debug endpoints. A hosted client flow requires actual controlled delivery and server security; displaying a demo code in the HTML mock does not satisfy the Phase 1 verification requirement.

## Completion gate

Phase 1 is complete when a synthetic client submission can reach the correct owner's intake inbox, invalid access and files fail safely, audit history exists, and only validated evidence can enter reconciliation through an owner action. Test concurrent verification/finalization, code replay, throttling, expired/revoked sessions, cross-client/organization access, and cleanup of abandoned files. No real confidential business data is permitted.

## Following phases and exclusions

The remaining MVP 1 milestones add deterministic reconciliation, durable workflow processing, extraction, reviewer decisions, grounded explanations, and evaluation. Use the [architecture implementation sequence](../architecture/SyncrAI-MVP1-Architecture.md#9-implementation-sequence) for those milestones. Grouping, scoped batch decisions, and CSV export remain stretch. A general client portal, client approval authority, enterprise SSO administration, payment execution, and policy learning are outside Phase 1.

The [HTML prototype](../../mocks/index.html) demonstrates the owner/client experience only. It does not implement this delivery gate.

## Tracking

Use [xSyncrAI issue IDs and acceptance criteria](xSyncrAI-MVP1-Backlog.md). Owner onboarding remains a proposed design pending xSyncrAI-009; see [account creation](../architecture/xSyncrAI-Account-Access.md). Phase 1 includes the minimal graph and connectivity test; the full reconciliation pipeline follows in Phase 2 of MVP 1.
