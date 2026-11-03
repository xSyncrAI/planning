# Design

## Context

Business foundation components are planned, not implemented: `paths` is empty, and the only Python definitions are in `backend/src/contracts/foundation.py`. No backend, workflow, or frontend source produces or consumes `IntakeOccurrence`, `EvidenceReference`, `CsvLocation`, or `EmlLocation` outside that file and its examples. Releases 1.0.0–1.2.0 are immutable. `backend/contracts/CURRENT` is 1.2.0, which is still a candidate awaiting review (task 011). The business-foundation files of 1.0.1, 1.1.0, and 1.2.0 differ only in `info.version`.

Observed facts that shape the approach:

- `IntakeOccurrence` is `{occurrence_id, document_ids: list[ApplicationId]}`, with one single-ID example. Payload equality is already defined over an *ordered* file list (archived 008 design D8; HTTP guide).
- The 005 data model counts the CSV header as record 1 (`app.source_rows.record_number`) and defines EML body offsets as code points on the LF-canonical body. `app.email_versions` stores one raw value per known header (`sender_raw`, `date_raw`, `message_id_raw`, `recipient_raw`, `subject_raw`) with a `normalization_version`. `app.documents` keeps a per-document `state` (staged, quarantined, validated, failed, finalized) and has no position column.
- The comparator (`backend/src/contracts/compatibility.py`) ignores `title`, `description`, `examples`, `example`, and `info.version`. Any other change inside a component, including `x-` keys, `uniqueItems`, or a new property, is classified breaking. A top-level key change is also breaking. `enforce_version` therefore accepts a documentation-only release at any higher version, including a patch.
- `scripts/contracts.py check` checks only the CURRENT release and compares it with the live `export_foundation()`. Changing a model description or validator makes the check fail until a new release is published.

## Goals / Non-Goals

**Goals:**

- State the approved document-mapping, CSV, and EML citation semantics as normative contract text with executable synthetic examples.
- Publish them as a new immutable release with an honestly chosen version, with no wire shape change.
- Give 016 a released guarantee it can recheck and accept.

**Non-Goals:**

- Intake or upload endpoints, staging, finalization, persistence, migrations, and adapters (022, 023, 024, 026, 027).
- Partial-acceptance behavior, and a header occurrence index.
- Changing earlier releases, the comparator's rules, or 016's fixture rules.

## Decisions

### D1. Release 2.0.0, a major with a migration plan

On November 2, 2026 the user chose 2.0.0 after the compatibility assessment below, and authorized publishing it as an unreviewed candidate. JSON shape alone does not establish compatibility. A patch, 1.2.1, is rejected regardless of tooling: these are normative rules, not documentation. A minor, 1.3.0 (the earlier proposal), is rejected because the narrowing is incompatible for senders and producers, and the comparator classifies the `IntakeOccurrence` change as breaking. The migration plan required by `enforce_version` is preserved in the release as `migration-plan.md`. Contract release 2.0.0 introduces no `/api/v2`; release, API path, application build, and payload `schema_version` versions are distinct.

### D2. Encode constraints accurately where JSON Schema supports them

Representation follows accuracy, not the comparator.

- **JSON Schema:** `document_ids` declares `uniqueItems: true`, since distinctness is expressible. This is a schema change to `IntakeOccurrence`.
- **Pydantic model validators:** constraints JSON Schema cannot express are enforced here, without schema keywords: an EML `text_raw` whose code-point length equals `end - start`. The validator repeats the distinctness check so Python callers get the same error.
- **Descriptions, the maintained spec, and the HTTP guide:** carry the normative text that cannot be checked at component level, such as ordering, replay identity, admission scope, the CSV record base, the stored header value, and repeated headers.
- **Executable example checks:** semantic citation checks against synthetic sources live in `check.py` examples (D9).

No `x-` keys are added: they would carry no machine-checked meaning beyond the descriptions.

### D3. Submitted order is the payload-equality list

The ordered file list over which payload equality is computed already exists in the contract, so it defines submitted order. No new concept is introduced. A staged flow, such as client staging plus finalization or a staged owner upload, must define that ordered list in 022 or 027, because payload equality needs it anyway. Alternative rejected: staging-call arrival order, which is nondeterministic for parallel uploads.

