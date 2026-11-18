# Tasks

## 1. Extraction snapshot and normalized evidence

- [x] 1.1 Add separate versioned extraction request/result, full invoice header/line, finding, citation and correction types; verify closed schemas reject labels, unsupported fields, duplicate technical IDs and mismatched request/revision output while existing business contracts pass unchanged.
- [x] 1.2 Implement bounded stdin snapshot decoding, identity/hash/membership checks and deterministic normalized CSV/EML consumer validation; verify altered bytes, wrong grouping, conflicting typed values, repeated headers, multiline CSV and Unicode EML spans against offline fixtures and normalization golden examples.
- [x] 1.3 Document snapshot trust, shape/size limits and normalized input examples beside the workflow examples; verify examples independently validate and do not contain expected outcomes or claim production authorization.

## 2. Bounded PDF text and reference support

- [x] 2.1 Add locked pdfplumber dependency and credential-free bounded parser subprocess with Linux reference enforcement; verify parser timeout, memory/output caps, termination/reaping and absent inherited secrets using subprocess tests and Linux/Compose evidence.
- [x] 2.2 Implement P1/P2 page/text/region extraction and supported-shape detection without fixture targets or metadata selection; verify classic/variant, missing fields and one/five lines, plus explicit image-only, multipage, rotated, six-line and unknown-layout failures without truncation.
- [x] 2.3 Implement exact value-text/region resolution, optional value boxes and field/line support validation; verify invented references, actual text from the wrong field/line, formatted amounts and multiline addresses through adversarial citation tests; document parser/version and platform limitations with the PDF example.

## 3. Field validation and correction lineage

- [x] 3.1 Implement complete fixture-v0.1 header/line type, domain, capacity, precision and required-field validation; verify missing/uncertain values, redundant zeros, malformed values, overlapping findings, unsupported currency/unit and absent tax with exact decimals and retained raw text.
- [x] 3.2 Preserve source-line occurrences, conflicting headers and repeated printed line numbers, and emit explicit field/structure blockers; verify valid sibling fields survive, rows are not renumbered/merged and every extraction result keeps production eligibility false; document the distinction from 048 reconciliation.
- [x] 3.3 Consume immutable scoped correction records and preserve original/effective lineage; verify current valid correction, invalid replacement, missing authority, stale/wrong-case revision, duplicate correction targets and unrelated blockers; document the trusted harness boundary and 037 persistence handoff.

## 4. OpenAI adapter and local configuration

- [x] 4.1 Add pinned official async SDK and explicit extraction settings/root .env resolution with process precedence; verify missing key/model, secret redaction, no openai.env fallback and no key propagation to parser/other services through offline tests; update credential-free configuration examples and setup documentation.
- [x] 4.2 Implement versioned Responses structured-output extraction with no tools, store=false and SDK retries disabled; verify valid response, refusal, incomplete/truncated output, malformed schema and prompt-injection evidence using mocked transport; document the supported configurable-model contract and token ceilings.
- [x] 4.3 Integrate adapter with the existing single budget owner, model-compatible input/output accounting and sanitized attempt metadata; verify one transient retry, permanent auth/quota/schema/reference errors, fitting/non-fitting Retry-After, cancellation, remaining deadline and actual-versus-absent model versions without network calls.

## 5. Runnable extraction graph and live verification harness

- [x] 5.1 Wire the compiled extraction stages and separate one-shot command with normalized and scripted modes; verify PDF and CSV/EML examples, successful review blockers versus processing failures, nonzero sanitized errors/no completed stdout, and unchanged diagnostic/skeleton commands; publish exact runnable instructions and trust limitations.
- [x] 5.2 Add opt-in synthetic-development evaluation and separate post-execution scoring, conservative cost reservation and stop-before-dispatch behavior; verify offline simulated usage, retry reservation, unknown usage, insufficient budget and no labels in runtime prompts; document required model, dated pricing and monetary-ceiling run settings.
- [x] 5.3 Record the user-selected model and evaluation spending ceiling before live dispatch, verify current model/API/token/pricing compatibility, and run the bounded three-document P1/P2/five-line-with-missing-field set; deliver a report with named quality denominators, no invented missing fields or accepted unsupported citations, correct blockers, model/prompt/parser versions, latency, attempts, usage and estimated cost. Report failures and pending live verification honestly if configuration is unavailable; no held-out or production claim.

## 6. Integration verification and delivery evidence

- [x] 6.1 Run workflow `make check POETRY=.venv/bin/poetry`, unchanged diagnostic/business sample invocations and root `backend/.venv/bin/python scripts/contracts.py check`; verify original contracts and credential-free behavior alongside extraction tests, with Linux parser evidence and live report limitations explicitly recorded.
- [x] 6.2 Update the concise 046 task/index/backlog status consistently from actual evidence, run `python3 scripts/render_backlog.py --check`, strict OpenSpec validation, local artifact link checks and `git diff --check`; verify only authorized story tracking changes and no secret-bearing files are tracked.

## Workflow follow-up

- Review the implementation and live evaluation evidence before claiming 046 acceptance; preserve the unresolved prerequisite-review statuses.
- Sync and archive only when explicitly requested through the appropriate project workflow.
