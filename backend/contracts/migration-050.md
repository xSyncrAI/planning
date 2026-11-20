# HTTP candidate 9.0.0 migration: integrated business outcomes

The local candidate adds `durable-business-v2` / `application-source-v2`, rich
versioned checks/claims/provenance, business-capable readiness, and accepted
explanation reads. Execution disposition additionally represents accepted and
invalid output, with accepted/historical/invalid aggregate counts. Closed consumers
that validate the earlier disposition/capability vocabulary must upgrade; this
major release records that compatibility boundary. Independent backend, workflow
and frontend consumer snapshots are pinned together by the contract publisher.

Existing diagnostic and durable-skeleton routes retain their request/result
contracts. The business routes recognize the v2 variant; frozen v1 input/result
bytes are retained but never upgraded in place or promoted. Unsupported versions
fail safely. Owners explicitly rerun to obtain a new request identity.

Explicitly upgrade application history through app_0018 and workflow through
wf_0003, then deploy compatible API, worker, sync and browser images. No startup
migration or implicit policy installation occurs. Organization policy remains the
explicit immutable fixture-v0.1 definition. Configure business execution only with
its workflow runtime capability and internal service credential. Worker children
receive no keys, database credentials or evidence mounts.

Before compatible activation, unavailable capability is expected; no skeleton
fallback or fabricated business completion is allowed. Stop/fence consumers to
roll back activation, preserve history and use forward repair on populated
instances. Do not downgrade or silently rewrite retained envelopes, requests,
results, decisions or published HTTP releases. Acceptance is reconciliation only
and never grants payment authority.
