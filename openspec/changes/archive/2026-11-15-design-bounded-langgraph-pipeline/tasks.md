# Tasks

These tasks deliver the documentation/design spike xSyncrAI-043. Runtime implementation and tests belong to the downstream stories listed in design.md.

## 1. Publish the node and analysis contract

- [x] 1.1 Create `docs/architecture/xSyncrAI-Bounded-Workflow-Design.md` from the reviewed design, defining immutable input, stage state, node ownership and terminal/review branches; verify a credential-free sample can be traced through every node without relying on unimplemented endpoints.
- [x] 1.2 Document check scopes, participant identities, source citations, derived lineage and correction origins in that design; verify mappings to existing foundation components and fixture sections 9–14, including the shared 30-unit shortfall example and missing-prerequisite versus incomplete-check distinction.
- [x] 1.3 Add links from the architecture workflow section and workflow README to the maintained design, preserving the diagnostic exception; verify local links resolve and the documentation makes no runtime completion claim.

## 2. Publish provider and recovery policy

- [x] 2.1 Document the three restricted provider operations, untrusted-evidence boundary, model/prompt metadata and credential-free stub interface; verify the allowed capabilities contain no approval, payment, unrestricted retrieval or evaluation access.
- [x] 2.2 Document approved budgets and proposed jitter/job-delay defaults, single retry owner, deadline enforcement and failure matrix; verify a tabular walkthrough covers invalid output, transient retries, a blocked seventh call, fallback, deadline exhaustion and a blocked fourth durable execution with the aggregate 18-call ceiling.
- [x] 2.3 Document the downstream ownership and verification matrix for 044–050 and dispatch/import stories 038/039; verify each deferred behavior has an owner and that 043 requires no runtime code or contract release changes.

## 3. Verify design delivery and reconcile tracking

- [x] 3.1 Review the complete design against every clause of 043 acceptance and existing analysis-persistence/business-api-contracts requirements; record the walkthrough evidence and any remaining limitations in the task record, without claiming downstream runtime conformance.
- [x] 3.2 Run strict OpenSpec validation, backlog rendering/check, local-link checks and `git diff --check`; record results, update only 043 status consistently in backlog/task/index according to actual delivery and review state, and verify no downstream story was marked complete.

## Workflow follow-up

- Request design review after apply; sync/archive only when separately authorized.
- Plan or apply 044 separately using the reviewed contract. No graph implementation starts as part of 043.
