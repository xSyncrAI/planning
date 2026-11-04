# Proposal

## Why

[xSyncrAI-021](../../../../tasks/xSyncrAI-021.md) needs a repeatable local command that creates two owners and organizations with synthetic intake data, and a reset that touches only the named development database. Nothing provides this today, and [the local guide](../../../../localdev/README.md#ordinary-lifecycle-and-upgrades) deliberately has no reset for a developer's ordinary project. Later demonstrations, such as [065](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-065--complete-the-local-mvp-acceptance-demonstration), need that starting point without weakening onboarding or risking a developer's data.

## What Changes

- Add a separate demo environment with its own Compose project, private folder, PostgreSQL cluster, ports, and `xsyncrai_demo` database. The ordinary environment stays as it is.
- Add `./scripts/demo.sh` with `setup`, `accounts`, `files`, `status`, `reset --confirm xsyncrai_demo`, and `down`. Setup runs a preflight of dependencies, fixtures, target, and account state, including a check that each stored hash matches its saved password. Only listed bootstrap effects may come before it.
- Create two owners through the real registration, mail, and verification API. No SQL path, flag, migration, or role change bypasses onboarding.
- Prepare per-organization input files from verified v0.1 development fixtures, with no evaluator material. These files are **prepared, not submitted**: login, batch, and upload APIs do not exist yet.
- Fail closed unless the target proves it is the demo target through a private claim, a database marker, and a cluster identifier. An absent or mismatched item refuses, and a database name or loopback address alone is never accepted. Reset can never target the ordinary `xsyncrai` database.
- Reset by replacing only `xsyncrai_demo`, after stopping and fencing every writer, with crash recovery. Refuse the reset if the demo evidence volumes hold files.

**Not delivered:** login, sessions, batches, documents, cases, submission, staging, reconciliation, or an end-to-end demonstration.

**Approved acceptance reading (O1, O2).** The backlog's "synthetic intake data" means prepared synthetic input files. No intake data is persisted, and no empty batch is created. See the [owner decisions](design.md#owner-decisions).

## Capabilities

### New Capabilities

- `demo-environment`: the dedicated demo target, its proof of identity, demo owners and prepared inputs, repeat and failure behavior, and the contained reset.

### Modified Capabilities

- `local-development-environment`: adds that the ordinary environment keeps having no reset and refuses a demo private folder. Existing requirements are unchanged.

## Impact

- **New:** `scripts/demo.sh`, `scripts/verify_demo.py`, `localdev/demo.py`, `localdev/demo_inventory.py`, `localdev/tests/test_demo.py`, and `synthetic/demo/`.
- **Changed now, in this plan:** the backlog adds 011 and 018 to 021's dependencies (O7). Acceptance text and status are unchanged.
- **Changed at implementation:** `localdev/manage.py` gains explicit demo operations, and its `prepare` refuses a demo folder. `localdev/README.md`, `synthetic/README.md`, and the root README gain documentation.
- **Unchanged:** `compose.yaml`, Dockerfiles and their ignore files, `scripts/compose.sh`, API code, migrations, roles, catalogues, goldens, held-out tooling, and the `v0.1-heldout-1` commitment.
- **Dependencies:** no new package. Docker runs the accounts part. File preparation also needs `synthetic/.venv`, as rendering already does.
