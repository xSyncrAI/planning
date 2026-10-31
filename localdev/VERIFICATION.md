# xSyncrAI-007 verification

Executed October 31, 2026 on macOS with Docker Desktop 4.97.0, Engine 29.9.2, Compose v5.6.1, Linux arm64 containers. Registry manifests for all five external image references include linux/amd64 and linux/arm64; amd64 execution was not tested. Exact immutable image references are recorded in [Compose](../compose.yaml) and the service Dockerfiles. Container Python is 3.13.18; container Node is 24.22.2.

## Executed checks

| Check | Result |
| --- | --- |
| `docker compose --profile tools build` | All four build targets succeeded from lockfiles; runtime inspection found no private `.env` files or copied host Python environments. Dockerfile-specific allowlists exclude private files, evaluation fixtures, and unrelated repository content. |
| Backend `.venv/bin/poetry run make check` | Formatting/lint passed; 60 tests passed. |
| Workflow `.venv/bin/poetry run make check` | Formatting/lint passed; 53 tests passed. |
| Frontend `npm run check` | Typecheck/lint passed; 27 tests passed. |
| `backend/.venv/bin/python -m pytest -c localdev/pyproject.toml localdev/tests -q` | 5 safety tests passed: private/repeatable generation, capability separation, wrong-target refusal, scanner failure, ordinary-target sentinel refusal, and public-binding refusal. The generation test covers several related properties. |
| `backend/.venv/bin/ruff check localdev` and `ruff format --check localdev` | Passed. |
| Existing `scripts/dev.sh` on alternate ports | Real correlated diagnostic succeeded; Ctrl+C stopped all three processes. |
| Isolated Compose initialization | Repeated initialization preserved credentials; app_0002, wf_0001 and eval_0001 reached head. Actual restricted app/workflow logins queried their own schema and were denied cross-service/evaluation access. Ordinary API startup performed no initialization. |
| Local SMTP | A synthetic developer@xsyncrai.test message was captured and found in Mailpit. No external email delivery or account code flow. |
| Scanner | Clean content returned OK; harmless EICAR streaming content was detected. A separate clamd invocation with an empty signature directory refused startup. A deliberately unavailable scanner produced a bounded nonzero check. |
| Restart retention | Database and quarantine/evidence sentinels survived container recreation. Scanner signatures remained available after scanner recreation and clean/EICAR checks passed again. |
| Live configuration audit | All published ports bound to 127.0.0.1; SMTP/scanner remained unpublished. API had only its two storage mounts; frontend/workflow had no private mounts. No password/admin URL values were present in container environment configuration. |
| Occupied port | A disposable second container was refused with “port is already allocated”; the existing verification frontend stayed healthy. The rejected container was automatically removed. |
| Browser | Chrome showed a real successful diagnostic (request 8b664209-4017-44ab-ad20-ca87a4f316fc), then a visible workflow-unavailable error after the isolated workflow stopped. API liveness remained available and restoration succeeded. |

The initial internal diagnostic helper used the Compose DNS hostname as its HTTP Host header, which Vite rejected; it now uses a loopback Host header matching the developer browser. The full Compose check subsequently passed. This did not require changing product routes or weakening Vite's allowed-host protection.

## Evidence and limitations

Browser evidence: [successful round trip](../tasks/evidence/xSyncrAI-007/compose-success.jpg), [workflow unavailable](../tasks/evidence/xSyncrAI-007/compose-workflow-unavailable.jpg).

The scanner used approximately 993 MiB at the sampled ready state. Other environment containers used roughly 16–82 MiB each, excluding build peaks. The Docker VM reported 3.825 GiB total. Initial signature update and scanner startup took tens of seconds in these runs; this is not an offline or fixed-latency guarantee. The configured functional timeout is 600 seconds.

All functional acceptance runs used harness-owned projects and volumes. The original `xsyncrai-postgres` container remained running/healthy, published on its existing loopback 5432 port. Its database was not initialized or migrated by this change. No ordinary persistent Compose environment was deployed. Earlier verification profiles are retained in ignored `.env.compose-check.*` directories, without contents in this evidence. The review follow-up below moves new profiles to the system temporary directory.

Final harness automatic-cleanup result and documentation validation are recorded in the [task record](../tasks/xSyncrAI-007.md). Business upload enforcement, account emails, background workers, and full business-graph acceptance are outside this verification. The frontend build succeeds with its existing bundle-size advisory.

## Review follow-up: simplified startup

The one-command `scripts/compose.sh` launcher passed a fresh and repeated startup in an isolated project, with stable private profile/password hashes, successful dependency checks, working status output, and shutdown retaining all four volumes. The test subsequently removed only its own resources. Shell syntax/help and Git ignore coverage passed. Future disposable profiles use the system temporary directory; prior repository-level ignored profiles are retained.

The revised full disposable harness also passed with its profile under the system temporary directory and completed ownership-scoped resource cleanup. OpenSpec, backlog consistency, local links and whitespace checks passed after the follow-up.

## Post-archive cleanup maintenance

Added five cleanup-boundary tests: only recognized disposable profiles are removed; persistent, selected, mounted, symlinked, unknown-content and potentially volume-backed profiles are retained. Docker inventory failure preserves files. All 10 local tooling tests and lint passed. Actual guarded cleanup removed four obsolete checkout-level test profiles while retaining the user's `.env.compose` directory.
