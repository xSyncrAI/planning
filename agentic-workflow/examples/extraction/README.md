# Standalone extraction snapshots

These are synthetic local inputs, not production authorization attestations.
The workflow does not scan/admit files, retrieve tenant evidence, write application
state or authorize clearance. A trusted future application producer owns those
checks; supplied correction authority references are checked for scope and lineage,
not authenticated against an account database by this local command.

From `agentic-workflow/`:

```sh
.venv/bin/python -m src.extraction_worker < examples/extraction/normalized-request.json
```

One bounded JSON object contains `schema_version: extraction-v1`, immutable
`identity`, `invoice_document_id`, optional `invoice_group`, documents and
corrections. Every document includes organization/snapshot/occurrence/document
identities, SHA-256, profile and content. PDF content is base64; other content is
UTF-8 text. Limits: 16 MiB JSON, 16 documents, 10,000,000 decoded aggregate bytes,
one invoice per invocation, at most one PDF, and 1,000 CSV source rows/document.
Paths, URLs and expected fields/provenance are not request fields.

CSV/EML `records` carry technical `source_record_id`, record number, group,
raw fields, typed values, classifications, findings, exact references and
normalization version. The consumer independently verifies the supplied normalized
interpretation against the bytes. CSV headers must exactly match fixture v0.1;
record numbering counts the header as record 1. Repeated invoice headers remain
separate source occurrences: field paths are `records.<source-record-uuid>.<field>`.
Header conflicts block their affected values without choosing a winning row.
EML retains all raw headers, canonical body and Unicode code-point spans. Email
statements are supporting evidence, not authorization or substitute invoice fields.

Missing numeric values remain unknown. This command validates field/structure
quality; full arithmetic and reconciliation belong to story 048. Every result has
`production_eligible: false`, including results without extraction blockers.

See the [service guide](../../README.md#source-aware-extraction-046) for scripted PDF and live invocation commands.

PDF paths use `header.<field>` and `lines.<technical-row-ordinal>.<field>`;
printed line numbers remain extracted values, never inferred from the ordinal.
Source regions are parsed from actual labels/table anchors without expected targets.
P1/P2 support one unrotated text-only page and at most five lines. Citations quote
the full value fragments and are independently checked for field/line support.
Bounding boxes are optional parser diagnostics; exact page/text support is required.

Corrections target an exact output path and carry correction/actor/authority
identity, organization/case/input revision, replacement raw value and a zoned
timestamp. Replacements use the same deterministic field validation. Original
values, findings and citations stay in `original`/`original_findings`; effective
values identify their correction separately. Unknown/stale/conflicting targets
fail rather than silently overwriting evidence. Correction persistence is story 037.

For Linux parser verification, build the image using the [service wrapper instructions](../../README.md#source-aware-extraction-046), then run
from the repository root:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,src=$PWD/agentic-workflow/src,dst=/app/src,readonly" --mount "type=bind,src=$PWD/agentic-workflow/examples,dst=/app/examples,readonly" --mount "type=bind,src=$PWD/agentic-workflow/tests,dst=/app/tests,readonly" xsyncrai-extraction-046:local python -m tests.extraction.linux_probe
```

CLI success emits one completed JSON result; review blockers are a successful
processing result, while malformed input returns status 2 and processing/config
failure returns status 1 with sanitized stderr and no completed stdout. No prompt,
provider error body, secret or traceback is included in public diagnostics.

`evaluation-labels.json` is scoring data and is never supplied to the extraction
command or model. Example generation is test tooling requiring the checkout's
synthetic renderer, not a runtime dependency. The wrapper forwards explicit
OpenAI settings through the parent environment; the PDF parser subprocess scrubs it.
