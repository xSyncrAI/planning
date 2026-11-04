# Spec Delta

## MODIFIED Requirements

### Requirement: Development-only generation
The generator's public catalogue, command line, and outputs SHALL cover only development fixtures (DC01–DC69, DB1–DB20) and SHALL NOT contain held-out recipes, values, labels, seeds, or sealed-ID mappings. The CLI SHALL offer no held-out option. Only the 019 sealing tool MAY invoke the engine, with private inputs from outside the repository.

#### Scenario: Held-out request
- **WHEN** a user looks for a way to generate the held-out plan H01–H18 through the generator
- **THEN** the generator has no catalogue entry, option, or seed for it, and held-out generation remains with the xSyncrAI-019 sealing tool

#### Scenario: Engine reuse keeps development outputs
- **WHEN** the 019 tool invokes the engine with private inputs
- **THEN** the development catalogue, CLI defaults, outputs, and golden digests are unchanged, and the held-out guard still rejects held-out IDs in the public catalogue
