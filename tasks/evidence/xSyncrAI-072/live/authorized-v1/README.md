# Integrated live acceptance — passed

The user approved GPT-6-luna, at most six total requests including bounded
retries and a USD 0.04 ceiling. See the [authorization](../../live-plan/authorization.json)
and [frozen configuration](../../live-plan/configuration.json). This run used
that exact configuration/run UUID and the existing private worker-only key.
No prior 046/071 budget was reused. Local run date: 2026-11-23.

Executed from the root with Node 24, Docker and the existing backend environment:

```sh
PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_extraction_workspace.py --live-config tasks/evidence/xSyncrAI-072/live-plan/configuration.json --key-file <existing-private-key-file> --run-label authorized-v1
```

## Observed owner flow

Real Chromium uploaded synthetic PDFs/reference CSVs through the actual scanner,
Linux parser, API, durable/sync workers and PostgreSQL. The lost Start response
was recovered by reload without another command. The mixed PDF/CSV batch produced
two accepted cases; the PDF showed INV-1, exact page 1 quotes and original PDF
preview, with independent automatic clearance. A worker restart and explicit
unchanged rerun reused its extraction and input revision without a provider call.
The five-line missing-tax invoice retained null/missing tax and review blockers.

A separate batch used the real SDK with `api.openai.com` mapped to loopback only
inside the disposable worker. It recorded two connection failures (one permitted
transient retry), unknown usage/values and an accepted review outcome with a
truthful temporary-failure message. This was a controlled connectivity fault,
not an observed OpenAI service incident. Crash/indeterminate and explicit transient
recovery are covered separately by the [offline run](../../offline/integrated-v8/README.md).

## Model, accounting and replay

Requested and returned model on both successful responses: `gpt-6-luna`.
Prompt `invoice-extraction-v1`, parser `pdf-regions-v1/pdfplumber-0.11.10`,
schema `durable-extraction-v1`; durable-business-v4/application-source-v4/
business-pipeline-v3 transport. Current immutable service contracts: 18.0.0.

| Result | Input tokens | Output tokens | Latency | Reservation USD |
| --- | ---: | ---: | ---: | ---: |
| Supported invoice | 794 | 706 | 6.84 s | 0.005296000 |
| Missing-tax invoice | 1,465 | 1,718 | 11.55 s | 0.005296000 |
| Controlled connection failure | Unknown | Unknown | 0.009 s | 0.005296000 |
| Permitted connection retry | Unknown | Unknown | 0.002 s | 0.005296000 |

Four total attempts consumed four reservations: **USD 0.021184000**, below the
six-request/USD 0.04 limits. Reservations for unknown usage are retained, with no
invented zero charge or refund. Recorded successful usage totals 2,259 input and
2,424 output tokens; at frozen USD 0.10/0.50 per-million rates its estimated token
charge is **USD 0.0014379**. This is a usage-based estimate, not a retrieved invoice.
No additional paid runs are needed; the remaining allowance is not reset/reused.

[Browser summary](browser-summary.json), [provider audit](provider-audit.json),
[immutable workflow replay](workflow-replay.json) and
[replay validation](replay-validation.json) retain synthetic evidence. Five
completed workflow results replayed exactly with `OpenAIExtractor.extract`
replaced by a function that raises on any provider invocation. Independent
application-owned validation passed for all five exported results. Two execution
results recorded zero new provider attempts (shared/cached extraction reuse).

Screenshots: [pending](pending.png), [completed](completed.png),
[missing tax](missing-tax.png), [controlled outage](outage.png). Browser assertions
verified quote keyboard access and original PDF preview. Visual review confirmed
supported values and automatic clearance; missing tax and outage remain explicit.
The completed screenshot captures the original-PDF dialog closing transition.
The harness removed only its own services/volumes; existing demo/developer data
and credentials were retained.

This establishes bounded synthetic integrated acceptance, not large-batch
throughput, OCR/general-layout support, held-out model quality or payment authority.
Implementation is ready for review; archival is a separate requested workflow.
