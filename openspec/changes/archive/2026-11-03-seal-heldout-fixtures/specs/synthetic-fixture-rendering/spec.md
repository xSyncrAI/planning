# Spec Delta

## MODIFIED Requirements

### Requirement: Verified source and preserved 017 output
Rendering SHALL read only 017 development output that verifies against the committed 017 golden digests, or, through the 019 sealing tool, a held-out source verified by its private seal. `render-dataset.json` SHALL record the verified source's split, and rendering SHALL refuse a source whose split differs from its profile. It SHALL refuse unverified or modified input, SHALL NOT modify 017 files or goldens, and SHALL write to its own output tree.

#### Scenario: Edited 017 output
- **WHEN** one 017 output file differs from its golden digest
- **THEN** rendering stops, names the file, and writes nothing

#### Scenario: 017 bytes unchanged
- **WHEN** rendering completes
- **THEN** 017 `verify` still passes and no committed 017 file has changed

#### Scenario: Held-out source through the default command
- **WHEN** the public render command is pointed at held-out material
- **THEN** it refuses, because held-out sources are accepted only through the 019 sealing tool

### Requirement: Rendered inventory
Development rendering SHALL produce exactly the documents that 017 sources declare: 18 invoice PDFs (15 real-provider, 3 controlled), the DC04 notice and AS04 email as EML, DC69's supporting PDF, and FC01's TXT file. The public command SHALL produce no held-out material; held-out documents are rendered only into the private root by the 019 tool.

#### Scenario: Inventory count
- **WHEN** the development fixtures are rendered
- **THEN** each 017 render source is rendered, and the counts are 18 invoice PDFs, 2 distinct EML messages (each ingested in the CSV and PDF runs), 1 supporting PDF, and 1 TXT file
