# Design

## Context

See [proposal](proposal.md) for motivation and scope. The implementation currently has local, closed CSV-only contracts in `agentic-workflow/src/contracts/business.py`, a `BusinessRunner` that always dispatches a stub extraction operation, and CSV hash/cell checking in `business_evidence.py`. Its metadata fixes model/prompt to null and its context accepts no corrections. Extending those types in place would break the deliberately narrow 044 sample and blur demonstration versus real extraction.

The maintained [bounded design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md) and [fixture contract](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) govern provenance, domains and budgets. Backend `structured_evidence.py` and `normalization_parser.py` establish normalized values, classifications and EML spans; they are inspected contracts, not workflow imports. Backend content retrieval uses owner sessions, not a workflow credential. Existing application admission/normalization remain separate from this local extraction demonstration.

## Goals / Non-Goals

**Goals:** A reusable extraction/validation component with a separately versioned local request/result and one-shot command; full invoice field coverage; verifiable PDF interpretation; normalized evidence reuse; immutable correction consumption; offline failure verification and a small explicit real-provider evaluation.

**Non-Goals:** No owner-session impersonation, arbitrary HTTP/file retrieval, new application APIs or database writes. A supplied local snapshot is a trusted demonstration input, not proof of current tenant authorization. No new matching, reconciliation or explanation logic. A successful extraction result never establishes production eligibility; no changes to the released HTTP foundation are needed here.

## Decisions

### 1. Separate extraction contracts and command, reusable graph stages

Add workflow-owned extraction request/result types and a separate `python -m src.extraction_worker` command. Build a small compiled extraction graph reusing the existing budget owner: resolve snapshot, extract fields, validate/correct, validate result. Keep the existing diagnostic and `src.business_worker` contracts/examples working unchanged. Later business adapters can consume the new extraction result rather than forcing complete invoices through the one-row skeleton.

The new local schema records request/case/organization identity, input/context revision, actual parser/normalizer/model/prompt versions, documents, source records, invoice header and source-line occurrences, findings and correction lineage. Use fixture names such as `invoice_total`, not the sample's `total`; a future explicit adapter can translate them. Arrays preserve duplicate/conflicting occurrences; technical row identity is separate from the printed `line_number`. Fields carry raw text, typed value or null, status/findings, source references and effective-value origin. Missing fields have no invented raw text or references.

Alternative considered: widening all skeleton types immediately. Rejected because it would require changing stub matching/check interfaces outside 046 and remove a useful compatibility baseline.

### 2. Explicit bounded snapshot instead of production retrieval

The CLI accepts one JSON envelope on stdin, maximum 16 MiB, with at most 16 document entries and at most 10,000,000 decoded bytes in aggregate. Binary PDF content uses base64; text content uses UTF-8. One invocation extracts one invoice (one normalized CSV group or one PDF), with optional supplier/PO/receipt source records and EML supporting evidence. At most one PDF is permitted; additional invoices are separate invocations. Keep supporting data attributable but do not match or reconcile it here.

Verify unique technical identities, organization/snapshot membership, content hash and normalized references before use. CSV grouping and findings must agree with the supplied raw rows; EML spans must slice the canonical decoded body exactly. Do not trust caller-supplied normalized typed values when they disagree with deterministic validation. Build a workflow-owned consumer validator against fixture-v0.1 schemas and golden normalized records; do not import backend source or rerun its database normalization lifecycle. Never merge separate documents by invoice number, filename or hash.

The envelope rejects paths, URLs, evaluation labels, expected provenance and executable instructions. A later trusted producer owns current authorization and security attestation. The standalone command makes no admission/scanner/tenant-access claim merely because supplied bytes parse. This avoids adding a speculative workflow authentication protocol to owner-session retrieval.

### 3. Text-first PDF extraction and independently checked citations

Use `pdfplumber` as a workflow dependency, pinned through Poetry, for text/word coordinates. The synthetic renderer's independent checker already demonstrates text-layer access with this parser; runtime must not import the renderer, layout coordinates, extraction targets or labels. Derive text and regions from the actual supplied PDF.

