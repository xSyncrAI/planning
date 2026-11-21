# Inspect case activity and recorded corrections

## Why

The case page now explains reconciliation checks and source evidence, but readers
cannot see the existing persisted case events or why a value changed. The API already
exposes case history and immutable correction inspection. Full scoped decisions and
run-history APIs (040/041) are still To Do, so this slice uses the delivered reads.

## What changes

Continue existing story 058 with an explicitly read-only Case history panel: Activity
and Corrections, bounded pages, recorded actor/timestamp, exact historical before/after
values and the supplied correction rationale. Distinguish no-op commands from changed
inputs. Retain original IDs and evidence lineage in expandable record references.
Adapt the mock's Case history and Harbor Packaging correction-history flow using
persisted APIs; do not reproduce its simulated Save & rerun or clearance behavior.

## Scope

Frontend only; no correction submission, relationship confirmation, reviewer decision,
rerun, notification, provider, database, dependency or contract change. No directory
API exists here, so other actors remain recorded user identifiers rather than invented
names. This does not implement all of 041/058 or finish 069. The inherited foreground
session reset and the two Low focus follow-ups from PR #14 remain separate.

## Validation

Read-only client and real case-route tests; context fences around correction reads;
same-case and same-command continuations; exact/null/empty/no-op values; safe text,
denial, expiry, late responses, revision changes and keyboard paging. Run the full
frontend check/build and documentation checks. Real-service desktop/390px and actual
correction-history data remain independent review gates. No live provider call.
