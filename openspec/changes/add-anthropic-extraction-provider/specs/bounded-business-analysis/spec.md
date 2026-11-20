# Spec Delta

## ADDED Requirements

### Requirement: Explicit Anthropic extraction mode
Real Anthropic extraction SHALL run only when explicitly selected, with server-side `ANTHROPIC_API_KEY` and an allowlisted model. OpenAI SHALL remain the default real provider and credential-free modes SHALL be unchanged. Missing or unsupported configuration SHALL fail before dispatch with sanitized diagnostics. Keys SHALL NOT enter snapshots, parser processes, results or logs. Requests SHALL use the recorded fixed settings with no tools, no SDK retries and no server-side model fallback.

#### Scenario: Missing key or unsupported model
- **WHEN** Anthropic mode is selected without a key, without a model, or with a model outside the allowlist
- **THEN** the command reports a configuration error without provider activity or a credential-free success substitution

#### Scenario: Default provider unchanged
- **WHEN** a real extraction is requested without selecting Anthropic
- **THEN** existing OpenAI, scripted and normalized behavior, settings and outputs are unchanged

#### Scenario: Fixed request settings
- **WHEN** an Anthropic extraction request is dispatched
- **THEN** it targets the first-party Messages endpoint with the configured model, the recorded effort and output cap, and no tools, beta features or fallback models

### Requirement: Anthropic receives parsed text regions only
Anthropic extraction SHALL receive the same parsed PDF text regions, field paths and prompt content as the existing OpenAI path, never the PDF bytes. Responses SHALL be accepted only through the existing span-based citation construction and proposal verification, so accepted values and citations are identical to those the OpenAI path would accept for the same response content.

#### Scenario: Same citations as the existing path
- **WHEN** an Anthropic response quotes every expected region in full for a supported P1 or P2 example
- **THEN** the resulting proposal, citations, validated fields and blockers equal those produced from the same spans through the existing path

#### Scenario: Refused, truncated or malformed output
- **WHEN** Anthropic refuses, stops at its output cap, returns other than exactly one text block, or returns output that fails the response schema
- **THEN** no partial extraction is accepted, the failure is permanent and no repair request is sent

### Requirement: Provider-specific response schema transformation
The schema sent to Anthropic SHALL be the existing wire schema with only the array item-count constraint on the field list removed, and that transformation SHALL be recorded. The existing local field-count cap SHALL still be enforced on every response. Passing documented-keyword checks SHALL NOT be reported as provider acceptance of the schema.

#### Scenario: Only the documented-unsupported keyword is removed
- **WHEN** the provider-facing schema is compared with the existing wire schema
- **THEN** the only difference is the removed item-count keyword on the field list and the existing OpenAI schema is unchanged

#### Scenario: Local cap still enforced
- **WHEN** an Anthropic response contains more fields than the local cap
- **THEN** it is rejected as invalid output with no retry

### Requirement: Estimated Anthropic input limit
Anthropic extraction SHALL compute a documented input estimate from the UTF-8 size of the prompt, payload and provider schema plus a fixed framing allowance. It SHALL refuse dispatch when the estimate exceeds the configured input limit and fail closed when reported input usage exceeds the estimate. The estimate SHALL NOT be described as a guaranteed token or spending bound.

#### Scenario: Estimate exceeds the configured limit
- **WHEN** the input estimate for a parsed document exceeds the configured input limit
- **THEN** extraction records an input-limit limitation and makes no provider request

#### Scenario: Reported usage exceeds the estimate
- **WHEN** a response reports more input tokens than the estimate or more output tokens than the output cap
- **THEN** the response is rejected as a permanent accounting failure

### Requirement: Validated Anthropic usage and closed provider records
Anthropic usage SHALL be accepted only as nonnegative integer input and output token counts. Missing, negative, boolean or otherwise malformed usage SHALL be a permanent failure without retry and SHALL be recorded as unknown usage. Every dispatched attempt SHALL leave one provider record built only from local or validated values, using a closed status vocabulary; record construction SHALL NOT replace the attempt's own failure.

#### Scenario: Malformed usage
- **WHEN** a response reports missing, negative, boolean or non-integer token counts
- **THEN** extraction fails permanently after one request, its provider record has unknown usage, and evaluation accounting keeps the full reservation

#### Scenario: Recording fails persistently
- **WHEN** no provider record can be built for dispatched attempts
- **THEN** the original provider error and its retry classification are unchanged, and each unrecorded attempt is counted as unknown usage that keeps its reservation

#### Scenario: Successful response with a degraded record
- **WHEN** the full record for a completed attempt cannot be built
- **THEN** a degraded record keeping every value replay checks is stored with unknown usage, or, if none can be stored or an earlier attempt is unrecorded, extraction fails explicitly instead of completing

#### Scenario: Unknown stop reason or provider text
- **WHEN** a response carries an unrecognized stop reason, an unexpected model name, or arbitrary text in error bodies, headers, output or usage
- **THEN** a closed local failure code is used, no fallback model is accepted, and none of that text appears in results, attempts, provider records or evaluation reports

### Requirement: Provider-attributed extraction replay
Extraction results and attempts SHALL record the actual selected provider rather than a stub label. Matching and reconciliation replay SHALL accept Anthropic-attributed PDF extraction results under the same evidence verification as OpenAI results. Replay SHALL reject results whose field methods, attempts and provider records disagree on provider, model, prompt metadata or attempt classification, or that differ from replay.

#### Scenario: Anthropic result replays
- **WHEN** matching or reconciliation receives an unmodified Anthropic-attributed extraction result for its snapshot
- **THEN** replay verification succeeds exactly as for an equivalent OpenAI-attributed result

#### Scenario: Mixed or altered attribution
- **WHEN** a supplied extraction result mixes OpenAI and Anthropic field methods or differs from replay
- **THEN** replay rejects it before matching or reconciliation proceeds

#### Scenario: Tampered attempt attribution
- **WHEN** an attempt's provider, requested or returned model, prompt version or outcome, or the provider records, are altered, with or without corrected fields
- **THEN** matching and reconciliation replay reject the result, while legitimate corrections and a single transient failure followed by a completed retry still replay

#### Scenario: Contradictory transient classification
- **WHEN** an attempt's transient outcome and its provider record's status are changed to disagree, for example server reported as connection, with or without corrected fields
- **THEN** matching and reconciliation replay reject the result, while legitimate single-retry histories, including a budget-deadline timeout, still replay

### Requirement: Evaluation scores only replayable results
The opt-in development evaluation SHALL score a completed extraction only if matching and reconciliation replay would accept its attribution; any other completed result SHALL be reported as unreplayable and SHALL NOT pass.

#### Scenario: Unreplayable completed result
- **WHEN** a completed extraction's attempts and provider records are inconsistent
- **THEN** the evaluation reports it as unreplayable and the run does not pass

### Requirement: Evaluation budget exhaustion keeps completed work
When the opt-in development evaluation cannot admit a later document within its spending ceiling, it SHALL keep the completed results and their accounting, record the remaining documents as not run without dispatching them, and report the run as not passing. If no document can be admitted, nothing SHALL be dispatched.

#### Scenario: Ceiling admits only two documents
- **WHEN** the ceiling covers the reservations of two of the three documents
- **THEN** two documents are dispatched and scored, the third is reported as not run for budget, and the report keeps the two completed results, the reserved amount and reported usage