Run PDF parsing in a credential-free subprocess with a minimal environment, bounded stdout, a hard wall timeout no greater than 15 seconds or remaining execution time, and enforced address-space/CPU/output limits. Kill and reap on timeout. Default limits: 512 MiB address space and 256 KiB parser output; use Linux/Compose as the reference enforcement platform and fail explicitly where required isolation is unavailable. No key or provider/network capability enters the child. Parser failure or bound exhaustion yields a sanitized failure, not partial usable fields.

Check actual page count, rotation, images and text layer. P1/P2 are the supported label/table grammars; negative fixtures with missing fields remain supported. Do not recognize layout through filename, metadata or fixture identity. Unsupported layouts produce a limitation before a provider call where detectable; model-discovered excess lines or unsupported structure must also be rejected without truncation or a second operation.

Create stable page/text region identifiers and a canonical extraction text representation with recorded parser version. Send only the invoice page's text and location identifiers to OpenAI. Response fields include value-only quoted text and source region/subspan references. Resolve each reference locally, verify exact text and verify that normalization yields the claimed typed value and the cited region belongs to the requested field/line context. Copying a real amount from another line or a date into a total does not pass merely because it exists on the page. Preserve optional value boxes derived from parsed characters; exact page/text support remains mandatory when boxes are absent. Addresses can cite ordered fragments rather than fabricated whitespace-joined text.

Alternative considered: uploading PDFs for vision/file processing. The agreed text-layer layouts do not require it; local text/regions keep evidence support reproducible and avoid a second extraction path or file lifecycle.

### 4. Deterministic validation and correction boundary

Implement fixture §§4–7 and the required-field gate in §10.3, including all header/line fields, identifiers, ISO dates, USD scope, quantity/unit domains, numeric capacities and meaningful scales. Use exact `Decimal` and canonical decimal strings. Preserve overlapping findings and original text. For PDF display formatting, accept only unambiguous normalization such as currency symbols and valid grouping; ambiguity remains unknown. Do not round invalid precision or assume omitted tax/shipping/discount are zero. Header disagreement, missing structural keys and repeated printed line numbers remain distinct from field findings.

046 validates input quality; 048 owns full arithmetic and reconciliation rules. Emit field/structure blockers and false production eligibility, without manufacturing completed reconciliation observations. Valid independent fields remain available even when required fields are missing. A schema-valid uncertain/missing extraction completes for review; malformed provider output or invalid citations is a permanent processing failure with no completed result.

The trusted envelope may include authorized persisted correction records: correction ID, organization/case/input revision, field path and technical line target, replacement raw value, actor/authority reference and recorded timestamp. These are supplied by an eventual trusted producer or an explicit synthetic harness fixture, never by model output. Validate scope/revision/target and reject missing authority lineage, multiple active replacements for one target or stale records. Apply replacements after original validation using the same type/domain checks. Retain original raw evidence and findings as history; effective blockers reflect the current valid replacement, while unrelated structure findings remain. Do not cite original document text as support for a reviewer replacement. Persisting and authorizing corrections through APIs remains 037.

### 5. OpenAI adapter with explicit configuration and one retry owner

Use the official async OpenAI SDK and Responses API with strict structured output, no tools, no SDK retries (`max_retries=0`) and `store=false`. A versioned prompt treats document text as evidence and requires explicit unknown/uncertain values. Check refusals, incomplete/truncated output and schema/reference validity before merging state. Never issue repair calls or silently fall back to a different model. Do not log prompts, evidence, credentials or raw provider error bodies.

Keep the adapter injectable for offline tests. Only the PDF path calls OpenAI; normalized CSV/EML processing uses no model call. One extraction operation receives the page together, with at most one transient retry under the existing 30-second attempt / six-attempt execution / 180-second total caps. Local parsing, validation and retry delay consume the same monotonic deadline. Translate connection/timeouts, rate limiting and retryable server errors to the existing transient category; authentication, quota exhaustion, invalid request/schema/reference and refusals do not receive automatic retry. Cancellation must close the in-flight request and reap local parsing work.

