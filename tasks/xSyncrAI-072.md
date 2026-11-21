# xSyncrAI-072 — Integrate live OpenAI invoice-field extraction into the owner workflow

| Field | Value |
| --- | --- |
| Status | To Do — backlog capture only |
| Owner | Unassigned |
| Priority / scope | P1 / Core — proposed scheduling default; outside the current 071/069 demo slice |
| Dependencies | xSyncrAI-046, 023, 025, 027, 037, 038, 039, 045, 050, 057 |
| OpenSpec change | None — proposal required before implementation |

## Objective and existing coverage

Connect live OpenAI invoice header/line extraction to the persisted owner evidence workflow. See [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-072--integrate-live-openai-invoice-field-extraction-into-the-owner-workflow).

[046](xSyncrAI-046.md) already delivers standalone supported text-layer PDF extraction, exact citations, validation and recorded live synthetic evidence. Reuse that implementation rather than creating another extraction adapter. [070](xSyncrAI-070.md) adds an optional Anthropic provider; it is not a prerequisite. [071](xSyncrAI-071.md) remains live matching assistance over deterministic CSV/EML inputs and does not depend on this story.

The integration gap spans PDF intake/readiness, initial case publication, immutable source hydration, durable credential delivery and execution, replay, guarded import, and existing case inspection. Current [Start analysis](../backend/ANALYSIS.md) and [integrated pipeline](../agentic-workflow/PIPELINE.md) defer PDF inputs. Their contracts must be deliberately extended; enabling a provider flag alone is insufficient.

## Confirmed boundaries and planning questions

- Use supported text-layer PDF invoices with authorized reference evidence. Keep CSV extraction, reconciliation arithmetic and application clearance authority deterministic. Missing or uncertain required fields remain blockers; no fabricated values or payment authority.
- Retain independently validated exact source citations, correction lineage, immutable extraction output and actual provider/model/usage metadata. Existing case inspection should show extracted values, source links and truthful failure/unavailable state.
- Resolve where PDF extraction occurs relative to finalization and initial case creation: the current start lifecycle expects completed normalized invoice records. Define stable case/line identities and correction behavior before implementation.
- Define versioned request/result transport, persistence and replay compatibility, server-controlled live configuration, parser isolation, durable retry/lease limits and batch-level spend reservations. Replay/import must not spend again to verify recorded output.
- Review the inherited OpenAI metadata/usage validation follow-ups documented in [070](xSyncrAI-070.md#limitations) and its re-review notes before enabling integrated live execution.
- Proposed priority is P1; no demo order or dependency on 072 is added to 069/071. Confirm scheduling during proposal. OCR/scanned PDFs, general email interpretation, another provider and a full review workspace are outside this scope.

## Verification and next workflow

Planning capture authorized November 20, 2026. Existing 046 live evidence establishes the standalone capability, not integrated acceptance. Implementation, service verification and new live calls remain pending.

Plan offline tests for authorization, unsupported evidence, forged citations, invalid fields, correction/staleness, credential isolation, usage validation, deadlines, lease loss, replay without provider calls and idempotent import. Then separately authorize a bounded synthetic browser upload → finalization → Start analysis → actual OpenAI extraction → persisted case inspection smoke, including missing-field and outage evidence. Select the model and current pricing and obtain explicit total spend/request/retry limits before paid execution; earlier 046 authorization does not carry over.

Next workflow: `$xsyncrai-propose xSyncrAI-072`. No OpenSpec proposal or implementation is included in this task capture.
