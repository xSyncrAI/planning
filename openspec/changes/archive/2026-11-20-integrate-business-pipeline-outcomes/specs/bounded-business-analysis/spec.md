## ADDED Requirements

### Requirement: Integrated business execution
Supported application business requests SHALL execute source-aware extraction, exact-first matching, deterministic reconciliation and grounded explanation against their frozen evidence. Skeleton, scripted observations and verification peers SHALL NOT substitute for these stages or establish accepted reconciliation outcomes.

#### Scenario: Supported owner input
- **WHEN** a supported owner CSV invoice and reference snapshot is durably executed
- **THEN** the result contains real computed checks and grounded explanations from the delivered business stages, preserving exact decimals, unknowns and uncertainty

#### Scenario: Unsupported business mapping
- **WHEN** an envelope contains unsupported versions, PDF evidence or an unmappable source structure
- **THEN** execution fails explicitly without dropping evidence, switching to skeleton execution or emitting a fabricated business result

### Requirement: Faithful application pipeline identities
Pipeline mapping SHALL preserve document occurrences, source rows, stable case/line identities, corrections, confirmed links and complete frozen invoice/reference membership. Batch checks SHALL use the same complete context for every target case, including rejection state. Mapping SHALL reject ambiguous identity or missing lineage rather than infer authority.

#### Scenario: Repeated printed line numbers
- **WHEN** two source rows print the same line number
- **THEN** both retain distinct application line identities and the structural blocker survives extraction, matching, checks and final mapping

#### Scenario: Shared finding in separate jobs
- **WHEN** separate target requests evaluate two 40-unit invoices against 50 received units in the same snapshot and policy
- **THEN** both outputs identify one consistent shared 30-unit shortfall and its participants without allocating receipts or multiplying exposure

#### Scenario: Correction and confirmation lineage
- **WHEN** the snapshot supplies an effective correction or confirmed relationship
- **THEN** its authority and exact target survive mapping separately from original source text, while stale, conflicting or foreign authority is rejected

### Requirement: Integrated final result semantics
Final business results SHALL retain the complete required check inventory, execution/result/category, applicability, tolerance, exact comparisons, blockers, shared participants and resolvable provenance. Explanations SHALL retain canonical claims, readable sentences and source/check references. Final validation SHALL reject altered facts, omitted required checks and unsupported claims before completion.

#### Scenario: Genuine references with altered facts
- **WHEN** a result changes a comparison or sentence but keeps valid evidence identifiers
- **THEN** semantic validation rejects completion rather than treating reference membership as proof of the claim

#### Scenario: Required check removed
- **WHEN** a pipeline projection omits a required receipt, duplicate, prerequisite or arithmetic check
- **THEN** final validation rejects the incomplete result even when every remaining check passes

### Requirement: Integrated execution versions and limits
Integrated execution SHALL record actual schema, mapping, graph, pack, rule, renderer, model and prompt versions, with explicit absence for unused providers. All stages and replay validation SHALL share one 180-second deadline and six-provider-attempt budget per execution. Resource overflow SHALL fail explicitly without truncation or context splitting.

#### Scenario: Credential-free execution
- **WHEN** the configured CSV/EML pipeline uses deterministic extraction, matching and explanation
- **THEN** it makes zero provider calls, records null model/prompt versions and retains actual deterministic stage/renderer versions

#### Scenario: Replay consumes remaining time
- **WHEN** evidence replay or final explanation validation exhausts the shared execution deadline
- **THEN** execution fails without a completed result and no nested stage starts a new deadline or call budget

#### Scenario: Presentation fallback
- **WHEN** a supported explanation provider adapter fails in verification while time remains
- **THEN** complete deterministic explanation preserves the same check facts and clearance basis, records the warning and actual attempt metadata, and does not trigger a durable retry
