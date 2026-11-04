# Design

## Context

See proposal.md for motivation and [the spec](specs/synthetic-heldout-sealing/spec.md) for requirements. Current state:

- **Public plan.** Manifest §9, §7.2, and §7.3 are public structure. Contract §19 and `synthetic-dataset-evaluation` set the rules: component families, disjoint entities, no encoding in names, frozen before evaluation, retirement on exposure. Folder separation alone is not isolation.
- **017 generator.**
  - It is stdlib-only, with a fail-closed label builder.
  - It hard-codes the development catalogue root, seed, `split: development`, `DC\d{2}` plan IDs, and the date windows.
  - `_scan_held_out` and `test_no_held_out_entries` reject held-out IDs anywhere in `synthetic/` code and JSON.
- **018 renderer.** It verifies its source against the 017 golden. It hard-codes the DB4/DB16 overlay, the message placement and evidence spans for `E04`, `E10`, `D69`, and `F01`, and the AS04/AS05/AS12 step evidence.
- **Database grants, inspected November 3, 2026.**
  - `eval_0001/upgrade.sql` grants `USAGE` on `evaluation` and `SELECT, INSERT` on its tables to the NOLOGIN capability `xs_evaluator`.
  - The evaluator login `xs_<db>_evaluator` is a member with `INHERIT FALSE, SET TRUE`, so it must `SET ROLE xs_evaluator`.
  - No role has `UPDATE`, `DELETE`, or `TRUNCATE` on evaluation tables except the owner `xs_eval_owner`.
  - The 006 harness tests denial for app, auth, client, sync, and workflow logins and for the app/workflow migrators, but not against populated tables, and it does not exercise the evaluator login.
- **Containers.** Compose builds `api` and `admin` from a deny-all root context, `workflow` and `frontend` from their directories, and bind-mounts only `${SYNCRAI_CONFIG_DIR:-./.env.compose}` (admin) plus named volumes. No model is integrated.

## Goals / Non-Goals

**Goals:**

- Reproducible, sealed held-out cohort with genuinely new values. Nobody in development sees it.
- Layered, bounded negative evidence: repository, filesystem, containers, database, payloads.

**Non-Goals:**

- New families (020), evaluation APIs (042), running the evaluation or real label loading (064), replays, rules, adapters.
- Encryption inside the tool, and prompt-time isolation for future models (043/049).

## Decisions

All decisions were approved by the user on November 3, 2026, with the safeguards below.

### D1. Public templates, private seed, owner-run sealing

- **Templates:** `synthetic/heldout/templates.py` has one builder per manifest §9 scenario type, keyed by the scenario text without parentheticals (for example `Supplier notice`), so no H-ID appears in public code.
  - Each builder draws new business values from public ranges with the private seed: quantities, unit prices (cents), price increases, receipt compositions (partial splits), shortfalls, total discrepancies, and ordered quantities.
  - Dates come from public held-out windows (December 2026 invoices) and a seeded effective date.
  - Each builder emits a 017-schema catalogue fragment.
- **Oracle:** every expected result, code, issue, link basis, PO-line participation class, and outcome is written literally in the builder from contract §10–§13, mirroring the reviewed development scenario of the same type. Arithmetic only computes compared values and metrics from the template relations. Nothing comes from a reconciliation implementation; none exists.
- **Tests** re-derive every relation independently: pass or fail versus its inequality, variance, unsupported value, and shortfall.
- **Novelty:** no held-out case may have the same (quantities, unit prices, received quantities) signature as any development case.
- **Who runs what:** the owner runs `init` and `seal`. The agent uses disposable seeds in temporary roots and never reads the real root.

### D2. Owner-only private root and commitment

- **Root:** the default is `~/.xsyncrai/private/heldout/<version>/`, directories `0700` and files `0600`, outside the checkout. Encrypted backup is the owner's responsibility.

```
<root>/evaluator/   seed, seal.json, structured/ (017 tree), rendered/ (018 tree), sealed-ids.json, plan-map.json
<root>/runtime-inputs/<batch token>/plans/{csv,pdf}.json, <occurrence key>/<file>
```

- **Seal (`evaluator/seal.json`, private):**
  - versions (dataset, generator, renderer, held-out tool) and the toolchain fingerprint;
  - SHA-256 of the template module, the manifest file, and the 017 public catalogue;
  - counts;
  - `{relative path: [bytes, sha256]}` for every file under `runtime-inputs/` and `evaluator/` except `seed` and `seal.json`.
- **Commitment:** `HMAC-SHA256(key = HMAC-SHA256(seed, "xsyncrai/heldout/commitment/v1"), message = canonical seal.json bytes)`.
- **Public record (`synthetic/heldout/commitments/<version>.json`):** the version, tool and toolchain versions, plan counts, the algorithm name, and the commitment. It holds no seed, seed digest, path, or per-file digest.
- **`verify`:**
  1. permissions and placement;
  2. every file against the seal (changed, missing, or extra file named by relative path);
  3. the HMAC against the public commitment, which detects an edited seal, a substituted seed, or an edited commitment.
