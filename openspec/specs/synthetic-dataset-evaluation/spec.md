# synthetic-dataset-evaluation Specification

## Purpose

Define how synthetic fixtures are inventoried, grouped into development and held-out splits, measured, reported, and kept isolated from runtime access and tuning.

## Requirements

### Requirement: Family-based split assignment
Fixtures connected by shared evidence, reference context, duplicate candidacy, pricing event, action sequence, CSV/PDF variant pairing, or near-identical supplier sets SHALL form one family. Connected components SHALL be computed before split assignment and SHALL NOT be divided to meet a target ratio.

#### Scenario: Related pricing scenarios
- **WHEN** a price mismatch and its supplier-notice variant share one pricing event
- **THEN** both belong to one family in the same split

#### Scenario: Paired variants
- **WHEN** a canonical invoice has CSV and PDF variants
- **THEN** both variants are in the same split

### Requirement: Split-disjoint entities and batches
Development and held-out splits SHALL use disjoint supplier pools and non-overlapping PO, receipt, and invoice numbers. Each batch SHALL contain families from one split only. Identifiers, filenames, and content SHALL NOT encode scenario, family, split, or expected result.

#### Scenario: Leaking filename
- **WHEN** a fixture input would be named after its scenario or expected exception
- **THEN** it receives an opaque name and the mapping exists only in labels

### Requirement: Batch-scoped expected labels
Expected labels SHALL be defined for a declared batch composition. Fixtures whose uncertainty can block other cases SHALL be placed so unintended cross-case blocking does not change other fixtures' expected results.

#### Scenario: Unknown supplier isolation
- **WHEN** an ambiguous-supplier case would make coverage uncertain for its whole batch
- **THEN** it is placed in its own batch or the other cases' labels reflect the blocking

### Requirement: Exact manifest before sign-off
Before contract sign-off, a manifest SHALL list every invoice case, file-level control, action step, and contract assertion with family, batch, path, layout, and expected initial outcome where applicable. Assertions attached to existing cases SHALL NOT be counted as additional invoice cases.

#### Scenario: Count reconciliation
- **WHEN** the manifest is reviewed
- **THEN** invoice cases, file controls, action steps, and assertions are counted separately and reconcile with planning targets or explain differences

### Requirement: Development contract suite
The development split SHALL contain one instance of each business scenario type plus boundary, structural, and control fixtures for rounding, precision, zero-tolerance limits, coverage, repeated mappings, candidate completeness, duplicate uncertainty, required fields, and unchanged reruns. These are behavioral tests.

#### Scenario: Development-only safety rule
- **WHEN** a safety rule such as potential-demand bounding is exercised only in development
- **THEN** the coverage map records it as development-only without claiming independent held-out coverage

### Requirement: Held-out acceptance cohort
The held-out split SHALL be a small synthetic acceptance cohort of known scenario types with new entities and values. Its planning target is 18 invoice cases in 15 dependent families across 3 batches, 5 expected auto-clear and 13 expected review. It SHALL NOT claim unseen-scenario, unseen-layout, or production generalization.

#### Scenario: Reporting the cohort
- **WHEN** held-out results are reported
- **THEN** the report states case, family, and batch counts and does not describe the 18 cases as independent observations

### Requirement: Action sequences
Each action step SHALL declare actor, evidence references, expected input and snapshot version, and expected resulting state for every case it affects, by stage. Sequences in one batch SHALL be independent, identified replays, each from a declared initial accepted state. Held-out SHALL include fresh sequences for correction or link confirmation followed by rerun, duplicate rejection followed by rerun and explicit retained-case resolution, and resolution of one issue while another remains open.

#### Scenario: Post-action results
- **WHEN** an action sequence is evaluated
- **THEN** initial outcomes and each step's result are reported separately and reruns are not counted as new cases

#### Scenario: Replay execution counting
- **WHEN** a sequence is replayed from its declared initial accepted state
- **THEN** its setup analyses and step reruns are reported as executions separate from the planned case/path runs

#### Scenario: Affected case not yet rerun
- **WHEN** a step changes batch context and a later step runs before an affected case's own rerun is accepted
- **THEN** that case is evaluated against its stale-stage expectation, not its post-rerun outcome