### D4. Scope: a fully admitted intake

Successful intake admission records each listed file as a document of the occurrence. It establishes document identity and the ordered mapping, and nothing more: no scan or validation success, and no permission to parse. Later quarantine or validation failure keeps the document's UUID and position. Partial admission is explicitly outside this component's guarantee: no `IntakeOccurrence` may be returned for it, and the owning intake story plus a later release decide what happens instead.

### D5. Persistence obligation without a mechanism

Implementations must reproduce the ordered mapping on replay. 022 and 027 choose how, for example a position on each document, an ordered list on the occurrence, or derivation from a persisted canonical payload. The absence of a position column is not taken as proof that a migration is required. The verification obligation is passed to them: a replay after restart returns the identical list.

### D6. CSV record base and cited text

`record` is the 1-based physical record number, with the header as record 1; a quoted multi-line field stays in one record. `text_raw` is the RFC 4180-parsed field value, without trimming. Applying RFC 4180 unescaping is an explicit design choice that matches the 016 cell examples.

The three working examples that cite `record` 1 for `INV-007` (`csv-evidence`, `same-hash-new-occurrence`, `no-label-leak`) change to `record` 2 for 2.0.0. Their copies in 1.0.1–1.2.0 stay unchanged. The guide records that those copies are schema-valid but semantically incorrect.

### D7. EML offsets and the stored header value

Offsets are 0-based code points, start inclusive and end exclusive.

- **Body:** offsets index the LF-canonical decoded body.
- **Header:** offsets index the header field's raw value exactly as the email version persists it under its recorded `normalization_version`, excluding the field name and colon. How that value is stored, including any unfolding, is the adapter's documented choice (024). The citation stays reproducible because it indexes the stored value, not the original bytes.

In both cases `text_raw` equals the slice. A whole-value header citation is `[0, length)`.

### D8. Repeated headers: no silent selection

Name-only identification is valid only for a field that occurs once, with names compared case-insensitively as in RFC 5322. Adding an occurrence index would add a property to the closed `EmlLocation`, which is a breaking wire change, so it is deferred to a later release with its own review. Until then a producer omits the header citation and reports the ambiguity. The 005 storage already keeps a single value per known header.

### D9. Executable verification

Two new example files are added:

- `examples/intake-mapping.json`: submitted file lists with names and synthetic digests, plus original and replay responses. Cases cover multi-file, duplicate file name, identical bytes, replay with an identical list, reordered retry conflict, a length mismatch, duplicate IDs, and a reordered replay list. The last three are invalid.
- `examples/citations.json`: tiny synthetic CSV and EML sources with references. Valid cases cover `INV-007` at record 2, a quoted multi-line field, a quoted comma value, a whole and a partial header value, and a body span. Invalid cases cover record 1 for a data value, a header slice mismatch, a repeated-header citation, and an offset/length mismatch. A repeated header is classified explicitly as `repeated_header_ambiguous`, not as a generic mismatch.

`check.py` resolves each location against its synthetic source and compares `text_raw`, and evaluates the mapping cases. The files are required only for releases 2.0.0 and later, so older releases still pass `check_release`. The independent workflow consumer requires them on the same boundary. Backend tests cover the checker functions and fail on each invalid case.

### D10. Publication sequence

Model description, schema, and validator changes cause foundation drift against CURRENT 1.2.0. Until a release is published, `scripts/contracts.py check` and the backend's local contract check therefore fail with a foundation drift error. That failure is the publication gate, not a defect to suppress. Publication is a separate, authorized step. The publish step must confirm that the application and workflow snapshots are byte-identical to 1.2.0's. The release is published as a candidate; review is separate.

### D11. Publication tooling for a release with a migration plan

No earlier release carried a migration plan or extra example files, so two consumer paths had never run. A temporary-tree reproduction showed both:

- `sync_consumers` copied manifest artifacts but not `migration-plan.md`, while the consumer manifest kept `migration_plan_sha256`. The aggregate check then fails with `FileNotFoundError` on each consumer copy.
- The workflow consumer check requires its artifact set to equal exactly five files, so it would reject a release with the new examples.

