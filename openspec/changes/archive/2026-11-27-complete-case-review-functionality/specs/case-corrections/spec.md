## ADDED Requirements

### Requirement: Bounded owner link target discovery
Current owners SHALL discover typed supplier, PO, PO-line, receipt and email targets from eligible evidence already included in the case's finalized batch. Reads SHALL bind organization, case version, revision, batch context, relation, optional stable line and search. Pages SHALL be bounded with deterministic continuation and safe identifying values. Reads SHALL create no relationships or source-content authority.

#### Scenario: Another organization's target
- **WHEN** a discovery request or cursor refers to a foreign organization, case or target
- **THEN** it is denied without foreign metadata and cannot be rebound to another collection

#### Scenario: Later upload or unsafe document
- **WHEN** evidence is outside finalized included membership, excluded, quarantined or currently unusable
- **THEN** it is not offered as an eligible target and discovery grants no bypass of validation or content retrieval policy

### Requirement: Proven relationship choices and citations
Discovery SHALL distinguish target identity from source references and provide server-derived ambiguity/compatibility or confirmation-block reasons plus bounded eligible citation choices. Confirmation eligibility SHALL follow the existing correction policy and remain advisory until commit. Citations SHALL identify the selected target's eligible source document and location without fabricating quoted text or accepting workflow advice as authority.

#### Scenario: PO-line without consistent parent
- **WHEN** a selected line target conflicts with the confirmed PO or item relationship
- **THEN** the choice cannot be presented as confirmed or confirmation-ready and the existing mutation still revalidates all constraints

#### Scenario: Citation and target mismatch
- **WHEN** a proposed citation cannot prove eligible evidence for the selected target
- **THEN** it is not offered as a valid choice and submission cannot derive authority from its mere presence in a different case view

### Requirement: Discovery drift and additive contracts
Target and citation continuations SHALL reject changed version/context, mismatched search/relation/line and invalid or duplicate parameters. Required dependency failure SHALL remain explicit unavailability. The API SHALL publish additive bounded schemas and executable success/error examples without weakening existing correction commands, role isolation or field-source relevance.

#### Scenario: Correction while selecting a target
- **WHEN** another command advances case or shared batch context before the next discovery page
- **THEN** continuation fails explicitly and the owner must refresh selection; no old page silently supplies current eligibility

#### Scenario: Historical target metadata
- **WHEN** a previously linked target is no longer usable under current validation authority
- **THEN** retained history can remain inspectable under its existing policy while fresh discovery and mutation refuse to treat it as newly eligible
