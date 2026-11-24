# 072 live acceptance plan — authorized

The user explicitly approved the proposed limits with “yes go ahead”; see
[authorization record](authorization.json). This is one bounded run, not renewable
authority. At authorization, no 072 paid calls had been made.
The proposed configuration is [configuration.json](configuration.json). Prior
046/071 demo approvals do not transfer. Obtain explicit approval for this model,
total request cap, retry policy and spending ceiling before invoking live mode.

## Proposed bounded run

- OpenAI Responses API, `gpt-6-luna`, structured output, reasoning `none`, default
  service tier and standard direct public endpoint. No tools or hidden SDK retries.
- Three synthetic batches: classic PDF plus CSV invoice and matching references;
  five-line missing-tax PDF plus references; separate classic PDF plus references
  under controlled provider DNS/connectivity failure. The last is an injected
  connectivity fault, not evidence of an actual OpenAI service incident.
- One PDF per batch; at most two requests per document/batch/execution, including
  one retry only for a known transient failure. Execution deadline 180 seconds.
- Across the entire authorized run: at most six dispatches and USD 0.04 reserved.
  Each batch has a USD 0.02 ceiling. Successful unchanged reruns use cached records.
  Unknown dispatched outcomes retain their reservations and cannot auto-redispatch.
- Input cap 12,000 tokens; output cap 8,192. Frozen conservative prices are
  USD 0.10 / million input tokens and USD 0.50 / million output tokens. No cached
  discount is assumed. Maximum per-call reservation is
  `(12000 × 0.10 + 8192 × 0.50) / 1000000 = USD 0.005296000`.
  Six full reservations total USD 0.031776000, below the USD 0.04 run ceiling.
- Local preflight bounds: classic PDF 5,436; alternate classic 5,436; missing-tax
  fixture 7,732 tokens, all within the 12,000 configured input cap.

Official compatibility/pricing were checked on 2026-11-23:
[model documentation](https://developers.openai.com/api/docs/models/gpt-6-luna.md)
and [API pricing](https://developers.openai.com/api/docs/pricing.md).
The supported model profile uses Responses and structured outputs. The configured
input bound is below the long-context pricing threshold. A changed route, model,
price or service tier requires rechecking this reservation plan before dispatch.

## Execution after approval

From the repository root, with Docker, backend dependencies, Node 24 and the
installed Playwright Chromium available:

```sh
PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_extraction_workspace.py --live-config tasks/evidence/xSyncrAI-072/live-plan/configuration.json --key-file <private-key-file> --run-label authorized-v1
```

Resolve the private key from the existing ignored integration configuration;
never put it in evidence, command output or runtime graph inputs. The harness
mounts it only into its temporary workflow supervisor. Retain the same authorized
run UUID and durable budget history on recovery; never create a fresh run or
fresh database to regain allowance after a partially dispatched run. A harness
failure after any live dispatch needs an audit and explicit recovery planning
before another invocation, because the disposable harness removes its own DB.

Inspect screenshots, workflow replay, actual model/version/citation/blocker
records and `provider-audit.json`. Confirm successful original-source navigation,
missing tax remains null, cached rerun makes no call, controlled connectivity
failure remains unknown/review, and total calls/reservations stay within caps.
Keep 6.2/6.3 open until approval and actual live evidence exist. A live error must
be reported honestly; neither mock success nor standalone extraction proves this
integrated live requirement.


## Execution outcome

The [authorized run](../live/authorized-v1/README.md) passed: four attempts,
USD 0.021184000 retained reservations, two successful real provider responses,
two controlled connection failures, and no-call cached rerun. The authorized
smoke is complete. This configuration is retained as evidence, not an instruction
to launch another disposable run or renew the allowance.
