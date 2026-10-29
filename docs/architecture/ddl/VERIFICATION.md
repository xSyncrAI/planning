# xSyncrAI-005 reference DDL verification

Executed October 29, 2026 in `xsyncrai-005-verify-20261029`: a disposable `postgres:18.6` container with `--network none`, no published ports and tmpfs storage. This is reference-schema evidence, not deployed migrations or service acceptance.

PostgreSQL: `PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) on aarch64-unknown-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit`

- Ordered 001–004 load from an empty cluster: passed.
- Catalog: 51 tables, 488 columns across app/workflow/evaluation.
- Rollback suite: 75 PASS notices, no failures.
- Concurrent suite: 5 checks passed.
- Main SQL fixtures rolled back; cross-session synthetic fixtures remained only in the disposable cluster until its cleanup.

Cleanup completed: `docker rm -f xsyncrai-005-verify-20261029` removed the disposable tmpfs cluster. The persistent `xsyncrai-postgres` container remained healthy. Read-only inspection of database `xsyncrai` found zero `app`/`workflow`/`evaluation` schemas, confirming this apply did not load the reference schema there.

## Commands

Commands are documented in [README](README.md): ordered `psql -v ON_ERROR_STOP=1` execution of 001–004 and `verify.sql`, then `python3 docs/architecture/ddl/verify-concurrency.py xsyncrai-005-verify-20261029`. The column dictionary was regenerated from the final loaded PostgreSQL catalog.

## SQL checks

- one global user holds two independent memberships
- global email key unique
- owner sees selected organization only
- owner role cannot read credential hashes
- user cannot select another organization without membership
- revoked membership denies existing login
- missing transaction context fails closed with existing rows
- verified global user can bootstrap organization atomically
- tenant composite foreign key rejects cross-org batch
- intake scoped idempotency identity unique
- identical bytes preserve separate documents
- repeated line numbers remain separate raw rows
- duplicate business invoices are not rejected by uniqueness
- missing tax remains unknown
- redundant decimal zeros accepted
- reject numeric 40.0001::app.qty
- reject numeric 33.33335::app.price
- reject numeric NaN::app.amount
- reject numeric Infinity::app.qty
- reject numeric 1e12::app.qty
- reject numeric 1e16::app.amount
- unsupported negative amount retained exactly
- published invoice revisions immutable
- conflicting receipt key values preserved
- PDF provenance requires actual page
- PDF citation valid without bounding boxes
- snapshots immutable
- sync discovers cross-org work metadata through narrow capability
- sync cannot read credentials
- current result imported atomically
- same result retry returns existing identity
- idempotent import appends one event
- unchanged failed rerun retains accepted analysis and input revision
- changed batch context rejects stale auto-clear import
- late rejected-case result stored as history
- late result cannot reopen rejected case
- two cases participate in one shared shortfall
- shared shortfall counted once
- incomplete check cannot claim pass
- temporary uncertainty preserves same stable issue scope for reactivation
- decision history cannot be deleted
- pre-auth lookup returns one matching verifier only
- code generation advances
- wrong code denied
- valid code creates bounded upload session
- code replay denied
- failed attempts persist after replay
- client sees own request documents only
- client cannot finalize another requests document
- client cannot access owner cases
- client cannot read code verifiers
- valid client finalizes one submission
- finalization retry returns same receipt
- submitted request closes upload access
- finalization audit committed once
- xs_app cannot read labels
- xs_sync cannot read labels
- xs_client cannot read labels
- xs_workflow cannot read labels
- workflow cannot read app business data
- workflow enqueue
- workflow submission idempotent
- workflow reused request with changed payload conflicts
- wrong lease token rejected
- current lease updates progress
- expired lease cannot finish
- replacement lease fences prior worker
- replacement worker completes
- runtime has no unguarded workflow update
- no cross-service foreign keys
- all operational tables force row security
- active request pointer cannot reference another case
- published document storage identity cannot change
- snapshot requires frozen registry and reference payload shape
- real commit clears transaction-local identity

## Concurrent checks

- concurrent code consumption creates exactly one session
- resend keeps invitation-wide attempts and replaces code generation
- concurrent finalization returns one receipt and writes one audit event
- concurrent expected-version writers have exactly one winner
- revoked invitation cannot finalize staged evidence

## Verified file fingerprints

| File | SHA-256 |
| --- | --- |
| 001-ownership.sql | `881a9f053cb05a97f9301225fb8eb9c19390e402f75141759e8d50dbe65d20cb` |
| 002-app.sql | `5639ef5e27a4e37c61301fed0a7bdc83e96600c0dfbac3a901460fb9c1b26627` |
| 003-workflow.sql | `52a9de88fd42db23fb9d3a439957f3fa6857eb5fab424a25c4aa8b9fb23d770d` |
| 004-access.sql | `36d31424e74beccc54c2101a5cc9a173640af62556177cf867eea0f9476db59b` |
| verify.sql | `35c0768bf7b21985144e2f9b4ab128f9ed262bf8061e6c976304c4f74e18529f` |
| verify-concurrency.py | `2f7ec9625a8b0922d79e2d8f4083e2f35513fd067802af34cd06c9644854f86a` |

## Limits and review

RLS is checked under non-owner runtime roles with missing/revoked/cross-request context. PostgreSQL superuser is used only to provision and seed the disposable cluster. Actual HTTP session validation, pool middleware, cryptographic verifier generation/timing, recipient/IP throttling, scanning, adapter classifications, outcome derivation, reviewer authority/applicability and durable worker recovery remain downstream service tests. Reference helper functions exercise transaction/storage boundaries and do not implement those APIs. Full schema-level JSON contract validation and held-out tooling remain 008/019/024/043 work.

User ERD/DDL review was confirmed October 29, 2026 with an archive request; cross-story owner alignment remains pending. The existing development database was not used for DDL or fixture writes. The verification run performed no migration rollout, payment action, commit or push. Archival is recorded separately in the linked task.
