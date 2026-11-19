# Reconciliation walkthroughs (048)

From `agentic-workflow/`, run `.venv/bin/python -m src.reconciliation_worker`
with one request file on stdin. Requests contain synthetic runtime evidence only.
Rebuild them with `.venv/bin/python -m tests.reconciliation.generate_examples`.

| Request | Expected observation |
| --- | --- |
| `clean-request.json` | All 14 checks pass; no blockers |
| `cumulative-request.json` | Two 40-unit invoices share one 30-unit coverage shortfall; ceiling passes |
| `uncertain-request.json` | Unknown quantity blocks dependent arithmetic/coverage; usable partial checks remain |
| `duplicate-request.json` | Both invoices have possible-duplicate findings despite different stated amounts |

Every result retains false production eligibility, versions, original extraction/
matching observations, supplied rejection lineage, compared values and resolvable
provenance. No provider calls, application import or persisted decisions occur.
See the [service guide](../../README.md#deterministic-reconciliation-048) for limits,
Linux PDF replay and the local producer trust boundary.

## Verification coverage

| Rule boundary | Evidence |
| --- | --- |
| Invoice/line checks, exact compared values, candidate scopes | 65 initial CSV entries in 18 v0.1 batches and 30 entries in eight v0.2 batches; 933 and 429 authored comparisons respectively |
| Shared demand, receipt limits, ceilings and participant inclusion | Independent batch labels plus C01/C02, R2, R5-X and D4 targeted tests |
| Source support | Recorded extraction replay; comparator checks authored raw text/column support after UUID adaptation; final validation checks exact supplied source membership and derived lineage |
| Corrections and rejection | Effective-value replay, original finding retention, rejected-demand exclusion and duplicate retention tests |
| Integrity and uncertainty | Tampered matching/output, cyclic lineage, unknown/empty candidates, scoped/incomplete registries, conflicts and proven failure precedence |
| Decimal boundaries | HALF_UP per line, offsetting errors, zero tolerance, maximum input products and sums without clamping derived values |
| Supported PDFs | Three separately scripted Linux extraction/matching/reconciliation replays, including five lines and missing tax; modified results rejected |
| Operational limits | Input/aggregate/output limits, deadline exhaustion, sanitized CLI failures, zero calls and unchanged existing invocations |

The structured comparator uses initial snapshots and excludes deferred occurrences
from the runtime intake manifest. PDF-only fixture cases, rendered EML/TXT effects,
action-step replays, reviewer disposition applicability and private/held-out
acceptance are outside that comparison. The Linux probe does not substitute for a
complete rendered-fixture or production integration evaluation.
