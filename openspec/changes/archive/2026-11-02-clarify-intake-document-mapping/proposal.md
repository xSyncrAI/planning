# Proposal

## Why

Story [xSyncrAI-016](../../../../tasks/xSyncrAI-016.md) cannot translate runtime document UUIDs back to the files it submitted. Business foundation releases 1.0.1–1.2.0 define `IntakeOccurrence.document_ids` only as an array: no release states which ID belongs to which submitted file, and same-named or byte-identical files make file name and hash unusable. The same review found that the released CSV evidence examples cite the header record for a data value, and that EML header offsets are undefined. This follow-up to [xSyncrAI-008](../../../../tasks/xSyncrAI-008.md) states those semantics before intake (022, 027) and adapters (024, 026) implement them.

## What Changes

- **Ordered intake document mapping.** When intake returns an `IntakeOccurrence`, `document_ids` has exactly one distinct entry per admitted submitted file, in submitted order. Submitted order is the order of the payload's ordered file list, the same list that payload equality already uses. Admission establishes document identity and mapping only, not scan or validation success or permission to parse. Partial admission is outside the guarantee.
- **Replay stability.** A replay with the same authorized retry identity and an equal payload returns the original occurrence and the identical ordered `document_ids`. Later document processing states do not remove or reorder entries.
- **Distinct entries.** Same-named and byte-identical files remain distinct entries with distinct document IDs.
- **Persistence obligation.** Intake implementations must persist enough to reproduce the mapping. The mechanism is left to 022 and 027; no migration is assumed.
- **CSV citations.** `CsvLocation.record` is 1-based and counts the header as record 1; the first data row is record 2. `text_raw` equals the cited field value. The release corrects the examples that cite record 1 for `INV-007`.
- **EML citations.** Body and header offsets are code points, start inclusive and end exclusive. Header offsets index the exact stored value of that header field, and `text_raw` equals the cited slice.
- **Repeated headers.** A header location identified only by name is valid only when the message has exactly one field with that name. A repeated header is not cited by header location in this release; producers never select one occurrence silently.
- **Semantic checks and examples.** Planned multi-file, duplicate-filename, identical-byte, and retry mapping cases, plus CSV and EML citation cases checked against synthetic source text.
- **BREAKING: candidate release 2.0.0 with a migration plan.** `document_ids` gains `uniqueItems`, and semantic validators reject duplicate document IDs and EML `text_raw` whose length differs from `end - start`. That narrowing is incompatible for senders and producers (design compatibility assessment). No delivered business-component producer or consumer exists. Release 2.0.0 introduces no `/api/v2`. It carries the unreviewed 1.1.0 and 1.2.0 application snapshot unchanged and does not approve it. Published releases 1.0.0–1.2.0 are not modified.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `business-api-contracts`: adds requirements for ordered intake document mapping, its replay stability, distinct entries and persistence, CSV record numbering, EML citation offsets, and repeated-header handling.

## Impact

- **Contract sources:** `backend/src/contracts/foundation.py` (component descriptions and semantic validators), `backend/src/contracts/check.py` (mapping and citation checks), `backend/contracts/examples/` (corrected and new examples), and the backend contract tests.
- **Release:** new `backend/contracts/releases/2.0.0/` with its migration plan and consumer copies under `agentic-workflow/` and `frontend/`, plus the `CURRENT` pointers. The application and workflow snapshots must stay identical to 1.2.0. Publication tooling gains consumer sync of the migration plan and the workflow consumer's 2.0.0 example requirement (design D11).
- **Documentation:** the [HTTP contract guide](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md), [contract verification](../../../../backend/contracts/VERIFICATION.md), and the task record of xSyncrAI-008.
- **Downstream:** 022 and 027 implement and persist the mapping. 024 and 026 produce conformant CSV and EML citations. 016 rechecks and accepts the release; 016 stays In Progress until then.
- **Not changed:** intake endpoints, migrations, services, and existing releases.
