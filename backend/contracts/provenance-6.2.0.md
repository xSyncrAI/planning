# Intake inspection examples — candidate 6.2.0

The live OpenAPI snapshots own paths and response schemas. Both scoped GET routes
require an owner session with current owner/reviewer/viewer read membership.

An audit page has `availability: "available"`, `reason: null`, `items` and
`next_cursor`. Each item identifies its immutable event, server time, actor kind,
applicable owner/session/service identity, event type, HTTP correlation and known
batch/occurrence/document/processing context. For example, a
`normalization_succeeded` service event includes allowlisted document ID,
record/finding counts and its typed normalization/claim lineage. It contains no
raw source text or credentials.

A provenance item for CSV quantity `40.0001` retains `text_raw: "40.0001"`,
`location_kind: "csv"`, its 1-based `record_number`, `column_name: "quantity"`,
reference/normalization/source-row identities, `method: "deterministic_adapter"`,
`method_version: "1"` and `uncertainty: {"status": "not_applicable"}`. This is an
exact citation, not a usable quantity or probability of correctness. Linked
normalization/source context retains the excess-precision finding.

For a long citation, fragments share the provenance `id` and include
`fragment_start`, `fragment_end`, `text_raw_length`, `text_normalized_length` and
`complete`. Concatenate each representation in cursor order; raw and normalized
lengths can differ. Offsets count Unicode code points, with exclusive ends.
Never concatenate different provenance IDs. Continue using `next_cursor` until
it is null. Limits are 1–100 (default 50); serialized pages are at most 1 MiB.

An unavailable document returns:

```json
{"availability":"unavailable","reason":null,"items":[],"next_cursor":null}
```

A validated PDF waiting for later extraction returns `availability: "deferred"`
and `reason: "extraction_deferred"` with no invented fields. Failed mappings use
`availability: "failed"` with safe `invalid_mapping`; unfinished normalization
uses `pending`. Required historical adoption that is incomplete returns 503.

Errors use the existing `error` envelope with code, correlation UUID and details:
401 `unauthenticated`, 403 `forbidden`, indistinguishable foreign/missing 404
`not_found`, 422 `validation_error` for malformed/wrong-scope cursors or invalid
limits, and 503 `dependency_unavailable`. Every page and error is no-store.
