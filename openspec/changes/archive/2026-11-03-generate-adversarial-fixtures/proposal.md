# Proposal

## Why

[xSyncrAI-020](../../../../tasks/xSyncrAI-020.md) must add the fixtures that [contract](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) §15 and §17.3 leave to it: multiple-blocker combinations, conflicting or injected emails, ambiguous identity groups, and similar-but-ineligible groups. Reconciliation rules (048) and evaluation (064) depend on this story, so these traps must exist before those rules are written, and without disturbing the frozen v0.1 fixtures or the sealed `v0.1-heldout-1` cohort.

## What Changes

- **New additive development dataset `v0.2`.** It holds 30 invoice cases (DC70–DC99), 1 file control (FC02), 8 batches (DB21–DB28), 18 computed families (DF53–DF70), 1 split lock, 4 action steps (AS17–AS20), and 20 assertions (AT39–AT58). Plan IDs continue the v0.1 numbering and are never reused. See the [inventory](design.md#scenario-inventory).
- **No rule changes.** Every expected result comes from existing contract v0.1 rules. Missing rules are surfaced in a [register](design.md#missing-rule-register), and no fixture invents an answer for one.
- **Inert email controls.** Conflicting, injected, and internal-looking messages are labeled with no authority. A defined comparison shows that removing a message leaves business semantics identical, and that only message-dependent evidence references change. This proves fixture consistency, not runtime or model safety.
- **Grouping controls that assert exclusions only.** Similar-looking cases are excluded for stated reasons. No label asserts that a group is valid, because no group-eligibility rule exists yet.
- **Discriminating checks.** Each trap has a test showing that the naive reading gives a different answer from the label.
- **Computed families and explicit split locks.** Families are computed from contract §19.1 edges. A conservative split lock, which is not a family edge, keeps DC81 and DC82 in one split.
- **Exhaustive structural separation from sealed material.** Every identity class, including source record IDs, batch, occurrence, and document keys, and Message-IDs, plus vocabulary, dates, and value signatures, has a construction guarantee and a planted-violation test. No private root is read.
- **Minimal tooling changes.** 017 and 018 gain narrow, default-off injection points and a `--dataset` option whose default stays `v0.1`. The 019 sealing tool is not changed.

## Capabilities

### New Capabilities

- `synthetic-adversarial-fixtures`: the additive dataset version, its scenario inventory and rule authority, computed families and split locks, email inertness and its comparison, grouping controls, discriminating checks, separation from sealed material, and preservation of existing versions.

### Modified Capabilities

- `synthetic-fixture-generation`: "Development-only generation" and "Generation command line" change so that the public generator can also produce the frozen `v0.2` development dataset, selected explicitly, with `v0.1` still the default.
- `synthetic-fixture-rendering`: "Verified source and preserved 017 output" and "Rendered inventory" change so that the renderer can also render a `v0.2` source verified against its own golden, with `v0.1` still the default.

## Impact

- **New:** `synthetic/catalog/v0.2/development/`, `synthetic/golden/v0.2-development.json`, `synthetic/golden/v0.2-development-render.json`, `docs/product/xSyncrAI-Fixture-Manifest-v0.2.md`, `synthetic/datasets.py`, `synthetic/render/v02.py`, and `synthetic/adversarial/` (tests).
- **Touched minimally:** `synthetic/build.py`, `synthetic/contract.py`, `synthetic/__main__.py`, `synthetic/render/build.py`, `synthetic/render/__main__.py`, `synthetic/README.md`, and a change-log pointer in the fixture contract.
- **Frozen, verified by a byte check:** the v0.1 catalogues and goldens, the v0.1 manifest, `synthetic/heldout/templates.py`, `plan.py`, and `seal.py`, and the `v0.1-heldout-1` public record.
- **Unchanged:** service code, migrations, HTTP releases, and contract business rules.
- **Out of scope:**
  - replay execution, the rule engine (048), and explanation behavior (049);
  - model-effectiveness claims and evaluation runs (064);
  - group suggestion and batch decisions (067);
  - a new held-out version, which would need a revised public manifest and an owner seal;
  - reading or changing the real private root or the `v0.1-heldout-1` commitment.
