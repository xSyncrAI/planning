## Implementation

- [x] Wire owner-only readiness, confirmation, enqueue receipt, and progress refresh.
- [x] Retain the same case command and key for explicit retry after an uncertain response.
- [x] Run frontend checks and exercise case publication and replay with disposable PostgreSQL.
- [x] Independently run the current-source browser flow on disposable synthetic services: final runtime `8076176b…` verified lost committed response → reload → identical command/key replay → real worker acceptance, with peer still stale. This supersedes the outstanding integrated rerun gate, not the historical code review at ddb21b7. See [independent evidence](../../../../tasks/evidence/xSyncrAI-058/functional-independent-review.md).
