# 18.1.0 owner decision API candidate

Explicitly deploy app_0028 before exposing the decision routes. API startup never
migrates. The application capability gains narrow function execution and tenant
reads, with no general decision/case table mutation grants. Session, CSRF, Origin
and current owner authority are required for publication; reviewer write authority
is insufficient. The decision context is owner-only; receipts use existing
organization read authority.

New routes are under the existing organization/case prefix: decision-context,
decisions POST/list, and decision detail. Commands carry explicit observation
scope, expected version and durable retry identity. Exact retries return original
commit receipts rather than current case state. Read the case separately after a
receipt. Legacy decisions expose explicit receipt unavailability and preserve
existing rationale/history links, without fabricated commit snapshots.

Consumers must retain the original version-bound command for an uncertain retry.
Changed keys/payloads do not substitute for replay. Decision context pagination is
bound to the case version; refresh on conflict. Aggregate blockers cover the entire
analysis, not only the returned page. Input and unsupported blockers cannot be
resolved as business discrepancies; local request-more sends no messages.

No existing decision UI is enabled. Full closure is human_resolved, distinct from
auto_cleared. Rejection advances batch context and requires explicit reevaluation
and review of affected peers. Decisions do not authorize payment. V2/V3/V4 result
admission stays intact; application-owned retained resolutions are checked during
acceptance without rewriting workflow results.

Roll back endpoint exposure first and preserve recorded decisions/receipts. Use a
forward correction for retained databases. Empty harness-owned targets alone can
exercise downgrade/re-upgrade; populated receipts block schema downgrade.

This immutable local contract candidate still needs review. It is not a deployed
release, an evaluation claim, or authorization for paid provider usage.
