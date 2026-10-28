# workflow-demo-execution Specification

## Purpose

Prove the workflow service executes a bounded sample graph through HTTP and a one-shot worker, returning correlated, versioned results without model credentials or durable job claims.

## Requirements

### Requirement: Validated versioned demo input
The demo SHALL accept a JSON request with required `schema_version` equal to `1.0`, a UUID `request_id`, and a string `message` of 1–1000 characters containing non-whitespace content. Unsupported versions, invalid types/values, missing required fields, and unknown fields SHALL be rejected before graph execution.

#### Scenario: Valid request
- **WHEN** a request supplies version `1.0`, a valid UUID, and a nonblank message within the length limit
- **THEN** the demo executes using those validated inputs

#### Scenario: Invalid request
- **WHEN** a request contains an unsupported version, malformed UUID, missing field, unknown field, non-string message, blank message, or message longer than 1000 characters
- **THEN** HTTP returns 422 without executing the graph

### Requirement: Bounded graph execution
Valid demo requests SHALL execute the sample graph's `normalize_message` and `build_result` steps in order. The output SHALL collapse leading, trailing, and repeated message whitespace into single spaces while preserving the words. Execution SHALL require no external tools, model calls, business writes, or credentials.

#### Scenario: Normalize sample text
- **WHEN** a valid request contains the message `  Hello   xSyncrAI  `
- **THEN** the executed graph produces `Hello xSyncrAI` and reports the completed steps in their execution order

#### Scenario: Repeat without persistence
- **WHEN** the same valid input is submitted again, including the same request ID
- **THEN** a fresh execution produces the same demo content without claiming deduplication, stored history, or an idempotency guarantee

### Requirement: Completed synchronous HTTP result
POST `/internal/v1/demo-runs` SHALL return HTTP 200 only after successful execution and result validation. The result SHALL contain `schema_version: "1.0"`, the original request ID, `workflow_version: "demo-v1"`, `status: "completed"`, `demo: true`, `normalized_message`, and ordered `steps`. It SHALL NOT represent reconciliation, approval, payment, or queued work.

#### Scenario: Successful correlated result
- **WHEN** the graph finishes successfully
- **THEN** the response matches the result contract, preserves the request ID, and lists `normalize_message` followed by `build_result`

### Requirement: Execution failure is not success
A valid request whose graph execution or result validation fails SHALL NOT return a completed result. HTTP SHALL return 500 with a generic `demo_execution_failed` error code and the request ID, without exposing stack traces or echoed input. Completed-step claims SHALL NOT be fabricated for failed execution.

#### Scenario: Graph failure
- **WHEN** a graph node fails during a test-controlled execution
- **THEN** the API returns the generic correlated failure and no successful result

#### Scenario: Invalid graph result
- **WHEN** execution produces data that does not satisfy the declared result contract
- **THEN** the API treats it as a failure rather than returning HTTP 200

### Requirement: One-shot worker entry point
The documented worker command SHALL accept one request JSON object on standard input, validate it with the same contract, execute the same graph, write one result JSON object to standard output, and exit 0 on success. Invalid input or execution failure SHALL exit nonzero, report a generic error on standard error, and emit no successful result. It SHALL NOT require a running HTTP server or imply a persistent worker queue.

#### Scenario: Worker success
- **WHEN** the worker receives the same valid request as the HTTP endpoint
- **THEN** it exits 0 and returns the same schema-valid result content, including the original request ID and ordered steps

#### Scenario: Worker failure
- **WHEN** the worker receives malformed JSON, an invalid request, or encounters an execution failure
- **THEN** it exits nonzero without a completed result on standard output, without a stack trace or echoed input in its error output
