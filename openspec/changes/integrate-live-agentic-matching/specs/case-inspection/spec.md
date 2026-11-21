# Spec Delta

## ADDED Requirements

### Requirement: Read-only matching assistance inspection
Authorized case inspection SHALL expose bounded recommendations or abstention, evidence-grounded rationale, explicit uncertainty, authorized source links and actual model participation. It SHALL distinguish deterministic/not-needed, live suggestion, live abstention, unavailable, failed and fallback states. Suggestions SHALL be labeled unconfirmed hypotheses and SHALL NOT offer confirmation or change business state in this slice.

#### Scenario: Persisted live suggestion
- **WHEN** an owner returns after durable completion
- **THEN** existing case inspection displays the retained suggestion, rationale, model attribution and usable citations while unresolved identity remains review-required

#### Scenario: Refusal or outage
- **WHEN** matching failed or was unavailable
- **THEN** inspection displays the sanitized actual reason and deterministic fallback without labeling it successful live assistance

### Requirement: Recommendation freshness and access
Recommendation reads SHALL preserve current versus historical analysis identity and existing organization authorization. Source links SHALL reuse guarded evidence/provenance access. Responses SHALL exclude raw prompts, private reasoning, tool transcripts, credentials and private paths. Queue/Overview business counts SHALL continue to use authoritative outcomes rather than model confidence.

#### Scenario: Corrected evidence
- **WHEN** a correction makes an earlier suggestion stale
- **THEN** inspection labels the suggestion historical and cannot present it as a current confirmed relationship

#### Scenario: Foreign or revoked access
- **WHEN** a foreign reader requests the recommendation or source authority is revoked
- **THEN** organization metadata remains protected and source retrieval fails safely under existing access rules
