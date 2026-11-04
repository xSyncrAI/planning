# Spec Delta

## MODIFIED Requirements

### Requirement: Development-only generation
The generator's public catalogues, command line, and outputs SHALL cover only development fixtures: DC01–DC69 and DB1–DB20 in v0.1, and DC70–DC99 and DB21–DB28 in v0.2. They SHALL NOT contain held-out recipes, values, labels, seeds, or sealed-ID mappings. The CLI SHALL offer no held-out option. Only the 019 sealing tool MAY invoke the engine with private inputs from outside the repository.

#### Scenario: Held-out request
- **WHEN** a user looks for a way to generate the held-out plan H01–H18 through the generator
- **THEN** the generator has no catalogue entry, option, or seed for it, and held-out generation remains with the xSyncrAI-019 sealing tool

#### Scenario: Engine reuse keeps development outputs
- **WHEN** the 019 tool invokes the engine with private inputs
- **THEN** the development catalogue, CLI defaults, outputs, and golden digests are unchanged, and the held-out guard still rejects held-out IDs in the public catalogue

#### Scenario: Injection points default off
- **WHEN** the generator runs without naming a dataset
- **THEN** the v0.2 options are inactive, and v0.1 output matches its golden digests byte for byte

### Requirement: Generation command line
`generate` SHALL write the selected dataset to an empty or new output directory, defaulting to its version folder under the Git-ignored `output/synthetic/`, and SHALL refuse a non-empty directory. `verify` SHALL compare an output directory with that dataset's golden digests without writing. `describe` SHALL print counts and version metadata without labels. `--dataset` SHALL accept only `v0.1`, the default, and `v0.2`. Every run SHALL record the dataset version, generator version, catalogue digest, and seed identifier in `dataset.json`.

#### Scenario: Non-empty target
- **WHEN** `generate` targets a directory that already contains files
- **THEN** it exits non-zero without writing

#### Scenario: Verification mismatch
- **WHEN** a generated file is edited and `verify` runs
- **THEN** it exits non-zero and names the changed file

#### Scenario: Unknown dataset
- **WHEN** `--dataset` names any other value, including a held-out version
- **THEN** the command exits non-zero without writing
