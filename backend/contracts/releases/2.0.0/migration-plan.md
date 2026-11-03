# Contract release 2.0.0 migration plan

Candidate release 2.0.0 follows 1.2.0. It is published for review and is **not reviewed**. Change: `clarify-intake-document-mapping` (follow-up to story xSyncrAI-008; resolves the document-mapping gap recorded by xSyncrAI-016).

## Why this is a major release

The business foundation's JSON shape is unchanged except for one schema keyword, but acceptance is narrowed. The comparator classifies `components/schemas/IntakeOccurrence` as breaking, and validator-only changes narrow `EvidenceReference` further. Every value valid under 2.0.0 is valid under 1.2.0, so receivers are unaffected. Senders and producers can have values refused that 1.2.0 accepted. `EvidenceReference` is expected in request bodies as well as responses.

Contract release 2.0.0 does **not** introduce `/api/v2`. Release versions, API path versions, application build versions, and payload `schema_version` remain distinct. All live paths stay under their existing `/api/v1`, `/internal/v1`, and health routes.

## Tightened requirements

**`IntakeOccurrence`**

- `document_ids` has exactly one distinct document UUID per admitted file, in the order of the intake payload's ordered file list, the list used for payload equality. The schema declares `uniqueItems: true`, and the model rejects duplicate IDs.
- A replay with the same authorized organization, intake scope, idempotency key, and an equal payload returns the original occurrence and the identical ordered list. A reordered file list is a changed payload and returns 409 `idempotency_conflict`.
- Same-named and byte-identical files keep distinct entries and document UUIDs.
- Admission establishes document identity and mapping only. It does not establish scanning or validation success, or permission to parse. Later quarantine or validation failure keeps the document UUID and position.
- Partial admission is outside this component's guarantee; no `IntakeOccurrence` is returned for it.

**`CsvLocation`**

- `record` is 1-based and counts the header as record 1, so the first data row is record 2. A quoted multi-line field stays in one record.
- `text_raw` is the RFC 4180-parsed field value.

**`EmlLocation` and `EvidenceReference`**

- Offsets are 0-based code points, start inclusive and end exclusive.
- Body offsets index the LF-canonical decoded body.
- Header offsets index the field's raw value exactly as the email version stores it under its normalization version, excluding the name and colon.
- `text_raw` equals the slice, and the model rejects a length different from `end - start`.

**Repeated headers**

- A name-only header location is valid only for a field that occurs once, compared case-insensitively.
- A repeated field is not cited by location, is reported explicitly as ambiguous, and is never resolved by choosing an occurrence.

## Obligations

- **Producers** emit only values that satisfy the rules above:
  - intake (022, 027) returns and replays ordered mappings, persists enough to reproduce them by a mechanism it chooses, and defines the ordered file list for staged flows;
  - adapters (024, 026) emit CSV and EML citations under these conventions and report repeated-header ambiguity.
- **Senders** of request bodies containing these components validate against 2.0.0 before sending.
- **Consumers** may rely on positional document mapping, replay stability, and exact citation slices. Schema-only consumers cannot enforce slice equality or ordering, and must not assume the 1.0.1–1.2.0 CSV examples, which cite record 1 for a data value, are semantically correct.

## Delivered users

No delivered backend, workflow, or frontend source produces, sends, or consumes `IntakeOccurrence`, `EvidenceReference`, `CsvLocation`, or `EmlLocation`. The business foundation remains planned with `paths: {}`, and no business endpoint exists. Consumer copies in the workflow and frontend only check example schemas. No data, client, or deployment migration is therefore required. The migration is limited to updating consumer copies to 2.0.0, which publication performs.

## Inherited application snapshot

The application and workflow snapshots in 2.0.0 are regenerated from the live services and are byte-identical to 1.2.0's. They include the owner registration operations of candidate 1.1.0 and the owner verification request and confirm operations of candidate 1.2.0. Neither candidate has a recorded review. Publishing 2.0.0 does not review or approve 1.1.0, 1.2.0, or their functionality.

## Rollback

Releases are immutable. If 2.0.0 is rejected in review, consumers return to 1.2.0 by explicit `CURRENT` updates in a reviewed follow-up. Later fixes need a higher release; 2.0.0 is never edited.
