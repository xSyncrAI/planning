# Tasks

## 1. Start and input contract

- [x] 1.1 Set xSyncrAI-016 to In Progress in the backlog JSON, regenerated backlog Markdown, `tasks/xSyncrAI-016.md`, and the task index; verify with `python3 scripts/render_backlog.py --check` that only 016 changed.
- [x] 1.2 Create `docs/product/xSyncrAI-Fixture-Contract-v0.1.md` with scope, fixture assumptions, declared limitations, and exact field tables (column, level, logical type, scale, domain, required-for-clearance, structural, blank meaning) for invoice, supplier, PO, and receipt records; verify every field and rule in the inputs spec appears once and Mike-dependent physical values are marked as open dependencies, not guessed.
- [x] 1.3 Add CSV layout, canonical lexical, value-classification, identity/occurrence, PDF P1/P2, and EML sections with worked examples (two-line invoice, conflicting header, repeated line number, malformed and negative values, trailing zeros, missing tax); verify each inputs-spec scenario maps to an example and TXT is recorded as open item O1.
- [x] 1.4 Add the provenance section (raw vs normalized text, CSV record numbering, PDF coordinates, EML LF normalization and offsets, value-only targets, absent targets) with one example per source type; verify examples are internally consistent.

## 2. Expectations contract

- [x] 2.1 Add the check catalogue and dependency table (scope, prerequisites, result when unknown, independence, issue category), result and execution-state definitions, and the required-field gate; verify every check in the expectations spec has exactly one row and no unsupported condition is used as a result value.
- [x] 2.2 Add rounding and discrepancy-metric rules with fixtures F1–F5, zero line amount, and exact-price boundary; verify each expected amount by exact decimal recomputation recorded in the document.
- [x] 2.3 Add receipt eligibility, shared-receipt coverage, cumulative PO ceiling, confirmed/potential demand order, candidate completeness, and scoped uncertainty with the agreed numeric examples; verify each example's result follows the four-step evaluation order.
- [x] 2.4 Add duplicate candidate and uncertainty-scope rules, detection versus disposition, per-case decisions, rejection requirements and demand effects, resolution applicability, correction/link confirmation, outcomes, and the processing/freshness/outcome table aligned with architecture §7; verify the outcome table covers pending, failed, stale, unchanged-rerun, and rejection rows.
- [x] 2.5 Add fixture-only assumptions (B03 mandatory, B04 and amendment authority deferred from v0.1, A1 review procedure, A3 reviewer authority) and required citation targets; verify each assumption is labeled as fixture-only and linked to its owning product decision or story.

## 3. Inventory and evaluation plan

- [x] 3.1 Create `docs/product/xSyncrAI-Fixture-Manifest-v0.1.md` enumerating every development invoice case, file control, action step, and assertion with family, batch, path, layout, scope assumptions, and expected initial outcome; verify counts per category reconcile with the design planning counts or explain differences.
- [x] 3.2 Add the held-out plan by scenario type, family, batch, path, layout, expected initial outcome, and action steps with actor, evidence type, expected version, and expected state, without held-out values, inputs, or answer labels; verify 18 cases, 15 families, 3 batches, and the 5/13 split after batch-interaction review.
- [x] 3.3 Add the family/split rules, safety-rule coverage map (development-only versus held-out), service-owned mechanisms with owning stories, metric keys, issue categories, path reporting and denominators, provenance scoring, and isolation/independence rules; verify every critical safety rule has an assertion and no service mechanism is claimed as fixture-covered.

## 4. Alignment and reconciliation

- [x] 4.1 Review M1–M9 with the owners of 005/006/008/019/022/027, R1 with 040, and O1/O3 with 024; record each outcome or remaining blocker in the task file and update the contract only within agreed decisions, verifying no value owned by another story is stated as settled without a recorded agreement.
  - [x] 4.1.1 Record storage alignment for M1–M9, R1, O1, and O3 against delivered 005/006 in contract §17.4, separating storage support, interface decisions, and runtime enforcement; verify each row cites tables, constraints, or recorded evidence.
  - [x] 4.1.2 Apply the story owner's October 29 decisions (design D13–D14). These cover capacities, `out_of_range`, grouping, provenance identity, batch-wide staleness with per-stage labels for every affected case (manifest §7.3), fixture-only A3, and fixture-only TXT. Verify existing fixtures against the capacities and that no external owner agreement is claimed.
  - [x] 4.1.3 Agree the remaining items with 008 (contract §17.5): the HTTP representation of a stale case's current outcome, API enum and field names, decimal strings, identifier/UUID exchange, and the intake retry contract with 022/027. The backlog dependency on 008 stays in place. Outcome (November 2, 2026): the story owner accepted the delivered 008 business foundation 1.0.1 after a cross-check of its schemas, examples, and semantic validators (contract §17.6, design D15). This is the 016 owner's acceptance, not another owner's agreement. NUL exclusion, value comparison of canonical decimals, UUID mapping, and the retry conventions are reconciled. Reopened the same day: no delivered contract guarantees how `IntakeOccurrence.document_ids` corresponds to submitted files (contract §17.6, gap B1). Closed on November 2, 2026: the story owner accepted the reviewed 008 release 2.0.0 (commit `7ce65d1`). Its ordered, replay-stable `document_ids` close B1, and its CSV record and EML offset conventions match contract §9 (§17.6). This acceptance does not approve inherited registration or verification functionality, or claim that runtime intake, persistence, or retries are implemented. Runtime enforcement stays with the owning stories.
- [x] 4.2 Update `docs/product/xSyncrAI-MVP1-Business-Scenarios.md` so its proposed conventions, section D, and B08/B11/C13 notes link to the contract without duplicating it; verify links resolve and the draft still states its example role.
- [x] 4.3 Run `openspec validate define-synthetic-fixture-contract --strict`, local link checks for changed documents, `git diff --check`, and `python3 scripts/render_backlog.py --check`; record results in `tasks/xSyncrAI-016.md` and move status to In Review only if every alignment dependency required for acceptance is agreed, otherwise keep In Progress or Blocked with the blocker recorded.

## Workflow follow-up

- Story owner reviews the contract and manifest against the backlog acceptance criteria before any Done status.
- Archive only after review and alignment, using the xSyncrAI archive workflow.
- Commit and push only when requested.
