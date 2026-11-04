# Proposal

## Why

[xSyncrAI-019](../../../../tasks/xSyncrAI-019.md) must make the held-out acceptance cohort real without leaking it. The cohort is planned publicly in [manifest](../../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) §7.2, §7.3, and §9–§11 (18 cases, 15 families, 3 batches, 36 CSV/PDF path runs, 5 auto-clear and 13 review, 6 action steps). Today no held-out inputs, labels, seed, or sealed record exist. Only the database denies runtime roles access to the empty `evaluation` schema (006, contract §17.4 M5), and filesystem, container, model-input, seed-custody, and freezing boundaries are unowned. 020, 042, 059, and 064 depend on this story. Backlog acceptance: *"Keep ground truth inaccessible to runtime roles; split related pricing events/scenario families to prevent development/evaluation leakage."*

## What Changes

- **Public structure, private concrete material.**
  - **Public (committed):** the held-out structure stays in the manifest. A `synthetic/heldout/` tool holds scenario-type templates that name no held-out ID and carry no value, plus a public seal commitment.
  - **Private (outside the repository):** the seed, concrete inputs, labels, and the sealed-ID-to-plan mapping.
- **Reproducible freezing.** One command generates the cohort from the public templates and a private seed, outside the repository:
  - CSV through the 017 engine and PDFs/EML through the 018 renderer;
  - a private seal record with file digests and the toolchain;
  - a public, non-revealing commitment to that record.

  Re-running with the same seed, code, and toolchain reproduces the seal. A tampered file fails verification.
- **Two private trees with access boundaries.** `runtime-inputs/` holds what a harness may submit, with opaque keys and no labels. `evaluator/` holds labels, mappings, and the seed, with owner-only permissions. Encrypted backup is the owner's responsibility. Generation refuses private roots inside the repository, a Docker build context, a Compose bind source, or `output/`.
- **Split and family checks.**
  - Families are computed as connected components before assignment and must match the plan.
  - Development and held-out must not overlap: supplier pools, near-identical names, item codes, PO, receipt, and invoice numbers, email domains, keys, and pricing events.
  - Batches must be single-split.
- **Negative access tests.**
  - Runtime database roles are denied a loaded sealed dataset in disposable PostgreSQL.
  - Running service containers cannot see a canary in the private root, and their environments name no held-out path.
  - Services never reference held-out locations or variables, and runtime inputs carry no ground truth.
- **Minimal evaluator database support.** Two insert functions in `database/` use only the existing `SELECT`/`INSERT` grants of `xs_evaluator`, with no broadening. They are exercised with disposable data in a disposable database. Real loading waits for runtime case UUIDs (064).
- **Reuse without weakening.** The 017 development catalogue, CLI, golden digests, and leakage checks stay unchanged and development-only. The 019 tool alone may call the 017 and 018 engines with private inputs from outside the repository.

## Capabilities

### New Capabilities

- `synthetic-heldout-sealing`: private held-out generation from public templates, reproducible sealing and public commitment, runtime-input and evaluator separation, split and family checks, evaluator-only database loading, and negative access evidence.

### Modified Capabilities

- `synthetic-fixture-generation`: "Development-only generation" changes so that the public catalogue, CLI, and outputs stay development-only, while the engine may be invoked by the 019 sealing tool with private inputs from outside the repository.
- `synthetic-fixture-rendering`: "Verified source and preserved 017 output" and "Rendered inventory" change so that the renderer may also render a sealed held-out source through the 019 tool. The default path stays development-only and golden-verified.

## Impact

- **New:** `synthetic/heldout/` (templates, tool, tests); `database/evaluation_store.py` and its disposable-database test; a public commitment file once the story owner seals.
- **Touched minimally:** injection points in the 017 generator (catalogue root, seed, split) and the 018 renderer (source verifier), with defaults and goldens unchanged; isolation tests extended.
- **Unchanged:** 016 rules, 017/018 public catalogues, outputs, and golden digests, service code, migrations, and HTTP releases.
- **Out of scope:**
  - adversarial or repeated families (020);
  - evaluation read APIs and publication (042);
  - running the held-out evaluation (064);
  - replay execution, reconciliation rules, and adapters.
