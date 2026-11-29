# Evaluator tooling (064, implementation in progress)

This package runs on the evaluator host. Runtime services receive operational files and authorized owner commands only. Development tests use public fixtures or disposable seeds. No command defaults to the real held-out directory. Harness completion does not establish independent quality.

## Environments and prerequisites

Run commands from the repository root. Use the existing locked synthetic environment for fixture generation and tests, and the backend environment for Docker orchestration, service contracts, scoring and export. Both environments must be installed using their maintained locks. Docker must be available. Full development verification runs sequential cohorts with two workflow workers; the worker count is frozen and checked in the environment manifest. The harness provisions its own demo accounts, service migrations and analysis configuration in a uniquely named disposable Compose project. It never targets a production organization.

Choose three separate absolute owner-only directories outside the checkout, all Docker build contexts and other mounts: cohort, run evidence and runtime configuration. The immediate parent must already exist; use `umask 077`. Ancestor or descendant symlinks, non-regular artifacts and group/world permissions are refused. On macOS use canonical paths (for example `/private/tmp`, rather than `/tmp`). Do not place the provider key inside the cohort or run evidence tree: the explicit key file is the only private credential mounted into the worker in live mode.

## Development invocation

Replace `/absolute/private` with an existing owner-only parent. These examples use offline SDK responses and do not call a paid provider:

```sh
umask 077
synthetic/.venv/bin/python -m synthetic.evaluation build-development --dataset v0.1 --cohort-root /absolute/private/cohort
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation environment-start --run-root /absolute/private/run --cohort-root /absolute/private/cohort --runtime-root /absolute/private/runtime --offline-pdf
```

The second command prints the generated organization UUID. Put that UUID into a private config file. All fields are required; unknown keys are refused. A development configuration uses:

```json
{
  "dataset_version": "v0.1-development",
  "cohort": "development",
  "organization_id": "REPLACE_WITH_GENERATED_UUID",
  "versions": {
    "software": "development",
    "graph": "business-profiles-v1-v3",
    "policy": "fixture-v0.1-zero-v1",
    "parser": "pdf-regions-v1/pdfplumber-0.11.10",
    "prompt": "invoice-extraction-v1"
  },
  "providers": [
    {"stage":"extraction","provider":"stub","model":"offline","input_tokens":12000,"output_tokens":8192,"max_attempts":2,"reserve_per_attempt_usd":"0"},
    {"stage":"matching","provider":"none","model":"none","input_tokens":12000,"output_tokens":8192,"max_attempts":2,"reserve_per_attempt_usd":"0"},
    {"stage":"explanation","provider":"none","model":"none","input_tokens":12000,"output_tokens":8192,"max_attempts":2,"reserve_per_attempt_usd":"0"}
  ],
  "timeout_seconds": 650,
  "spend_ceiling_usd": "0",
  "repetitions": 1,
  "scoring_version": "evaluation-064-v1",
  "independence_attested": false,
  "rehearsal_digest": null
}
```

Use the same explicit arguments for each operation. 
```sh
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation prepare --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation execute-initial --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation execute-replays --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation execute-probes --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation score --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
PYTHONPATH=backend:. backend/.venv/bin/python -m synthetic.evaluation export --config /absolute/private/config.json --run-root /absolute/private/run --cohort-root /absolute/private/cohort --commitment /absolute/private/cohort/development.json
```

`prepare` freezes configuration, source bytes (including dirty files), commitment, images, plan and UUIDs. Changing source or settings requires a new run; do not edit code during a run. `resume` with the same arguments checks the freeze without dispatching. Execution operations reconcile immutable checkpoints and durable application keys before dispatching again. Scoring/export require every planned execution to be terminal and all action/probe receipts present. Failed work stays in denominators. Additional repetitions are retained privately but public export refuses ambiguous repeated-case quality denominators; use one prespecified initial observation for evaluation-v1.

Build v0.2 with `--dataset v0.2` in fresh directories and use `v0.2-development` in its config. Never merge the cohorts. `environment-stop --run-root ... --cohort-root ...` stops only the recorded harness project and its volumes. Run it after publication/readback, including on failure. Detailed logs and ledger remain private; removing the disposable environment does not remove cohort or run evidence.

## Owner-operated held-out execution

Keep paid execution pending until the owner supplies the exact OpenAI extraction model, token/request limits and prices, positive spending ceiling, adequate environment capacity and continued-independence attestation. The integrated harness supports OpenAI extraction with deterministic matching/explanation; other integrated provider stages are refused. No credential is discovered from host environment variables. Supply a 0600 regular key file and explicit existing `ExtractionConfiguration` JSON to `environment-start --extraction-config ... --key-file ...`; omit `--offline-pdf`. Never send the key through chat or command arguments.

Use the existing `v0.1-heldout-1` public commitment, explicit real cohort root, `cohort: independent_heldout`, the matching dataset version, live extraction provider settings, `independence_attested: true`, and the SHA-256 digest of retained successful development rehearsal evidence. Reservation per attempt must cover the frozen maximum input/output token prices. All permitted attempts are conservatively reserved before analysis admission; uncertain dispatch retains its reservation. This bounds evaluator admission, not account-wide billing.

