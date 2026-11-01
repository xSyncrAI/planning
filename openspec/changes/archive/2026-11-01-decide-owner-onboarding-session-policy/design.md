# Design

## Context

See [proposal](proposal.md) for motivation. 005/006 delivered global users, memberships, credentials, owner sessions with fixed expiry and credential versions, and purpose-bound account tokens. Backend code currently exposes health/demo only; its opt-in database helper selects transaction-local capabilities. 008 publishes planned auth errors without selecting transport. Compose already provides Mailpit and a same-origin frontend `/api` proxy on loopback HTTP.

The mock covers workspace and client upload interactions, not owner signup/login/recovery. Its client codes and 30-minute upload sessions are not owner policy. Owner pages remain 052 scope; their missing mock coverage should be explicitly documented in that story's plan.

## Goals / Non-Goals

**Goals:** Produce an actionable decision record and downstream verification matrix without claiming runtime security. Preserve global identity and active-membership boundaries.

**Non-Goals:** Implement accounts, introduce an identity provider, deploy TLS tooling, alter reference DDL, publish endpoint contracts, install dependencies, or complete dependent stories.

## Decisions

### Confirmed onboarding

The user selected self-registration with email/password and Mailpit verification on November 1, 2026. Seeded identities support tests only; external identity providers and team invitations are deferred. One initial owner creates one organization atomically; duplicate normalized identities never attach a new membership through registration. Recovery preserves identity and memberships. Preserve display email separately; lowercasing and trimming the identity key follows 005's proposed convention. Do not strip plus tags or dots.

### Proposed defaults for review

All choices below are proposed defaults, not independently confirmed user decisions. Approval/apply of this plan adopts them into the maintained account design.

| Concern | Selected policy | Reason and alternative |
| --- | --- | --- |
| Passwords | `pwdlib[argon2]`, Argon2id; 15–128 characters, offline common/compromised-password blocklist, no composition rules or periodic expiry | Fits FastAPI guidance; bcrypt or a full identity framework adds no needed capability here. Pin compatible versions during 010, benchmark hashing and record parameters. |
| Tokens | Python `secrets`, 32 random bytes, URL-safe encoding; SHA-256 digests in existing tables; constant-time checks | High-entropy opaque tokens fit current digest storage; JWTs add validation/key lifecycle without removing server revocation needs. |
| Owner session | Fresh login token; eight-hour absolute expiry; no idle renewal, refresh tokens, remember-me or automatic login after verification/reset | Existing schema has fixed expiry and no last-activity field. Idle timeout is deferred rather than introducing a migration in this spike. Reauthentication creates a new session. |
| Account links | Verification 24 hours; reset 30 minutes; resend replaces prior purpose tokens | Owner links differ from short client codes. Consume under row lock; reset atomically increments credential version and revokes all sessions. |
| Cookies | Host-only HttpOnly SameSite=Lax, Path=/; `__Host-xs_owner` with Secure for HTTPS; distinct `xs_owner_local` for explicit loopback HTTP | Browser web storage is excluded. Starlette cookie helpers transport the opaque identifier; signed client-side SessionMiddleware does not replace PostgreSQL sessions. |
| CSRF | Exact configured Origin plus synchronizer token in a custom header on unsafe methods | SameSite alone is insufficient. Provide a short-lived pre-login CSRF context, rotate at login, bind authenticated proof to session, and reject absent/mismatched proof. Safe GETs never consume account tokens. |
| Local transport | Explicit opt-in local/test loopback HTTP using existing same-origin proxy; fail startup for insecure hosted settings | Avoid local CA setup as required MVP infrastructure. HTTPS remains required otherwise; no gateway/tool is installed by 009. Future hosted deployment chooses TLS termination separately. |
| Abuse limits | Email and IP buckets: send cooldown 60 seconds, five/hour; login ten failures/15 minutes | Durable shared counters required downstream, with trusted proxy/IP configuration. Existing schema lacks counters; 011/012/014 must design migrations/storage, not rely on process memory. No permanent account lockout. |

Registration, verification request and reset request use identical generic responses for existing/unknown identities; use dummy hash checks for unknown-login paths. Disabled/unverified accounts do not receive workspace sessions. Only correct credentials can produce a limited verification-required response. Email sending occurs after commit; failure leaves a recoverable pending account, and resend is supported. Never send raw secrets to workflow or audit.

Email links use a configured allowlisted public origin and fragment-carried token; the future owner page removes the fragment promptly and POSTs the token after an explicit user action with CSRF proof. No token in URL query/access logs, no GET mutation, no third-party resources on token pages, and Referrer-Policy: no-referrer. PostgreSQL timestamps and server checks define expiry; tests inject clocks without runtime bypass routes.

### Applying a policy spike

Apply updates the owning account design and links the decision to 005/008 and downstream stories. The new spec is a target policy, not implementation evidence. Preserve existing immutable contracts; account endpoint publication is owned by the corresponding implementation stories.

| Downstream owner | Handoff / future evidence |
| --- | --- |
| 010 | Atomic registration, normalized-email duplicates, hashes and rollback; dependency pin and blocklist provenance |
| 011 | Mailpit verification, token replacement/expiry/reuse and durable send limits |
| 012 | Cookie login/logout/current account, CSRF bootstrap, fixed expiry, revocation, credential fencing and transport guards |
| 013 | Membership and cross-organization authorization on every protected operation |
| 014 | Generic recovery, one-use reset and atomic global session invalidation |
| 015 | Two-organization lifecycle, controlled-clock expiry, CSRF and access-negative tests |
| 051/052 | Account/session UI states, accessible forms, token-page handling and explicit owner mock gap |

## Risks / Trade-offs

- Fixed lifetime permits an unattended session for up to eight hours → require logout, reauthentication at expiry and reconsider idle expiry before hosted use.
- Loopback HTTP is a local transport concession → explicit profile/origin checks, separate cookie name, no hosted activation, and downstream browser tests.
- Lowercasing the local part can merge theoretically case-sensitive addresses → record this deliberate MVP identity convention; no provider-specific rewriting.
- Throttling needs persistence not present today → assign storage/migration acceptance to account implementers; 009 does not claim counters exist.
- Existing 008 archival and 016 work are present in the working tree → change only 009 artifacts and its index row.

## Migration Plan

009 requires no runtime migration or restart. During apply, update the account-design decision sections, check links/backlog consistency, and record policy review evidence. Rollback is a documentation/spec revision before downstream implementation; deployed account changes require their own migration plans. Do not mark 010–015 complete or publish runtime endpoints during this spike.

## Open Questions

Only implementation details remain deferrable: exact compatible dependency versions, blocklist artifact/version, Argon2 benchmark settings and account-test fixture locations. These must be documented by their downstream owners without weakening this policy.

## References

- [FastAPI password hashing](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/): pwdlib/Argon2 usage, not a requirement to adopt JWT transport.
- [Starlette middleware](https://www.starlette.io/middleware/): signed cookie session behavior and cookie settings.
- [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet): server expiry, transport and revocation considerations. Numeric lifetimes above are project choices, not a claim of standards compliance.
