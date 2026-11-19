# Matching snapshots

These synthetic local snapshots demonstrate the [047 matching command](../../README.md#exact-first-matching-047).
They contain original 046 evidence and results, local record UUID bindings and
explicit context completeness. They contain no evaluation labels or expected
candidate sets. The completeness and reviewer authority declarations are supplied
local assertions, not authenticated application state.

From `agentic-workflow/`, run:

```sh
.venv/bin/python -m src.matching_worker < examples/matching/exact-request.json
```

| Request | Observation |
| --- | --- |
| `exact-request.json` | Confirmed supplier, PO and PO-line links; one usable receipt association; complete singleton candidates |
| `ambiguous-request.json` | Two exact item candidates on a confirmed PO; line remains unresolved; no arbitrary winner |
| `conflicting-receipts-request.json` | Exact invoice links survive; contradictory rows with one receipt key remain unusable, with both sources preserved |
| `reviewer-request.json` | Missing source supplier ID is resolved through a supplied reviewer confirmation with master/address evidence; original extraction finding survives |

All four invocations use zero provider attempts and report false production
eligibility. Matching does not sum receipts, run price/quantity rules, make
business decisions or write application state. Raw business identifiers stay
separate from application UUIDs. A PO link targets a representative PO-line record
UUID with the PO business key in the reference section; reference lines are not
collapsed into a new invented application PO UUID.

`candidates.complete: false` is unknown coverage, including unconfirmed supplier
or incomplete/conflicted reference context. A complete empty set means verified
identity constraints found no eligible lines; the case still requires review.
Unknown scope can cover the batch. Names, addresses and unverified PDF item codes
do not narrow authoritative candidates. A valid exact PO-line link can establish
PDF item identity. Candidate/receipt observations are inputs to later 048 rules,
not reconciliation results. `receipt_context_complete` is conservative across the
whole supplied receipt context; each unusable association retains its issues and
potential PO keys in the reference section.

Snapshots can be regenerated with the test-only authoring utility:

```sh
.venv/bin/python -m tests.matching.generate_examples
```

Runtime modules never import that utility or test fixtures. The Linux PDF replay
probe and local transport/resource limits are documented in the service guide.