The owner verifies the existing seal and operates the same prepare/execute/score/export sequence outside development. Never regenerate, reseal, inspect or tune against the real cohort as part of harness development. A configuration digest cannot prove the truth of owner attestations. After exposure for tuning, run `mark-compromised --run-root ... --cohort-root ...`, retain evidence and retire that cohort version; independent execution/export is refused for that run. Owner attestation must also account for exposures outside the run directory.

## Metrics and counting

`scoring.py` contains independent arithmetic, with no runtime rule/matching imports. Expected values come from authored labels. Numeric fields use exact decimal comparison; identities and dates use exact text. Missing fields and classifications remain distinct. Links require exact identities and complete candidate sets, including no additional or duplicate candidates. Missing runtime candidate information does not become an inferred pass.

Exception precision is TP/(TP+FP), recall TP/(TP+FN), per business category and scope/line. Input/structure and unsupported issues are separate. Unknown codes are refused. Shared checks use execution/path/snapshot/PO-line/check identity. Public exception ratios use per-invoice category participation; detailed scoped checks stay private. Failures and abstentions remain in end-to-end populations.

Unsafe means actual auto-clear on ground-truth review-required work. Rates use actual auto-clears and review-required cases separately. Zero actual clears yields an undefined first rate, not perfect safety. Human resolution is not auto-clear. An unchanged-input rerun remains in the initial stage; it adds an execution, keeps initial quality on the prespecified primary observation, and contributes to the case-level safety union. Recovery observations use the union of logical cases so a failed probe cannot disappear behind a successful baseline.

Source linkage independently resolves original CSV/PDF/EML bytes. Cited text must agree with the original location and support the value. PDF regions use actually observed prepared regions and span offsets, never oracle boxes as runtime boxes. Field correctness, supporting text and localization are separate; correct page alone is insufficient. IoU >= 0.5 is a provisional secondary diagnostic. Missing boxes are unavailable.

Analysis latency runs from admission to first observed accepted outcome or terminal failure. Collection overhead is excluded. Resume uses an explicit recovered wall-clock observation basis when the original monotonic clock is unavailable. Intake-to-observation time is retained separately. Timeouts remain censored failures. Public latency samples include only observations with an admission duration; consult terminal partitions rather than interpreting all percentiles as successful completion. Mean and nearest-rank p50/p95 retain sample counts.

Retries exclude the first job/provider attempt. Provider extraction records are deduplicated by their durable identity across repeated case/cache responses. Structured validity and failure isolation require explicit observations. Explanation-probe standalone time is private, since it is not application admission latency. Paired agreement compares actual outcomes/issues on the two representations; two failures do not agree and agreement is not accuracy.

Each initial path group and replay restores a private, evidence-free baseline of the harness-owned database and clears only its quarantine/evidence volumes. This preserves organization/user/configuration identities and respects the service’s twenty-attempt quarantine bound. The sealed cohort and private ledger remain outside those volumes. A repeated active-partition command preserves work; a different partition cannot reuse old runtime checkpoints.

Each replay uses a fresh setup. Setup analyses count as executions, never additional quality cases. Initial quality uses the prespecified initial observation; correction/duplicate reruns use authored post-action state expectations and do not reuse initial field labels. Probe scopes are recovery, excluded from provider extraction accuracy. Aggregate cases/families/batches identify logical invoice-cohort members, not actual path/replay batches. The paired view reuses CSV/PDF executions; do not add it to their totals. Optional batch slices are omitted rather than inventing cohort-wide slices.

## Publication, retention and limits

`export` writes only allowlisted, validated evaluation-v1 data to private `aggregate.json`; detailed per-case evidence stays private. Rebuild preserves report identity, timestamps and bytes, makes no provider call, and refuses incomplete or compromised independent runs. Independent publication requires genuine owner-run evidence; development exports cannot satisfy story acceptance.

Follow the [existing publisher contract](../../backend/examples/evaluation/README.md): bootstrap the dedicated publisher capability and explicitly deploy `app_0031` before publication. The disposable environment already applies maintained migrations. Publish using the evaluator credential, never runtime or browser credentials:

```sh
PYTHONPATH=backend:. backend/.venv/bin/python -m database.publish_evaluation --config /absolute/private/profile.json --report /absolute/private/run/aggregate.json
```

A retry of identical bytes is idempotent; a changed report under the same run UUID is refused atomically. Verify the organization API readback and select the development run explicitly in the existing Evaluation workspace. Rollback stops harness resources only. Retain immutable publications, private evidence and encrypted owner backups; never downgrade a real target to delete evaluation history.

Current app capacity is three PDF invoice documents per batch. The harness preserves frozen batch composition and records larger batches as failures rather than splitting them. Header-only reference CSVs rejected by normalization remain failures. AS08/AS09 stay unavailable pending supplier confirmation. AS10, AS11–AS13, AS15–AS16 and deferred DC69 stay unavailable under the owner-approved batch-amendment limitation. Other supported actions and all six sealed actions remain required; failed setup dependencies remain explicit.

The dependent, small synthetic cohort covers known scenarios and does not establish production or unseen-layout generalization. See the [story record](../../tasks/xSyncrAI-064.md) for executed evidence and outstanding acceptance. Full development rehearsal, integrated publication/UI and genuine held-out measurement must not be inferred from unit tests or smoke tests.
