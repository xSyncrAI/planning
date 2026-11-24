## MODIFIED Requirements

### Requirement: Explicit unsupported and deferred layouts
Validated TXT SHALL return terminal `unsupported_layout`. Validated PDF SHALL receive isolated, credential-free structural preparation for supported P1/P2 invoices, distinct from completed field extraction. Unsupported PDFs SHALL retain explicit limitations. Neither disposition SHALL change security validation, remove evidence or prevent supported siblings from normalizing.

#### Scenario: Mixed intake
- **WHEN** an admitted occurrence contains valid supplier CSV, TXT and a supported PDF that pass security checks
- **THEN** CSV normalizes, TXT reports unsupported layout and PDF reports structure prepared with semantic extraction pending, preserving original identities and security states

#### Scenario: Unsupported PDF structure
- **WHEN** a PDF is scanned, rotated, image-bearing, multipage, outside P1/P2 layouts or exceeds five invoice lines
- **THEN** preparation reports an explicit unsupported limitation without model calls, partial usable output or silent truncation

## ADDED Requirements

### Requirement: Reproducible PDF structural preparation
Preparation SHALL persist document/hash identity, parser version, exact text regions, page locations, technical invoice/line anchors and a fingerprint atomically under a valid claim. It SHALL use validated bytes and enforced parser limits without credentials or network. Technical anchors SHALL NOT assert validated business values or create cases.

#### Scenario: Restart after preparation
- **WHEN** preparation is retried against the same admitted document, bytes and parser version
- **THEN** it reuses the published anchors and fingerprint without creating duplicate source identities or cases

#### Scenario: Parser exceeds deadline or evidence changes
- **WHEN** the parser exceeds its limit or current evidence no longer matches validated identity
- **THEN** preparation publishes no usable partial result, stops and reaps the parser and exposes a safe failure

#### Scenario: Finalization before preparation completes
- **WHEN** an owner freezes security-validated included PDF membership before structural preparation finishes
- **THEN** finalization retains its existing security-based meaning while analysis readiness remains blocked until supported preparation completes
