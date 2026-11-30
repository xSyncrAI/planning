# Contract candidate 25.0.0

The 078 processing routes are additive: `/progress/v2` supplies blocked-aware stage
counts; `/progress/outcomes` supplies selected-submission recorded acceptance
categories. Released `/progress`, `/execution` and worker contracts remain intact.
Deploy the additive application reads before the frontend. New frontend builds
fall back to v1 on explicit unsupported routes and label unsupported category or
blocked coverage rather than inventing counts. No database migration is added.

The previous 24.0.0 snapshot also predates already-implemented capacity/readiness
and AI-usage changes in this checkout. Its Readiness model gains optional
invoice_limit, line_count and line_limit properties, and the batch AI-usage GET
and its usage schemas are new. These are existing large-CSV/usage work, not 078
runtime changes. The conservative comparator treats expanded existing response
schemas as breaking, so this cumulative local candidate uses a new major with
this explicit migration note. Existing required readiness fields are unchanged.
Clients using closed response decoders must update for the additional optional
properties before depending on them. Preserve prior immutable snapshots; do not
rewrite 24.0.0 or alter unrelated runtime behavior to force minor compatibility.

Rollback may restore the previous frontend while keeping additive server routes;
retained inputs/results and acceptance observations stay unchanged. This is local
contract snapshot publication and synchronization only, not remote deployment.
