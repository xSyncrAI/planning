# Grounded explanation walkthroughs

Run from `agentic-workflow/`, with no services, credentials or model calls:

```bash
.venv/bin/python -m src.explanation_worker < examples/explanation/clean-request.json
.venv/bin/python -m src.explanation_worker < examples/explanation/discrepancy-request.json
.venv/bin/python -m src.explanation_worker < examples/explanation/cumulative-request.json
.venv/bin/python -m src.explanation_worker < examples/explanation/uncertain-request.json
.venv/bin/python -m src.explanation_worker < examples/explanation/duplicate-request.json
```

Each envelope contains the frozen reconciliation request and recorded result.
Replay verifies them before creating canonical facts. Clean retains passing checks;
discrepancy reports invoice versus PO price; cumulative reports a single shared
80-versus-50 receipt comparison and 30-unit shortfall; uncertain distinguishes
missing quantity from zero; duplicate preserves possible-candidate wording.
All examples are synthetic local snapshots and retain false production eligibility.

`findings[].check.id` identifies the supporting check. Its `references` resolve
through `citation_index` to source/correction/confirmation/context/derived nodes.
Source citations retain document, occurrence, source-record and hash identities,
exact text and CSV column/record, PDF region/span or EML location. Derived nodes
point to parents; corrected values retain correction authority rather than falsely
quoting original source values. `case_findings` points to canonical findings,
including shared findings. Absent values have no fabricated source citation.
`selected_ids` determines rendered sentences; `notices` always remain included.
Consumers must escape all source text when rendering it.

This data supports the eventual [Case detail mock](../../../mocks/README.md#review-workflow-update-walkthrough),
including Apex's Invoice / PO / Receipt comparison and receipt source link.
The command does not provide UI navigation, retrieval authorization or application
import. Shared findings must retain their shared identity when later displayed
for more than one case. Reconciliation clearance never authorizes payment.

For explicit OpenAI presentation, configure the explanation model/key described
in the [service guide](../../README.md#grounded-explanations-049), then add
`--provider openai`. It selects/orders IDs only; sentences remain deterministic.
An invalid presentation returns complete deterministic fallback with warnings.

Offline development scoring (no labels enter runtime execution):

```bash
.venv/bin/python -m src.explanation_evaluate examples/explanation/clean-request.json examples/explanation/uncertain-request.json
```

Optional `--labels path.json` joins external expectations after each execution.
The JSON maps request-file stem to check ID to expected check fields, for example
`{"clean-request":{"<check-uuid>":{"result":"pass"}}}`. Expectations are authored
outside runtime inputs; the comparator reports mismatches and exits nonzero.

Live scoring is explicit: add `--provider openai --max-cost-usd <ceiling>
--input-usd-per-million <current-input-price> --output-usd-per-million
<current-output-price>` to the evaluation command with 1–10 named request files.
Supply verified prices for the selected model; these are recorded assumptions,
not fetched prices. The evaluator reserves two maximum-size attempts per case
before constructing providers, including failures without usage. Use the normal
(non-priority) model prices matching `service_tier=default`; no discounted caching
assumption is applied. No live evaluation has been run for this delivery.
Reports separate factual/reference validity, required coverage, fallback rate,
latency, attempts, actual model/prompt/usage and selection counts. Selection counts
do not establish narrative quality or held-out acceptance.

PDF evidence replay uses the existing isolated Linux parser. From the repository
root, with the existing extraction image built:

```bash
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,src=$PWD/agentic-workflow/src,dst=/app/src,readonly" --mount "type=bind,src=$PWD/agentic-workflow/examples,dst=/app/examples,readonly" --mount "type=bind,src=$PWD/agentic-workflow/tests,dst=/app/tests,readonly" xsyncrai-extraction-046:local python -m tests.explanation.linux_probe
```

The probe covers classic, variant and five-line/missing-tax PDFs, zero explanation
calls, retained PDF citations, and rejected altered checks/matching. Parser
isolation/cleanup remain owned and tested by the existing extraction boundary.
