## Implementation

- [x] Keep scoped analysis retry commands through a page teardown, and prune them to the verified owner scope after the next session check.
- [x] Add runtime and App-level reload tests for Start analysis and Rerun checks, including account and role changes.
- [x] Run frontend checks and verify both flows in Chrome on a disposable stack with the deterministic worker.
- [x] Independent review. Frontend checks passed, and the multi-organization limit was reproduced and documented.