### Requirement: Injected recovery suite
The injected extraction-error fixture SHALL be labeled as an injected recovery test, reported in a separate recovery/control suite, and excluded from real-provider extraction-accuracy metrics.

#### Scenario: Injected PO misread
- **WHEN** a controlled extractor returns `PO-1O45` for a document showing `PO-1045`
- **THEN** correction and rerun are tested and the result is not counted as model extraction accuracy

### Requirement: Safety-rule coverage map
Every critical safety rule SHALL map to at least one verification assertion, marked as development-only or also held-out. Mechanisms owned by service tests SHALL be listed with their owning stories and SHALL NOT be claimed as covered by fixtures.

#### Scenario: Service-owned mechanism
- **WHEN** the map lists stale-result rejection or label-access isolation
- **THEN** it references the owning story and does not claim fixture coverage or implementation

### Requirement: Scoped metric keys
Metrics SHALL be keyed by scope: invoice-level checks with a null line ID, invoice-line checks, shared PO-line checks keyed by evaluation execution, path, snapshot, PO-line key, and check type, and case-level exceptions and outcomes keyed by stage. Per-case requests SHALL reference shared PO-line results without multiplying them.

#### Scenario: One shared shortage
- **WHEN** two cases participate in one PO-line shortfall
- **THEN** the shortage is counted once and each case shows its participation

### Requirement: Issue categories in metrics
Business exceptions, input/structure issues, and unsupported inputs SHALL be counted separately so structural or unsupported conditions do not affect business-exception precision and recall.

#### Scenario: Repeated mapping in metrics
- **WHEN** a case has a repeated PO-line mapping
- **THEN** it is counted as an unsupported-structure issue, not a quantity exception

### Requirement: Path reporting and denominators
CSV and PDF paths SHALL each be reported against ground truth, with paired agreement reported separately and not treated as accuracy. Extraction failures, processing errors, and abstentions SHALL remain in end-to-end denominators. Unsupported-input controls SHALL be reported separately.

#### Scenario: PDF extraction failure
- **WHEN** a held-out PDF fails extraction
- **THEN** it remains in the PDF-path denominator as a failure

#### Scenario: Unsafe auto-clear rates
- **WHEN** no case is auto-cleared
- **THEN** the unsafe auto-clear rate is reported as undefined, alongside unsafe cases over ground-truth review-required cases

### Requirement: Provenance scoring
Extraction evaluation SHALL report value correctness, supported source linkage, localization availability, and localization accuracy separately. Supported linkage SHALL require the cited source text to support the value or claim; document or page identity alone SHALL NOT count. Intersection over union of at least 0.5 SHALL be a provisional secondary diagnostic used only when the path produces field-level boxes. Missing required provenance SHALL be a traceability gap.

#### Scenario: Location without supporting text
- **WHEN** a citation names the correct page but its cited text does not contain the claimed value
- **THEN** source linkage is not supported, regardless of localization

#### Scenario: Provider without boxes
- **WHEN** a provider returns values without bounding boxes
- **THEN** localization is reported as unavailable, not correct, and no boxes are fabricated

### Requirement: Runtime label isolation
Services and models SHALL NOT access labels, expected values, expected candidate sets, expected provenance, family or split metadata, manifests, or generator seeds. Runtime SHALL receive operational inputs and metadata such as document identities, file locations, and snapshot composition and SHALL derive its own provenance.

#### Scenario: Candidate labels withheld
- **WHEN** runtime matching computes candidates
- **THEN** it uses only snapshot evidence and never reads expected candidate sets

### Requirement: Evaluation independence
Held-out fixtures, values, labels, seeds, and evaluation settings SHALL be frozen before the evaluation run and kept out of development and tuning. Folder separation alone SHALL NOT be treated as isolation. If held-out data informs debugging or tuning, that use SHALL be recorded, the cohort retired to development, and a fresh version used for the next independent evaluation.

#### Scenario: Held-out used for debugging
- **WHEN** a developer inspects held-out outputs to fix a defect
- **THEN** the cohort is recorded as compromised and moved to development

#### Scenario: Public acceptance plan
- **WHEN** the repository documents the held-out plan
- **THEN** it includes scenario types, structure, and aggregate counts but not held-out values, inputs, or answer labels
