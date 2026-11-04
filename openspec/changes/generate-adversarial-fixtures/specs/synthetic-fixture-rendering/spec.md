# Spec Delta

## MODIFIED Requirements

### Requirement: Verified source and preserved 017 output
Rendering SHALL read only development output that verifies against the committed golden digests of its dataset version, or, through the 019 sealing tool, a held-out source verified by its private seal. `render-dataset.json` SHALL record the verified source's dataset version and split, and rendering SHALL refuse a source whose split differs from its profile. It SHALL refuse unverified or modified input, SHALL NOT modify 017 files or goldens, and SHALL write to its own output tree.

#### Scenario: Edited 017 output
- **WHEN** one 017 output file differs from its golden digest
- **THEN** rendering stops, names the file, and writes nothing

#### Scenario: 017 bytes unchanged
- **WHEN** rendering completes
- **THEN** 017 `verify` still passes and no committed 017 file has changed

#### Scenario: Held-out source through the default command
- **WHEN** the public render command is pointed at held-out material
- **THEN** it refuses, because held-out sources are accepted only through the 019 sealing tool

#### Scenario: Source from another dataset version
- **WHEN** a v0.2 source is rendered under the v0.1 selection, or a v0.1 source under v0.2
- **THEN** rendering refuses it, because it does not verify against the selected golden digests

### Requirement: Rendered inventory
Development rendering SHALL produce exactly the documents that the selected dataset's sources declare. For v0.1 that is 18 invoice PDFs (15 real-provider, 3 controlled), the DC04 notice and AS04 email as EML, DC69's supporting PDF, and FC01's TXT file. For v0.2 that is 10 real-provider invoice PDFs, 9 EML messages, and FC02's TXT file. The public command SHALL produce no held-out material; held-out documents are rendered only into the private root by the 019 tool.

#### Scenario: Inventory count
- **WHEN** the v0.1 development fixtures are rendered
- **THEN** each 017 render source is rendered, and the counts are 18 invoice PDFs, 2 distinct EML messages (each ingested in the CSV and PDF runs), 1 supporting PDF, and 1 TXT file

#### Scenario: v0.2 inventory count
- **WHEN** the v0.2 development fixtures are rendered
- **THEN** the counts are 10 invoice PDFs, 9 distinct EML messages, no supporting PDF, and 1 TXT file, each EML message of a two-path batch is ingested in both runs, and the TXT control is ingested in the CSV run only

#### Scenario: Several messages for one batch
- **WHEN** one batch or case has several email messages
- **THEN** each pending citation resolves to the span of its named message, and no citation falls back to another message
