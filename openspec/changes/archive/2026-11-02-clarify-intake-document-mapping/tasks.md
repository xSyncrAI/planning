# Tasks

## 1. Preconditions

- [x] 1.1 Recheck that no backend, workflow, or frontend source outside `backend/src/contracts/foundation.py` and its tests produces or consumes `IntakeOccurrence`, `EvidenceReference`, `CsvLocation`, or `EmlLocation`. Also confirm the latest release is still 1.2.0 and that no other active change claims 1.3.0. Verify with a recorded search; if a producer exists, stop and reassess the version (design D1).
- [x] 1.2 Record the repository evidence for 1.2.0's review status, without approving it, and the user's decisions so far (008 stays Done; 016 stays In Progress; no publication in this pass) in `tasks/xSyncrAI-008.md`. Verify that the task record cites the evidence and leaves the 1.2.0 and version decisions open.

## 2. Contract semantics

- [x] 2.1 Add normative descriptions to `IntakeOccurrence` and `document_ids`, covering ordered one-per-accepted-file correspondence, full-acceptance scope, replay stability, distinct entries, and the persistence obligation. Also add descriptions to `CsvLocation.record` and `column`, to `EmlLocation` (body and header offsets, stored header value, repeated headers), and to `EvidenceReference.text_raw`. Declare `uniqueItems: true` on `document_ids`, where JSON Schema can express the constraint (design D2). Verify that the comparator's classification between 1.2.0 and the generated foundation is recorded in the compatibility assessment.
- [x] 2.2 Add semantic validators: distinct `IntakeOccurrence.document_ids`, and, for EML locations, a code-point length of `text_raw` equal to `end - start`. Verify with backend tests for valid and invalid values, including a 256-code-point non-ASCII `text_raw`, and confirm the exported JSON Schema is unchanged apart from descriptions.

## 3. Examples and executable checks

- [x] 3.1 Correct `csv-evidence`, `same-hash-new-occurrence`, and `no-label-leak` in `backend/contracts/examples/components.json` to `record` 2, keeping their names and declared validity. Verify that the backend tests pass and that released 1.0.0–1.2.0 example files are byte-identical to `origin/main`. The final local contract step of `make check` reports foundation drift until task 4.1.
- [x] 3.2 Add `backend/contracts/examples/intake-mapping.json` with synthetic cases:
  - multi-file submission;
  - duplicate file names;
  - byte-identical files;
  - replay returning the identical occurrence and ordered list;
  - reordered retry returning `idempotency_conflict`;
  - three invalid responses: length mismatch, duplicate IDs, and a replay with a reordered list.

  Add a `check.py` checker that evaluates each case against its submitted list. Verify that tests pass on the valid cases and fail on each invalid case.
- [x] 3.3 Add `backend/contracts/examples/citations.json` with tiny synthetic CSV and EML sources and references.
  - Valid: `INV-007` at record 2; a multi-line quoted field; a quoted comma value; a whole and a partial `Date` header value; a body span at 61–68.
  - Invalid: record 1 for a data value; a header slice mismatch; a citation of a repeated `Subject` header; a body offset/length mismatch.

  Add a `check.py` checker that parses CSV under RFC 4180, counts the header as record 1, and compares sliced or parsed text with `text_raw`. Verify with backend tests for every case.
- [x] 3.4 Require the two new example files in `check_release` only for releases 2.0.0 and later. Verify that a test checks the 1.0.0–1.2.0 copies still pass and a 2.0.0 manifest missing either file fails.
- [x] 3.5 Copy `migration-plan.md` into consumer copies in `sync_consumers`, and make the workflow consumer check require the two new example files for releases 2.0.0 and later (design D11). Verify with tests: a temporary release with a migration plan syncs and passes the consumer check, and the workflow consumer accepts 1.2.0-style and 2.0.0-style manifests while rejecting a 2.0.0 manifest without the examples.
- [x] 3.6 Write `backend/contracts/migration-plans/2.0.0.md` covering:
  - the tightened mapping and citation requirements;
  - producer and consumer obligations;
  - the absence of delivered business-component users;
  - that 2.0.0 introduces no `/api/v2`;
  - the inherited unreviewed 1.1.0 and 1.2.0 application snapshot.

  Verify that it is non-empty and linked from the guide.

## 4. Release and documentation

- [x] 4.1 As authorized on November 2, 2026, first confirm that the live application and workflow exports equal the 1.2.0 snapshots and that only contract tooling, examples, and tests differ from `origin/main` in service sources. Then publish the unreviewed candidate with `backend/.venv/bin/python scripts/contracts.py publish --version 2.0.0 --migration-plan backend/contracts/migration-plans/2.0.0.md`; publish runs `sync-consumers` itself. Verify the following, and never overwrite an existing release:
  - `scripts/contracts.py check` passes;
  - the application and workflow snapshots are byte-identical to 1.2.0;
  - the 2.0.0 foundation differs from 1.2.0 only in descriptions, `uniqueItems` on `document_ids`, and `info.version`;
  - the agentic-workflow and frontend `CURRENT` files name 2.0.0;
  - the 1.0.0–1.2.0 release bytes are unchanged.
- [x] 4.2 Update the [HTTP contract guide](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md):
  - the current release, the follow-up's status, and its version decision;
  - the ordered mapping and full-acceptance scope;
  - the CSV and EML citation rules, including that the 1.0.1–1.2.0 CSV examples are schema-valid but semantically incorrect;
  - the repeated-header rule;
  - the 022/023/027 persistence and staged-order obligations.

  Verify with the local link and anchor check.
- [x] 4.3 Run backend, workflow, and frontend `make check` or `npm run check`, plus strict OpenSpec validation, the backlog check, and `git diff --check`. Record the results and the 016 handoff in `backend/contracts/VERIFICATION.md` and `tasks/xSyncrAI-008.md`. Verify after task 4.1 that the backend and aggregate contract checks pass, that every command result is recorded, and that 016's status is unchanged (In Progress). The pre-publication run is recorded; its expected drift failures leave this task open.

## Workflow follow-up

- User review of candidate 2.0.0, then the archive workflow for this change. Review of candidates 1.1.0 and 1.2.0 stays separate.
- 016 rechecks 2.0.0 against gap B1 in its own workflow. Only the story owner's acceptance closes B1 and lets 016 rerun its gate 4.3.
- 022 and 027 implement and test mapping persistence, including a replay after restart, and define the staged ordered file list.
- Commit and push only when requested.
