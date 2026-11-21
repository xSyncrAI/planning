## Flow

The verified owner can request readiness for a stale case or a case whose last
execution failed, provided it is neither rejected nor already queued or running.
A previously dispatched request with an uncertain response can still be retried.
Saving a correction continues to require a separate case refresh and confirmation
before a rerun. A single case rerun leaves peer cases in their existing states.

The browser reads the existing case readiness endpoint and compares its case
version with the open case. It builds the case POST from the server's policy,
expected batch context, and case version. The original batch submission returned
by readiness describes the initial analysis and provides no evidence of a case
rerun. Only an HTTP 202 with a receipt for the exact case, batch, context, and one
request confirms enqueueing. A manual read shows subsequent progress or findings.

An uncertain write may already have committed. An explicit retry uses a fresh
CSRF proof and the original command and key, even if its acceptance advanced the
case version. The existing session-storage cleanup covers both batch and case
analysis retry keys. The case key includes the actor, organization, batch, and
case. With storage unavailable, the open page holds the retry in memory.

The server remains authoritative for permissions, version conflicts, readiness,
the policy and provider, snapshot contents, and outcomes. There is no browser
polling, change to the HTTP contract, or new server operation.

## Verification

Cover the case route, owner permissions, readiness blockers and stale versions,
explicit confirmation, correct receipt identity, lost responses, fresh CSRF and
same-key replay, late responses, and progress refresh. Verify real PostgreSQL
publication using synthetic data. Check the final UI in a disposable browser
stack, including the post-correction path and a narrow viewport.
