# xSyncrAI-046 verification evidence

November 17, 2026. User-authorized live model: GPT-6 Luna. Total ceiling: $0.15;
three development documents combining P1, P2 and five-line/missing-tax coverage.

- [Live report](live-report.json): 82/82 exact field targets, 90 accepted citations,
  zero invented missing values/invalid accepted citations, correct missing-tax
  blocker, three API attempts with no retries. Captured usage: 3,053 input and
  3,130 output tokens. Conservative usage estimate: $0.001946625 using the dated
  rate in the report; this is not an invoice. Maximum reservation including all
  allowed retries: $0.033576, below the user's $0.15 ceiling.
- [Original live report](live-report-original.json): preserved unedited. Its
  attempt ledger inherited the 044 stub label; real provider records captured the
  actual requested/returned model, prompt version, usage and timing. The linked
  report reconciles the ledger labels with those captured records. Runtime
  instrumentation was corrected and checked offline; no additional paid calls
  were used for this metadata correction.
- [Linux probe](linux-probe.json): three PDFs and the compiled extraction graph;
  timeout/cancellation reaping, output/memory limits, scrubbed environment and
  denied filesystem/network/fork capabilities. Container ran read-only, without
  network, dropped capabilities and no-new-privileges on Docker Desktop Linux.

A local credential migration moved `openai.env` to ignored root `.env`, mode 0600,
because only the former existed. No key values appear in these artifacts. Failed
configuration checks before the live run made no model calls. The wrapper forwards
credentials by environment name and the parser child receives a scrubbed environment.

These are synthetic development results, not held-out evaluation or production
accuracy. The standalone command does not authenticate local correction assertions
against application state, scan/admit input files, import business results, execute
reconciliation policies or establish production clearance eligibility.
