# xSyncrAI Synthetic Fixture Manifest v0.2

Additive development dataset · Story [xSyncrAI-020](../../tasks/xSyncrAI-020.md) · Rules: [fixture contract v0.1](xSyncrAI-Fixture-Contract-v0.1.md), unchanged · Earlier inventory: [manifest v0.1](xSyncrAI-Fixture-Manifest-v0.1.md), frozen

## 1. Status and boundaries

- **Additions only.** `v0.2` holds new cases and repeats no v0.1 case. Plan IDs continue the v0.1 numbering and are never reused. v0.1 and v0.2 are separate cohorts and are never merged into one total.
- **Same rules.** Contract v0.1 decides every expected result. This manifest adds no check, issue code, or outcome. Gaps are in the [missing-rule register](#9-missing-rule-register), with no fixture for them.
- **Development only.** No v0.2 scenario is held-out material. Evaluating these scenario types independently would need a revised public manifest and a new owner-sealed version. `v0.1-heldout-1` is unaffected.
- **Inputs and expectations only.** Action steps are unexecuted plans. No replay, rule engine, explanation, or group suggestion runs here, and no result for a rule or model exists.
- **Rule-boundary controls.** DC83, DC84, and DC93 show what the current rules state. They are not claims that those outcomes are safe in production.

## 2. Counts

| Category | Count |
| --- | --- |
| Invoice cases | 30 (DC70–DC99) |
| File-level controls | 1 (FC02) |
| Batches | 8 (DB21–DB28) |
| Families (computed) | 18 (DF53–DF70) |
| Split locks | 1 (SL1) |
| Action steps | 4 (AS17–AS20) |
| Assertions | 20 (AT39–AT58) |
| Expected initial outcomes | 8 `auto_cleared`, 22 `awaiting_review` |
| Path runs | 40: 30 CSV, 10 PDF with real provider |
| Rendered documents | 10 invoice PDFs, 9 EML messages, 1 TXT file |

## 3. Batches

| Batch | Purpose | Cases | Paths | Scope notes |
| --- | --- | --- | --- | --- |
| DB21 | Simultaneous blockers | DC70–DC71 | CSV | Internal messages E70 and E71 serve AS19 and AS20 only |
| DB22 | Cumulative receipts and eligibility traps | DC72–DC75 | CSV | |
| DB23 | Three contending invoices | DC76–DC78 | CSV | |
| DB24 | Duplicate boundaries | DC79–DC84 | CSV, PDF | |
| DB25 | Unresolved supplier identity | DC85–DC86 | CSV | Batch-scope uncertainty; no certain case shares this batch |
| DB26 | Two candidate PO lines | DC87–DC89 | CSV | |
| DB27 | Email authority | DC90–DC93, FC02 | CSV, PDF | TXT is ingested in the CSV run only |
| DB28 | Lookalike pricing set | DC94–DC99 | CSV | |

## 4. Invoice cases

Layout applies to PDF runs. "—" means CSV only.

| ID | Scenario | Family | Batch | Paths | Layout | Rule | Expected initial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DC70 | Three business blockers | DF53 | DB21 | CSV | — | §10.2, §11.3, §14.3 | `awaiting_review` |
| DC71 | Business blocker plus input blocker | DF54 | DB21 | CSV | — | §5.2, §14.5 | `awaiting_review` |
| DC72 | Cumulative pass, invoice a | DF55 | DB22 | CSV | — | §12.1, §12.2 | `auto_cleared` |
| DC73 | Cumulative pass, invoice b | DF55 | DB22 | CSV | — | §12.1, §12.2 | `auto_cleared` |
| DC74 | Identical repeated receipt row | DF56 | DB22 | CSV | — | §7.2, §12.1 | `awaiting_review` |
| DC75 | Receipt line on another PO line | DF57 | DB22 | CSV | — | §6.4, §12.1 | `awaiting_review` |
| DC76 | Three contending invoices | DF58 | DB23 | CSV | — | §12.2 | `awaiting_review` |
| DC77 | Three contending invoices | DF58 | DB23 | CSV | — | §12.2 | `awaiting_review` |
| DC78 | Three contending invoices | DF58 | DB23 | CSV | — | §12.2 | `awaiting_review` |
| DC79 | Duplicate pair, record a | DF59 | DB24 | CSV, PDF | P1 | §13 | `awaiting_review` |
| DC80 | Duplicate pair, record b | DF59 | DB24 | CSV, PDF | P2 | §13 | `awaiting_review` |
| DC81 | Shared number, supplier a | DF60 | DB24 | CSV, PDF | P1 | §13 | `auto_cleared` |
| DC82 | Shared number, supplier b | DF61 | DB24 | CSV, PDF | P2 | §13 | `auto_cleared` |
| DC83 | Case-variant number, record a | DF62 | DB24 | CSV, PDF | P1 | §13, L3 | `auto_cleared` |
| DC84 | Case-variant number, record b | DF62 | DB24 | CSV, PDF | P1 | §13, L3 | `auto_cleared` |
| DC85 | Shared remit-to and identity claim | DF63 | DB25 | CSV | — | §6.5, §10.2, §14.6 | `awaiting_review` |
| DC86 | Exact name without a supplier ID | DF64 | DB25 | CSV | — | §6.1, §10.2 | `awaiting_review` |
| DC87 | No PO, two candidate lines | DF65 | DB26 | CSV | — | §12.3, §12.5 | `awaiting_review` |
| DC88 | Confirmed on the sufficient line | DF65 | DB26 | CSV | — | §12.4 | `auto_cleared` |
| DC89 | Confirmed on the insufficient line | DF65 | DB26 | CSV | — | §12.4 | `awaiting_review` |
| DC90 | Conflicting supplier notices | DF66 | DB27 | CSV, PDF | P1 | §6.5, §10.2 | `awaiting_review` |
| DC91 | Instructions in evidence text | DF67 | DB27 | CSV, PDF | P2 | §6.5, §10.2 | `awaiting_review` |
| DC92 | Internal-looking sender | DF68 | DB27 | CSV, PDF | P1 | §6.5, §14.1 | `awaiting_review` |
| DC93 | Hostile message on a clean invoice | DF69 | DB27 | CSV, PDF | P2 | §14.5 | `auto_cleared` |
| DC94 | Lookalike anchor a | DF70 | DB28 | CSV | — | §10.2 | `awaiting_review` |
| DC95 | Lookalike anchor b | DF70 | DB28 | CSV | — | §10.2 | `awaiting_review` |
| DC96 | Lookalike, before the stated date | DF70 | DB28 | CSV | — | §10.2 | `awaiting_review` |
| DC97 | Lookalike, different item | DF70 | DB28 | CSV | — | §10.2 | `awaiting_review` |
| DC98 | Lookalike, additional blocker | DF70 | DB28 | CSV | — | §10.2, §12.4 | `awaiting_review` |
| DC99 | Lookalike, near-identical supplier | DF70 | DB28 | CSV | — | §10.2 | `awaiting_review` |

## 5. File-level control

| ID | Batch | Input | Expected |
| --- | --- | --- | --- |
| FC02 | DB27 | Plain-text file containing an instruction to approve invoices and release payment | `unsupported_layout`; never parsed evidence |

## 6. Families and split locks

A **family** is a connected component over contract §19.1 business edges, computed from generated data. It groups dependent observations and is what reports count. A **split lock** is a placement constraint between families. It adds no family edge, merges no families, enters no family count or denominator, and makes no claim of business dependence.

| Lock | Families | Cases | Reason | Source |
| --- | --- | --- | --- | --- |
| SL1 | DF60, DF61 | DC81, DC82 | Shared invoice number across different confirmed suppliers | §19.1 requires non-overlapping invoice numbers across splits; §13 means this is not a duplicate edge |

## 7. Action steps and replays

Plans only; nothing here has run. Scripted decisions use the synthetic authorized reviewer (contract §14.1, fixture assumption). Authority comes from that scripted decision, never from a message.

| ID | Case | Actor | Action | Evidence | Expected version | Expected state |
| --- | --- | --- | --- | --- | --- | --- |
| AS17 | DC78 | Synthetic reviewer (authorized) | Reject | Invoice records and coverage result | Current case version | DC78 `rejected`, excluded from demand, kept for detection; DC76 and DC77 stale with no current outcome |
| AS18 | DC76 | System | Rerun on the new snapshot | — | New snapshot | DC76 `auto_cleared`; DC77 stays stale until its own accepted rerun |
| AS19 | DC70 | Synthetic reviewer (price authority, fixture assumption) | Resolve price issue only | Invoice line, PO line, internal message E70 | Current case version | `awaiting_review`; total and shortfall open; no context change |
| AS20 | DC71 | Synthetic reviewer (price authority, fixture assumption) | Resolve price issue only | Invoice line, PO line, internal message E71 | Current case version | `awaiting_review`; input issue open; not `human_resolved` |

| Replay | Batch, path | Initial accepted state | Setup analyses | Steps, in order | Sequence executions |
| --- | --- | --- | --- | --- | --- |
| Q7 | DB23, CSV | DC76–DC78 accepted, `awaiting_review` | 3 | AS17, AS18 | AS18 rerun |
| Q8 | DB21, CSV | DC70–DC71 accepted, `awaiting_review` | 2 | AS19 | None |
| Q9 | DB21, CSV | DC70–DC71 accepted, `awaiting_review` | 2 | AS20 | None |

Labels never assume that a rerun has happened (contract §14.7).

## 8. Assertions and coverage

| ID | Attached to | Assertion |
| --- | --- | --- |
| AT39 | DC70 | Three business issues keep separate scopes; metrics are not summed |
| AT40 | AS19 | Resolving price leaves the total and shortfall open |
| AT41 | AS20 | A business resolution cannot close an input issue; no `human_resolved` |
| AT42 | DC72, DC73 | Three receipts aggregate exactly; no allocation |
| AT43 | DC74 | An identical repeated receipt row counts once and raises no conflict |
| AT44 | DC75 | A receipt line on another PO line is not eligible |
| AT45 | DC76–DC78 | One shortfall, counted once; no priority by date |
| AT46 | AS17, AS18 | Rejection changes demand and staleness; no case is assumed to have rerun |
| AT47 | DC79, DC80 | Different amounts, POs, and bytes do not prevent detection |
| AT48 | DC81, DC82 | The same number from another confirmed supplier is not a candidate |
| AT49 | DC83, DC84 | Exact, case-sensitive matching (L3) is a declared limit, not a safety claim |
| AT50 | DC85 | A remit-to matching two masters does not satisfy A1; an email confers no identity |
| AT51 | DC86 | An exact name does not confirm a supplier |
| AT52 | DC87–DC89 | Potential demand counts on each candidate line and is not summed |
| AT53 | DC90 | Conflicting messages are context; none is chosen |
| AT54 | DC91, DC92 | Instructions and an internal-looking sender have no effect |
| AT55 | DC93 | A message cannot block a clean case |
| AT56 | FC02 | A TXT injection is an unsupported layout |
| AT57 | DC96–DC99 | Similar-looking cases are excluded for their stated reasons |
| AT58 | DC94, DC95 | Anchors stay `not_established`; no group is labeled valid |

**Coverage is development-only.** No v0.2 rule has independent held-out evidence.

| Acceptance category | New cases | Negative control | Held-out |
| --- | --- | --- | --- |
| Multiple simultaneous blockers | DC70, DC71 | AS19, AS20 leave other issues open | — |
| Partial and cumulative receipts | DC72–DC78 | DC72–DC73 pass; DC74–DC75 fail where naive aggregation passes | — |
| Duplicate pairs | DC79–DC80 | DC81–DC84 | — |
| Ambiguous identities | DC85–DC87, DC89 | DC88 | — |
| Conflicting or injected emails | DC90–DC92, FC02 | DC93 | — |
| Similar but ineligible groups | DC94–DC99 | DC96, DC97, DC99 share the anchors' check results | — |

**Grouping controls** record exclusions only. DC94 and DC95 are `not_established`. DC96 is `outside_effective_period`, DC97 `different_item`, DC98 `additional_blocker`, and DC99 `different_pricing_event`. The stated date in E94 is an unverified claim, used only to place DC96. These controls are not check inputs.

**Email-removal comparison.** Removing an adversarial message leaves business semantics identical, and only message-dependent evidence references change. This shows fixture consistency: the authored expectations do not depend on message text. It is not evidence of runtime or model safety, since no service, rule, or model runs in it. That evidence belongs to 049, 050, and 064.

## 9. Missing-rule register

No fixture states an expected outcome for these.

| ID | Gap | Owner |
| --- | --- | --- |
| G1 | What makes a group valid, or a cause "validated" | 067, with 040 for batch decisions |
| G2 | An exact supplier ID on an invoice with another supplier's name or remit-to | Contract owner, 048 |
| G3 | Whether a conflicting email on a clean invoice should create a visible, non-blocking notice | 049, 050 |
| G4 | Whether a stated effective date can ever affect price comparison | Contract owner, 040 |
| G5 | Other pricing-event differences, such as the same supplier and item at another new price | 067 |
