## Why

A recorded invoice correction can make analyses stale across its batch. The case
page exposes that state, and the application API already supports queueing a
fresh analysis for one invoice.

## What changes

Let an owner explicitly queue checks again from an eligible case page. Show
readiness before confirmation, distinguish a queued request from a new result,
and let the owner replay the same request after an uncertain response.

## Impact

An incremental 058 frontend change over the existing 038 API. A rerun uses the
server's analysis policy and may use its configured AI service. Scoped decisions
and full 040/041 acceptance remain separate work.
