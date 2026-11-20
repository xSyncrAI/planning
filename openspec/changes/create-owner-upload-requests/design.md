# Design

## Context

See [proposal](proposal.md). Base is main `265a036`, with 039 delivered. 028 is To Do and no active branch/PR names it; unpublished teammate work cannot be observed. Existing `clients`, `upload_requests`, audit and intake-context tables are reused. General owner routes also admit reviewers/viewers, so these endpoints must narrow the role to owner and metadata reads to `created_by`.

## Goals / Non-Goals

**Goals:** deliver the existing 028 acceptance without workflow dependencies or a second intake architecture.

**Non-Goals:** 029–035 email/code/session/upload/revocation behavior, UI 055/056, any change to owner-origin analysis eligibility, or changes to 070.

## Decisions

- Use the existing transaction-bound `OwnerRouter`, exact-origin/session-CSRF protection, safe errors and no-store responses. Creation reauthorizes after bounded body transfer. Reviewer and viewer access is denied explicitly.
- POST accepts a staging batch UUID, client name (1–200 characters) and a syntactically normalized email (up to 254 characters). It creates a distinct client identity as an invitation snapshot; no mutable client-management API is introduced. Email syntax validation does not establish mailbox ownership.
- A narrow SECURITY DEFINER function derives organization/actor from authorized transaction context and repeats owner membership checks. It locks the batch, then inserts client, invitation, audit event and intake lineage atomically. No general `xs_app` INSERT grant is added. Foreign/missing batches both return 404; a non-staging batch returns 409. Existing RLS and composite foreign keys remain.
- Generate 32 random bytes with `secrets.token_urlsafe(32)`, persist only SHA-256, and return the raw token once in the creation response. Reads omit both token and digest. Expiry is exactly 24 hours from one server timestamp, with no browser-supplied lifetime or address override.
- Creation is intentionally not idempotent: repeat POST creates a distinct invitation and token. Lost creation responses cannot recover the token. Owner-facing UI/link delivery/revocation remain downstream; the API does not claim the token already opens a functioning upload page.
- List uses a limit of 1–100 and a keyset cursor bound to organization, creator and optional batch filter. Every page reauthorizes. Status is derived at read time: submitted, then revoked, then expired, otherwise active. Historical records remain visible to their creating owner.
- Add additive HTTP release 8.3.0. Existing contracts remain immutable. The app_0016 function migration has a generated catalog expectation and refuses destructive downgrade; forward repair retains invitation history.

## Risks / Trade-offs

- A raw creation response is a secret → no-store response, no query-string token, no token/digest in later reads/audit/errors; synthetic canaries in tests.
- General database RLS permits organization members to read these tables → public API queries additionally require owner role and creator equality. The backend capability remains trusted; this does not redefine all database member access.
- Client upload flow is not complete → documentation states the delivered boundary and downstream dependencies. Creating an invitation does not change owner-origin attestations or authorize processing.
- Main may advance while work is in progress → separate draft PR, base pinned; no merge to main or changes to PR #8.

## Migration Plan

Apply app_0016 through existing explicit migration tooling, then deploy the additive API. No startup migration. No old rows are rewritten. Roll back API wiring if necessary; retain persisted invitation and audit history. Review migration/catalog and independent security verification before merge.
