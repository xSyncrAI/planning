# Application contract 6.0.0 — normalization inspection

This draft follows 5.0.0. Batch document responses add optional nullable
`normalization`, with pending/running/retry_wait/succeeded/failed/deferred state,
adapter/schema version, safe reason and nullable record/finding counts.
Security `state`/`validation` and ordered admission/replay identities retain their
existing meaning. Normalization success can contain field findings and does not
mean ready batch, finalized evidence, case creation or reconciliation success.

The application adds independent `/health/normalization` readiness. Disabled
returns 200; enabled startup/dependency failure returns 503; ready returns 200.
Liveness and `/health/validation` remain independent. These response/schema
additions are published under a major version for conservative consumer schema
compatibility. Existing requests, authentication, errors and routes are preserved.

Upgrade the application database explicitly through app_0010 before deploying
the enabled consumer. Refresh generated/validated consumer schemas to accept
the new optional field and readiness route; older clients may ignore the field,
but strict response validators must update. Absence/null is not success.
Previous snapshots remain immutable. Adapter and runtime acceptance evidence is
tracked in tasks/xSyncrAI-024.md; publication alone is not delivery acceptance.
