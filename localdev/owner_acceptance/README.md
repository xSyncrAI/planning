# Current owner-application acceptance (069)

From the repository root:

```bash
./scripts/acceptance.sh --list
./scripts/acceptance.sh
```

Use the service READMEs to install Python 3.13 environments in `backend/`,
`agentic-workflow/` and `synthetic/`, locked frontend dependencies, Node
`>=24.19.0 <25`, Docker/Compose and pinned Playwright Chromium. Rendering requires
synthetic render/verify dependencies. The runner installs nothing. Allow at least
4 GiB host disk headroom and enough Docker disk for service builds/ClamAV. Stages
run sequentially and print stage/heartbeat labels. Stage deadlines are finite;
the first complete run will establish observed duration and platform limits.

The command creates unique disposable targets and never adopts developer/demo
configuration. It runs offline synthetic provider profiles, scrubs inherited keys
and target overrides, and requires no paid credentials. Python probes deny
non-loopback socket connections; workflow SDK workers use acceptance-only mock
transports. Existing 071/072 live evidence remains historical supporting evidence.
No paid run or held-out quality measurement is implied. 064 is independent.

`--stage A05` runs only the connected journey for diagnosis. A successful
single-stage result is **incomplete**, never a full-gate pass. A full pass needs
all A01–A10 stages, exact dependency coverage, stable source/build identity and
successful cleanup. Any unexpected assertion, prerequisite, interruption, source
change or cleanup failure exits nonzero. 060's quick command is unchanged:
`./scripts/connectivity-smoke.sh`.

## Coverage and evidence classes

`coverage.json` freezes each 069 dependency, required assertion group and owning
task. A01 checks foundation/contracts/migrations/diagnostic outages; A02 runs real
Mailpit/account lifecycle; A03 checks development fixture generation/rendering,
adversarial lineage and label boundaries; A04 checks file safety, normalization,
original/provenance authority, finalization and owner request APIs. A05 carries
real browser CSV/EML/PDF intake through durable execution, progress/navigation,
corrections/reruns, decisions and immutable history on produced cases. A06 checks
offline provider/rule/explanation boundaries; A07 checks responsive presentation;
A08 checks Evaluation capability with development reports; A09 runs the R01–R12
recovery matrix; A10 reconciles identity, coverage and cleanup.

Evidence identifies **real-service**, **seeded-service**, **offline-provider**,
**synthetic-api** and **regression** checks. The complete-review journey creates
its cases through real uploads. Queue/check-card fixtures seed persistent states;
carousel presentation intercepts API responses. Neither establishes real worker
progress; A05 supplies that observation separately. Screenshots support behavior
checks and sampled comparison to the pinned mock, not blanket visual acceptance.
Native screen-reader/OS-focus behavior remains a manual limitation. User-confirmed
completed 077 is the regression baseline.

Reports and captures are written to `output/owner-acceptance/<run-id>/`, with a
private resource registry and per-stage subdirectories. Older stories' evidence
is preserved. `report.json` records revision/dirty/source hashes, tool versions,
stage statuses/durations, assertion classes and cleanup. Connected lineage and
deployment evidence retain produced IDs, schema heads and built image identity.
Outputs are ignored by Git. Do not publish private registry files, replay payloads
or unrestricted child logs; logs are temporary and exception output is bounded to
type/stage. Keep only reviewed sanitized evidence in the task's review record.

## Failure and cleanup

A failing stage stops later stages and remains failed even if cleanup succeeds.
Child process groups are terminated on timeout/interruption. Recorded exact
Compose labels/container IDs scope fallback cleanup; a neighboring sentinel is
verified before its owner's final removal. Never run global Docker prune or use a
prefix match to clean resources. Inspect the report's failed stage/type and run
that stage diagnostically; preserve both failure and corrected-run reports.
A cleanup failure must be resolved before a full pass can be claimed.

Full client intake, the complete client scope of 061/062, 065 full-MVP acceptance,
stretch features and genuine held-out execution remain outside this gate.

Minimal real failure controls are available as `--fault startup`, `--fault interrupt`
and `--fault cleanup`. They create an owned disposable database and a separate
neighboring sentinel, intentionally fail, verify fallback ownership cleanup and
preserve the sentinel before its owner's removal. They never count as business
acceptance and always exit nonzero. The cleanup control simulates a cleanup
command failure even when fallback succeeds, ensuring success is not falsely
reported. Do not combine `--fault` with `--stage`.

The runner rebuilds frontend output before services start and checks its recorded
asset hash before each stage and at closure. Missing or replaced build output
fails acceptance. The fixture import audit allows only the three named 064
host verifier entry points; negative import tests and real runtime-image probes
verify this exception cannot expose host evaluator tooling to services.