Require `OPENAI_API_KEY` and `SYNCRAI_EXTRACTION_MODEL` only in explicit OpenAI mode. No default live model is selected by this proposal. The extraction command resolves the repository-root `.env` using its installed checkout location, allows explicit process variables to override it, and does not search arbitrary ancestor directories or load `openai.env`. Parse configuration without printing secrets. Existing root `.env` ignores and examples remain usable; document the model setting in a credential-free example during apply. Only this command consumes the root key; do not inject it into the frontend, application API, PDF parser or unrelated Compose services. Deployment callers can supply process variables without an `.env` file.

Use explicit maximum prompt and output token settings (proposed ceilings: 12,000 input tokens including schema/instructions and 8,192 output tokens). Validate the configured model's supported structured-output API, token accounting and output limits before live mode; fail closed if incompatible or unaccountable. Oversized input produces a limitation instead of truncation or chunk loops. Record requested/returned model, prompt/parser version, actual attempts, usage (or explicit unknown), response status and latency. Deterministic paths record absent model/prompt versions.

Official references checked during proposal: [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [model catalog](https://developers.openai.com/api/docs/models) and [Python SDK retry/timeout configuration](https://github.com/openai/openai-python#retries). Provider schema validity does not replace field and citation validation.

### 6. Verification and separately gated real-provider evaluation

Offline checks cover both layouts, one/five lines, missing fields, conflicts, unsupported shapes, exact source support, Unicode EML spans, CSV grouping, all numeric classifications, correction authority/revision/targets, refusals, incomplete/schema-invalid output, prompt injection, deadlines and transient-only retry. Verify parser timeout/process cleanup and secret isolation on Linux/Compose; report host-platform limitations. Preserve the original sample and diagnostic regression suite and released contract checks.

Provide an opt-in harness for a fixed small synthetic development set: three documents: P1, P2, and a five-line P2 invoice with a missing required field. Runtime receives only input documents and operational identities; a separate scorer reads labels after extraction. Report exact-field accuracy over a named denominator, missing-value hallucinations, citation validity, required blockers, latency, retry counts, usage and model/prompt/parser versions. Quality acceptance requires no invented missing values, no accepted unsupported citations and correct blocking in that set; report extraction mistakes rather than masking them or claiming production accuracy. Held-out evaluation remains outside 046.

Before any live evaluation, record the selected model, dated pricing basis and user-selected monetary ceiling. The harness reserves a conservative maximum cost for each request and its allowed retry using configured input/output caps and verified model accounting; stop before dispatch if it cannot fit. Unknown usage is conservatively charged against the reservation, never treated as free. No additional calls to fix quality failures. Report both conservative estimated and provider-reported usage/cost, explicitly distinguishing billing. These are local evaluation guards, not an account-wide hard billing limit. Model and monetary ceiling are run parameters, so their selection can wait without changing contracts or implementation tasks; no live call is authorized merely by a key being present.

## Risks / Trade-offs

- Correct-looking model text can be misattributed -> independently resolve source/field/line support and test wrong-line citations.
- Runtime parser differs from fixture extraction -> preserve parser version and compare against separately scored targets, never use labels to locate values.
- Normalization semantics drift between services -> golden consumer tests and the fixture contract, without sharing backend implementation imports.
- Local correction claims are not production authorization -> accept only a trusted snapshot/harness boundary and expose this limitation; 037 and later producers own authorization.
- Isolation is platform-specific -> Linux/Compose reference verification, explicit unsupported-platform failures and no silent resource-limit bypass.
- Tokens, latency and model quality vary -> explicit limits, no default paid dispatch, bounded retry and a measured development evaluation before claiming real-provider acceptance.

## Migration Plan

Add isolated modules, command, locked dependencies and examples; keep existing invocation defaults unchanged. Run offline checks, then the explicitly configured live evaluation. Update service documentation and task evidence with commands and limitations. No schema migration or released HTTP update. Rollback is to disable OpenAI mode/use the unchanged credential-free sample; no persisted business state needs reversal.

## Open Questions

On November 17, 2026 the user selected GPT-6 Luna with a $0.15 total live-evaluation ceiling and three documents. Combine the five-line and missing-required-field cases in the third document. Use standard processing, reasoning effort none and the dated model pricing recorded in the evaluation report. Prerequisite 024/025 review completion remains externally pending and is not asserted by this plan.
