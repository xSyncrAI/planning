# Tasks

## 1. Delivered HTTP metadata and correlation

- [x] 1.1 Add explicit service-local health/demo success and handled-failure response schemas/metadata while preserving current body/status behavior and legacy diagnostic 422 responses; verify generated OpenAPI and representative 200/422/500/502/503/504 responses against focused service tests, and document the live-versus-planned error distinction.
- [x] 1.2 Add validated X-Correlation-ID handling to both APIs and forwarding through the application workflow client; verify missing/malformed/duplicate headers, handled errors and concurrent request isolation without databases or model credentials, preserving existing operation UUID/body checks and timeout behavior.
- [x] 1.3 Send transport correlation from the frontend without changing the diagnostic UI or adding retries; verify its existing success/failure/timeout tests plus header forwarding and document how to inspect the round trip in browser network tools.

## 2. Business contract foundation and examples

- [x] 2.1 Add backend-owned foundation scalar models and exportable schemas for UUID/source/opaque identities, string revisions, dates and exact decimals; test wrong JSON types, ranges, meaningful/excess precision, trailing zeros, null, signed unsupported values and uncapped derived decimals, and document canonical output versus raw evidence.
- [x] 2.2 Add CaseState, CheckObservation, evidence-location/reference and AnalysisMetadata components with explicit closed shapes; verify synthetic valid/invalid examples for stale/null/current/rejected/unchanged-failure states, incomplete checks, provenance identity and forbidden evaluation fields, and document which runtime enforcement remains downstream.
- [x] 2.3 Add the planned common error catalogue and intake/retry identity components plus semantic examples for authorized scope, same-key replay, changed-payload conflict, distinct ingestion, decision version conflict/replay precedence and durable request identity; verify examples and safe error fields, document exact scope/fingerprint equality and preserve 009/022/027/038–045 ownership boundaries.

## 3. Publication and independent consumer checks

- [x] 3.1 Add deterministic independent live exporters and component-only business OpenAPI export, then generate the first candidate release under backend/contracts with status/ownership manifest and SHA-256 digests; verify repeatable output, valid references/examples, no invented runtime paths, and no database/provider prerequisites, with documented check/release commands.
- [x] 3.2 Add conservative compatibility comparison and release-version enforcement with tests for operation removal, type/status/header changes, closed response additions, enum expansion, independent additions and unsupported comparisons; verify check mode cannot rewrite releases and document immutability/migration policy.
- [x] 3.3 Publish service-local consumer subsets/manifests for workflow and frontend and wire meaningful local checks into normal service check commands; verify independent service execution, deliberately stale/mismatched copies and aggregate manifest checks without cross-service Python imports, and document eventual sibling-checkout update steps.

## 4. Integration evidence and review handoff

- [x] 4.1 Add the 008 M2/M7/M9 alignment mapping and links in the owning HTTP guide plus concise reference links from 016's task/contract; verify every open HTTP item has a field/example mapping without changing 016 status, its decisions or owner-agreement checkboxes.
- [x] 4.2 Run both service check suites, frontend checks and the aggregate contract command; record a real browser-triggered diagnostic with correlation propagation and an unavailable-workflow error, preserving database-free host/Compose diagnostic behavior and capturing material limitations in tasks/xSyncrAI-008.md.
- [x] 4.3 Validate OpenSpec strictly, local document links, generated backlog consistency and git diff whitespace; verify 008 task/index/backlog status match actual review readiness, retain other story statuses, and report the immutable release/candidate state and remaining owner review accurately.

## Workflow follow-up

- Review the 008 release and alignment mapping before marking the story Done or archiving.
- 016's owner records agreement through its own workflow; publication is not owner sign-off.
- Archive, commit and push only when requested.