- **Retirement:** with the seed, the owner can reseal arbitrary content, but the commitment's Git history dates the sealed version. Exposure retires the version.

### D3. Narrow 017/018 reuse

- **017:**
  - `Generator(catalogue, seed=None, split="development", reserved=None, windows=None, case_pattern=r"DC\d{2}")`.
  - `reserved` lists development identities by class. `_id`, `_address`, and `_assign_names` draw the next candidate on a reserved collision. The defaults leave development behavior and bytes unchanged.
- **018:**
  - `generate(source_dir, profile=DEVELOPMENT)`, where a profile carries the source verifier, overlay (or none), message placement, evidence spans, notice message, and step evidence.
  - `Source` takes the profile's verifier and catalogue.
- **CLIs:** no public CLI gains a held-out option. Only `python -m synthetic.heldout` builds held-out profiles. Development goldens are re-verified.

### D4. Overlap and families, precisely

- **Permitted across splits:** schema and column names, check and issue vocabulary, USD, EA/BOX, P1/P2 layouts, neutral file names, header labels, and display vocabulary (descriptions, street and city words).
- **Disjoint:** supplier IDs, names, base names, remit-to addresses, and email domains; item codes; PO, receipt, invoice, and corrected numbers; source invoice record IDs; batch, occurrence, document, and render keys; Message-IDs; pricing events (supplier ID, item code).
- **Family edges**, computed from the generated concrete data:
  - invoice lines referencing, or with candidates on, the same PO line;
  - receipts on a referenced PO line;
  - equal (supplier ID, invoice number);
  - equal (supplier ID, item code) pricing events with a price change or notice;
  - a step whose inputs name several cases;
  - shared supplier base name.

  Sharing a CSV file or batch is not an edge. The components must equal the plan families, and every batch must be single-split.

### D5. Separation and leakage

- **Runtime inputs** are built from the 017 runtime CSV plans (renamed `plans/csv.json`) or the 018 supplemented plan, plus the 018 PDF-run plans.
- **Leakage scan:** the 017/018 patterns, plus held-out plan IDs (`H`, `HF`, `HB`, `HA`, `HQ`), internal IDs (`X[CFBAE]`), label words, layout names, the seed and seed ID, and `evaluator`.
- **Internal case, family, and batch IDs** are seeded permutations, so they do not reveal plan order.

### D6. Minimal evaluator database support

- **Module:** `database/evaluation_store.py` (no `synthetic` import). It provides `register_sealed_dataset` and `insert_labels` on an evaluator-login connection after `SET LOCAL ROLE xs_evaluator`, using only the existing `INSERT` grant. There is no CLI: real loading waits for 064's runtime UUID mapping.
- **Disposable test (`database/tests/test_evaluation_store.py`, Docker):** after migration it loads disposable rows as the evaluator and verifies:
  - the evaluator's privileges are exactly `SELECT` and `INSERT`;
  - the evaluator login without `SET ROLE` is denied;
  - every runtime login (with and without its capability role) and the app and workflow migrators are denied each evaluation table;
  - no app or workflow view, function, or rule depends on `evaluation`.

### D7. Bounded container and filesystem evidence

- **Static tests:**
  - Compose bind sources are only `${SYNCRAI_CONFIG_DIR:-./.env.compose}` or named volumes, never absolute or parent-relative;
  - no Dockerfile COPY or ADD of `synthetic/` or `output/`;
  - no service source names `XSYNCRAI_HELDOUT`, `.xsyncrai/private`, or `synthetic.heldout`;
  - the placement guard rejects the default config directory.
- **Docker probe (`-m containers`):**
  - It renders `docker compose config` with a canary root exported as `XSYNCRAI_HELDOUT_ROOT` and checks no mount or variable reaches any service.
  - It runs `api` and `workflow` through `docker compose run --no-deps` with a temporary config directory, and searches for the root path, the token, and the variable.
  - A control run that deliberately mounts the root must detect the token.
- **Bounds:** this covers the current images and Compose file only, not future prompt construction. Without Docker the gate stays unverified and 019 is not complete.

### D8. Scope split between 019 and 020

019 seals the manifest §9 cohort, its §7.2 steps (inputs and transcribed expectations), and the §7.3 replay rows. 020 adds repeated or adversarial families, and seals any held-out additions as a new version with this tooling after a manifest revision.

## Risks / Trade-offs

- **[Templates mirror development scenario semantics]** → Intended for a known-scenario cohort. Values and identities are new and checked for novelty.
- **[Owner environment differs from development]** → The fingerprint is recorded, and tier-2 drift is reported apart from defects.
- **[Lost seed or root]** → The owner backs it up encrypted. Otherwise retire and reseal under a new version.
- **[Container image build time and Docker availability]** → It is an explicit gate. It is never skipped silently or mocked.

## Migration Plan

- **Additive:** defaults preserve development behavior.
- **Rollback:** remove `synthetic/heldout/`, `database/evaluation_store.py`, and the injection points.

## Open Questions

None.
