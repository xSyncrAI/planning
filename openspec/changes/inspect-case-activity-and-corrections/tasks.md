## Scope and implementation
- [x] Read current product/architecture/backlog, API source/contracts and mock history flow; retain full 058 dependencies/status.
- [x] Add scoped activity/correction readers with same-case URLs, exact projections and before/after context fences.
- [x] Add explicit history views, historical rationale/operations and retained record references.
- [x] Connect the real case route, with scope disposal, safe refresh and bounded keyboard navigation.
- [x] Add API/DOM tests for precision, no-op/missing values, denial, drift, late responses, pagination and actual route wiring.
- [x] Complete full frontend check/build (339 tests) and documentation/backlog checks on the final snapshot.
- [x] Independent strict validation reported passing for 518516e with network blocked; the author's rejected command was not retried.

## Independent review gates
- [x] Independent review and fresh dependency install at 518516e; focused re-review of the follow-up is pending.
- [x] Reviewer exercised populated correction/no-op history, actors, real version drift and membership revocation in a disposable stack at 518516e; link corrections remain unverified.
- [x] Reviewer checked 1440px/390px with Chrome focus emulation at 518516e; native OS focus, Safari/devices and screen readers remain unverified.
- [ ] Merge decision; no automatic merge/archive or full 058 completion.

## Follow-up after review of 518516e
- [x] Reproduce both missing-PO history directions and replace the ambiguous Not recorded value label with No value (missing).
- [x] Add independent actor-label, same-case revision reset and multi-step correction-change return tests.
- [ ] Focused independent closure of the null-value wording and test delta before merge.

Only the null-value presentation changes in production. The shared Low focus pattern
when tabbing into content about to be replaced stays open as a separate follow-up.
