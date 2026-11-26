# Contract 21.0.0 migration

This candidate supersedes the local 20.1.0 planning/implementation candidate for the
additive 076 check-outcomes endpoint. Existing pre-076 endpoints remain unchanged.

Outcome items now require `storage_check_id` separately from their public `id`.
Public IDs are deterministic case-scoped local/shared namespace identities, because
local and shared storage tables can legally contain identical UUIDs. Consumers must
use public IDs for card identity and preserve storage/shared/canonical metadata rather
than assume IDs from these namespaces are interchangeable. The frontend 076 reader
requires the finalized schema; deploy the application API first and then its consumer.
Old checks/explanation readers remain the rollback path. No persisted business data
or decisions are rewritten by this migration.