The fix copies the plan with the consumer subset, so the existing hash check verifies it. It also makes the workflow consumer require the new example files for releases 2.0.0 and later. Neither change alters a snapshot, an export, or a compatibility rule.

### D12. Inherited application snapshot

Publication regenerates the application and workflow snapshots from the live services. They must be byte-identical to 1.2.0's. 2.0.0 therefore carries the application operations of candidate 1.1.0 (owner registration) and candidate 1.2.0 (owner verification request and confirm) unchanged. Publishing 2.0.0 does not review or approve 1.1.0, 1.2.0, or their functionality; those reviews stay separate.

## Compatibility assessment (implementation, November 2, 2026)

Compared against business foundation 1.2.0 (identical to 1.0.1 and 1.1.0 apart from `info.version`).

| Change | Kind | Effect on receivers of these values | Effect on senders and producers |
| --- | --- | --- | --- |
| `IntakeOccurrence.document_ids` declares `uniqueItems: true` | JSON Schema constraint | Every 2.0.0-valid value is 1.2.0-valid | Duplicate IDs, accepted before, are refused |
| `IntakeOccurrence` model rejects duplicate IDs | Semantic validator, same rule | As above | As above |
| `EvidenceReference` with an EML location requires the `text_raw` code-point length to equal `end - start` | Semantic validator; JSON shape unchanged | Every 2.0.0-valid value is 1.2.0-valid | Mismatched spans, accepted before, are refused |
| Ordered, replay-stable mapping; admission scope; stored header value; repeated headers | Normative text and executable examples | New guarantees that receivers may rely on | New obligations on intake and adapters |
| CSV record base: header is record 1 | Normative text; examples corrected | — | Contradicts the 1.0.1–1.2.0 examples, which cite record 1 for a data value; agrees with 005 storage |
| Descriptions on four components | Documentation | None | None |

**Tooling result.** The comparator reports `breaking: [components/schemas/IntakeOccurrence]` and no additive paths; a test records this. Under `enforce_version`, a breaking result requires a new major and a migration plan, so `publish --version 1.3.0` would be refused. Publish was not run.

**Usage.** No delivered source produces, sends, or consumes these components (task 1.1); the foundation is planned with `paths: {}`. The consumer copies only check example schemas.

**Assessment.** This is not a documentation patch, and the unchanged JSON shape for `EvidenceReference` does not make its validator change compatible. The narrowing is safe for receivers. It is incompatible for any sender or producer, and `EvidenceReference` is expected in request bodies, such as reviewer decision evidence, as well as in responses. A minor release is defensible only on the ground that no such party exists yet. The repository tooling does not accept that ground without a policy or tooling change, which is outside this change. A major release, 2.0.0 with a migration plan stating that no delivered producer or consumer exists, satisfies both the policy text and the tooling. The release major is distinct from API path versions (HTTP guide). **Decision:** the user chose 2.0.0 on November 2, 2026 (D1).

## Risks / Trade-offs

- **Undetected semantic drift.** The comparator does not see validator-only semantics, so classification relies on review (D1 and the assessment below).
- **Older examples remain misleading.** Immutable 1.0.1–1.2.0 copies keep `record` 1. Mitigation: the guide and verification notes flag them, and CURRENT moves to 2.0.0.
- **1.1.0 and 1.2.0 are unreviewed.** 2.0.0 inherits their candidate application snapshot unchanged (D12). A later rejection of that functionality would need another release.
- **Schema-only consumers** cannot enforce distinctness or slice equality (D2).
- **Staged intake order** must still be defined by 022 and 027 (D3). Until then, those flows cannot claim conformance.

## Open Questions

None open. Resolved on November 2, 2026, by the user:

- 008 stays Done, with this change tracked as a follow-up, and 016 stays In Progress.
- The version is 2.0.0 (D1).
- 2.0.0 is published as an unreviewed candidate that carries the unreviewed 1.1.0 and 1.2.0 application snapshot without approving it (D12).
