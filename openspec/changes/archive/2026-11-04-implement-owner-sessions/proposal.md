# Proposal

## Why

Verified owners cannot yet sign in or establish revocable workspace identity. [xSyncrAI-012](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-012--implement-owner-login-logout-and-sessions) implements the adopted session policy so authorization, recovery and authenticated UI stories can build on a tested boundary.

## What Changes

- Add protected login, logout and current-account APIs with opaque, digest-only PostgreSQL sessions and eight-hour absolute expiry.
- Rotate pre-login CSRF into session-bound proof, enforce cookie/Origin/transport protections, and provide safe proof recovery after page reload.
- Add shared durable email/IP login-failure limits that remain bounded under concurrent requests and process interruption.
- Add restricted persistence capabilities, credential-version fencing, current membership checks, safe errors and secret-free diagnostics.
- Publish an additive HTTP contract candidate and verify real restricted database and local proxy behavior.
- Keep organization record-route enforcement in 013, recovery in 014, and browser shell/account pages in 051/052. The mock provides workspace/client flows but no owner login screens; that existing UI-reference gap remains with 052.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `owner-account-policy`: Add concrete login/logout/current-account, authenticated CSRF, concurrent durable throttle and restricted session lifecycle requirements under the existing owner policy.

## Impact

Targets `backend/src/apis/accounts.py`, account persistence/password services, an additive application migration after app_0004, database verification/catalog tooling, HTTP releases after current 2.0.0, and local verification scripts/documentation. Reuse the existing Argon2id implementation, account transport settings, trusted proxy handling, `owner_sessions` and restricted auth role; no new authentication framework is planned. Historical migrations/releases, workflow authority, runtime evaluation isolation and diagnostic startup remain unchanged. Dependencies 010 and 011 are Done. Planning leaves 012 To Do; implementation and acceptance evidence are pending.
