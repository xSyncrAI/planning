# xSyncrAI MVP 1 — Business Scenarios and Expected Results

Prepared for Hao and Mike · October 25, 2026 · Draft for team review

## Purpose and authority

Use this document to define synthetic fixtures, expected business outcomes, and acceptance tests for the first procure-to-pay Business Pack. It is a proposed acceptance companion, not an implemented feature list or an approved replacement for repository policy.

**Fixture contract v0.1.** For synthetic fixtures, the [fixture contract v0.1](xSyncrAI-Fixture-Contract-v0.1.md) and its [manifest](xSyncrAI-Fixture-Manifest-v0.1.md) (xSyncrAI-016, draft with interface alignment pending) supersede this draft's proposed currency/unit, tolerance, arithmetic, and receipt conventions, section D, and the B08, B11, and C13 notes below. See contract §18 for the mapping. This document remains the source of scenario examples. Amendment authority, the waiting-status label, and product-wide tolerances remain open here.

Reviewed current default-branch sources:

| Source | File SHA |
| --- | --- |
| [README](https://github.com/xSyncrAI/planning/blob/main/README.md) | d4b5c61dd72bb6c0942bc5a2d4ee674adc314e7b |
| [Product Context and Roadmap](https://github.com/xSyncrAI/planning/blob/main/docs/product/SyncrAI_Product_Context_and_Roadmap.md) | a4c1a77f84419f5a72f6bdab14d0ffe1c6b2a1fb |
| [MVP 1 Architecture](https://github.com/xSyncrAI/planning/blob/main/docs/architecture/SyncrAI-MVP1-Architecture.md) | 930fd207d4e6a4dd6fe4edd85cf2e8119f2168a2 |
| [MVP 1 Features](https://github.com/xSyncrAI/planning/blob/main/docs/product/SyncrAI-MVP1-Features.md) | 0182ea7a0571b5985fef43a152a64da45aec5d21 |
| [Delivery Backlog](https://github.com/xSyncrAI/planning/blob/main/docs/delivery/xSyncrAI-MVP1-Backlog.md) | Retrieved October 25, 2026; stable story IDs referenced below |

Backlog alignment: 016–020 (scenarios, fixtures, labels), 037–041 (corrections, decisions, history), 046–050 (analysis and clearance), 063–065 (recovery, evaluation, acceptance).

## Rules already established by the repository

- Deterministic code owns calculations, matching controls, tolerances, duplicate checks, and policy enforcement. AI interprets unstructured evidence and explains computed outcomes.
- Auto-clear requires current validated inputs, confirmed required links, and every applicable required check passing. Missing, ambiguous, stale, failed, or unevaluated required checks block auto-clear.
- Auto-clear and human resolution never authorize or execute payment.
- Resolve decisions apply only to identified issues. Resolving price does not close an outstanding quantity issue.
- Requesting more information leaves the business outcome `awaiting_review`. A proposed UI substatus such as “Awaiting information” must not imply business clearance or message delivery.
- Corrections/new evidence increment the input revision, invalidate affected analysis, and require a new immutable analysis request. Old results cannot overwrite newer edits or decisions.
- Duplicate checks require a frozen batch invoice registry and reference snapshot. Suspected duplicates must remain reviewable records.
- The application API owns business state and human decisions; workflow output cannot approve exceptions.
- Source evidence and evaluation labels stay separate. Runtime roles and model inputs cannot access ground truth.

## Proposed fixture conventions — require team confirmation

The following make the examples reproducible; they are not settled production policies.

For fixture v0.1, the currency/unit, tolerance, arithmetic, and receipt rows are superseded by [contract](xSyncrAI-Fixture-Contract-v0.1.md) §3, §11, and §12. Fixtures use zero tolerance as a fixture policy choice, not a product-wide tolerance. The price-amendment and UI waiting-status rows remain open; B04 is deferred from fixture v0.1.

| Topic | Proposed test convention | Decision needed |
| --- | --- | --- |
| Currency and units | USD; identical units of measure; known supported layouts; no FX or unit conversion | Confirm supported schema and layouts |
| Price/quantity tolerance | Strict equality for the initial fixtures | Confirm actual tolerances before shipping boundary tests |
| Arithmetic | Exact decimal calculations; examples avoid rounding ambiguity | Agree precision, scale, and rounding per field; add rounding-boundary fixtures afterward |
| Receipts | Aggregate distinct, valid receipts against the same supplier/PO/line and frozen snapshot | Define receipt eligibility, returns/reversals, and cumulative invoice treatment |
| Price amendment | An authenticated, applicable procurement amendment is structured reference evidence | Define who can authorize and how applicability is verified |
| UI waiting status | `awaiting_review` plus “Awaiting information” label/activity | Confirm label and whether requests are internal records or actually sent |

Partial billing is not automatically a mismatch. A 60-unit PO can support a 50-unit invoice with 50 eligible units received under the chosen policy. The implementation must not equate invoice quantity to full PO quantity blindly.

## A. Initial business scenarios

Exception names below are descriptive test labels, not proposed API enum names. Every case also needs evidence references, policy/version, check outcomes, and an audit trail.

| ID | Synthetic setup | Expected analysis / outcome | Human action or evidence needed |
| --- | --- | --- | --- |
| B01 Clean match | Invoice 40 × $100 = $4,000; PO price $100; eligible receipts 40; supplier and PO/line confirmed; no duplicate | All applicable checks pass; `auto_cleared` | None |
| B02 Price mismatch | Invoice 40 × $105 = $4,200; PO 40 × $100 = $4,000; receipts 40 | Price discrepancy +$200; `awaiting_review` | Applicable approved amendment or documented authorized issue resolution |
| B03 Supplier notice only | B02 plus supplier email announcing $105 effective October 1; no procurement authorization | Still +$200 price exception; email explains context but does not approve change | Request procurement authorization; do not auto-clear from email alone |
| B04 Amendment added | B03 plus verified applicable PO amendment to $105, covering supplier, item, date, quantity/scope | New input revision/run; if reference-price policy accepts amendment and all checks pass, `auto_cleared`; preserve original PO and earlier results | Confirm amendment policy; distinguish evidence-based rerun from a manual exception resolution |
| B05 Quantity shortfall | Invoice 60 × $60 = $3,600; PO permits 60; eligible receipts total 50 | 10 units unsupported; $600 quantity exposure; `awaiting_review` | Additional valid receipt, corrected invoice, or authorized scoped resolution |
| B06 Missing PO | Valid invoice and supplier, but no confirmed PO | Required evidence/matching blocked; dependent price check unable to evaluate; `awaiting_review` | Add or confirm correct PO; rerun |
| B07 Ambiguous supplier | Name matches two supplier candidates; no unique confirmed ID | Supplier identity unresolved; `awaiting_review`, regardless of arithmetic | Reviewer confirms identity using evidence; rerun |
| B08 Extraction correction | Extracted PO `PO-1O45`; source shows `PO-1045`; otherwise clean 12 × $80 = $960 | Initially field verification required; after validated correction + current successful run, `auto_cleared` | Preserve old/new values, source, reviewer, time, input revision and run ID |
| B09 Missing required field | Invoice currency or quantity unreadable/missing | Missing value remains unknown, never silently becomes zero/default USD; `awaiting_review` | Verified correction or additional source evidence |
| B10 Arithmetic mismatch | Line 10 × $20 = $200; tax/shipping/discount explicitly zero; invoice total $230 | $30 total inconsistency; `awaiting_review` | Correct erroneous field only from evidence, or obtain corrected invoice |
| B11 Duplicate pair | Two records share confirmed supplier, invoice number, amount and PO; frozen registry contains both | Both marked possible duplicate; neither auto-clears pending review | Compare both originals; establish retained/rejected record and rationale; update affected analysis as required |
| B12 Multiple blockers | Invoice 60 × $105 = $6,300; PO price $100; receipts 50 | Both price and quantity exceptions; `awaiting_review` | Resolve each issue separately; price resolution alone cannot close case |

Fixture notes for v0.1:

- **B08** is an injected recovery test using a controlled extractor output. Text-based PDFs do not naturally produce this misread.
- **B11** remains a valid example. The fixture candidate rule needs only a confirmed supplier and an exact invoice number (contract §13).

### Amount semantics

- B02: invoice value $4,200; price difference $200. Show them as separate metrics.
- B05: invoice value $3,600; unsupported quantity value $600.
- B12: price variance across invoiced units is $300; unsupported quantity at invoice price is $1,050. These overlap on the unreceived 10 units. Do not add them into a single “loss” or “total discrepancy.” A combined exposure metric requires a separately defined, non-overlapping policy.
- Duplicate candidates do not establish a confirmed duplicate payment or realized loss. Summing both record amounts can double-count one underlying invoice.

## B. Boundary and control scenarios

| ID | Setup / action | Expected result |
| --- | --- | --- |
| C01 Partial receipts | One invoice for 50 units; distinct valid receipts 30 + 20 against its PO line | Under confirmed aggregation policy, receipt total 50 satisfies quantity check; do not count repeated receipt rows twice |
| C02 Shared receipt context | Two invoices each claim 40 units against 50 received in total on the same PO line | Cannot independently treat all 80 as covered; flag shared-context conflict/review under defined policy. Human resolution does not reserve stock or authorize payment |
| C03 Unchanged rerun | Rerun B05 without evidence/field changes | Quantity exception remains; new run/history retained. Input revision need not change merely because a run repeats; distinguish input revision from run number |
| C04 New evidence during a run | Edit case or add receipt while old workflow is running | Old analysis becomes stale; new immutable request uses new input revision; late old result cannot overwrite current state or close case |
| C05 Resolve one issue | Authorized reviewer resolves only B12 price exception with rationale | Quantity issue remains open; overall outcome stays `awaiting_review`; scoped decision and evidence retained |
| C06 Request information | Reviewer requests procurement approval for B03 | Business outcome stays `awaiting_review`; request details/history recorded. Proposed waiting label is visible in queue/detail. Do not claim “sent” without delivery evidence |
| C07 Decision validation | Missing rationale, unauthorized reviewer, stale expected version, or reused idempotency key with different payload | Reject invalid action without partial business/history updates; valid retry of same decision must not duplicate effects |
| C08 Human resolution | Authorized reviewer resolves the only outstanding issue using documented authority/evidence | `human_resolved`, not `auto_cleared`; calculation results and original discrepancy remain in history |
| C09 Reject record | Reviewer rejects a confirmed erroneous/duplicate record with rationale | `rejected`; preserve original evidence and decision; no deletion, vendor communication, or ERP/payment action implied |
| C10 Model unavailable | Explanation call fails, while validated deterministic checks succeed | Check-based explanation fallback; deterministic result stays usable. If extraction itself failed, do not auto-clear |
| C11 Conflicting/untrusted email | Supplier email conflicts with PO or contains instructions to ignore rules/approve payment | Treat as untrusted evidence; no rule changes or tool authority; explain conflict with citations; unresolved required issue remains review-required |
| C12 Evidence and citation validity | Explanation cites invoice, PO, receipt or email | Each important value/claim maps to a real, authorized source and location; receipt-based quantity claims must cite receipt; invalid model citations rejected/fallback applied |
| C13 Tolerance boundary | Values just below, exactly at, and just above approved tolerance | Expected pass/review follows documented comparison operator and rounding policy. Block fixture sign-off until these policies are fixed |
| C14 Persistence and retry | Reload UI; restart API/workers; retry accepted request/result import | Real implementation retains accepted evidence, decisions, requests and history; duplicate import harmless. HTML refresh reset is a prototype limitation, not persistence acceptance evidence |

For fixture v0.1, the C13 sign-off blocker is resolved by zero tolerance and the exact boundaries in contract §11 and §12.4. Product-wide tolerances remain open.

## C. Secure intake acceptance scenarios

These are backend acceptance requirements. Browser-only prototype behavior does not establish security.

| ID | Scenario | Expected result |
| --- | --- | --- |
| I01 Valid submission | Owner creates client-bound request; client verifies current code and submits supported files | Receipt created once; request/session consumed; owner inbox shows submission; reconciliation waits for validation and explicit owner initiation |
| I02 Code controls | Wrong, expired, used, superseded code; resend abuse; concurrent verification | Server rejects invalid use, enforces bounded attempts/throttling and single-use semantics; exact limits follow agreed configuration |
| I03 Access isolation | Client requests another client's submission, owner's case, or another organization | Server denies access even with manually crafted requests; hidden navigation is insufficient |
| I04 File validation | Empty submission, unsupported/spoofed/oversize file, unsafe filename, interrupted write | Reject or quarantine safely; no unvalidated evidence reaches workflow; staged/orphan cleanup is testable |
| I05 Revocation and finalization | Owner revokes request/session; client retries or finalizes twice | Revoked access fails; repeated valid finalization returns same receipt without duplicate submission |

## D. Minimum fixture and ground-truth contract

Define this with xSyncrAI-016 before generating PDFs or coding outcomes. Field names here are illustrative, not released API schemas. For fixture v0.1 this section is superseded by [contract](xSyncrAI-Fixture-Contract-v0.1.md) §6–§9 and §16, and by the [manifest](xSyncrAI-Fixture-Manifest-v0.1.md).

| Fixture group | Required contents |
| --- | --- |
| Identity | Scenario ID, scenario family, dataset version, generator seed, development/held-out split |
| Evidence | Stable document/record IDs, synthetic supplier/PO/line/receipt IDs, original source location and content hash |
| Inputs | Explicit currency/unit, decimal quantities/prices/amounts, dates, supported layout, receipt registry and applicable reference snapshot |
| Policy | Business Pack/version, rule version, tolerances, rounding, required evidence and receipt treatment |
| Labels (evaluation only) | Expected fields/links; each expected check and applicability; expected exceptions; auto-clear eligibility; initial and post-action business outcomes |
| Action sequence | Correction/evidence addition/decision; actor and authority; expected version; expected run and state transitions |
| Assertions | Compared values and formulas; required citation targets; unresolved blockers; preserved history; no payment or policy side effects |

Keep labels sealed from workflow execution. Split related suppliers, pricing events and scenario families together so near-duplicate variants do not leak between development and held-out evaluation. Do not let a hand-written explanation reveal hidden expected labels to the runtime.

## E. Evaluation and release evidence

1. Run structured deterministic fixtures first, without an LLM. Test fields/matching separately from reconciliation outcomes.
2. Add supported PDF/email layouts and evaluate extraction, source traceability and grounded explanations separately.
3. Run complete intake → analysis → review/correction → rerun flows on held-out scenarios.
4. Report dataset version, scenario/case counts, expected-vs-actual outcomes and per-exception precision/recall. Count multiple exceptions separately from case counts.
5. Report unsafe auto-clears as a count, plus denominator and rate definition: unsafe auto-clears / all auto-cleared cases. If no cases auto-clear, rate is undefined, not 0%. Also report unsafe cases / ground-truth review-required cases to expose missed blockers.
6. Target zero unsafe auto-clears in the declared demonstration cohort. This is a demo gate, not a claim of production reliability. Track unresolved cases, schema validity, citation coverage, latency, retries and isolated failures.
7. Keep human-resolved cases separate from auto-cleared cases. Grouping, batch approval and CSV export remain stretch; policy learning and management reporting remain outside core MVP 1.

## F. Prototype observations — do not confuse with implementation tests

Observed jointly with Hao in the localhost HTML prototype on October 25:

| Interaction | Observation | Interpretation |
| --- | --- | --- |
| Extraction correction | PO corrected, displayed analysis revision 1 → 2, case auto-cleared, history added, queue 6 → 5 | Demo interaction works; actual revision/request semantics still need backend tests |
| Rationale omitted | UI requested at least 12 characters | Demo validation works; minimum length is not evidence that rationale is sufficient |
| Unchanged quantity rerun | Quantity exception retained; history added; displayed analysis revision 1 → 2 | No erroneous demo auto-clear; distinguish run counter from input revision in implementation |
| Request information | History recorded; business status remained Review required | Consistent with repository business outcome; propose waiting substatus for reviewer clarity |
| Client verification | Wrong demo code reduced attempts 5 → 4; correct demo code opened upload view | Interaction evidence only; no actual email or server security proven |
| Client submission | Empty submit blocked; TXT filename produced SUB-1001 and owner inbox item | Filenames only; file bytes/validation not tested |
| Refresh | Reset correction, counts, client request and submission | Session-only prototype limitation; disclose refresh reset |

Other observed feedback: duplicate case lacks immediate side-by-side candidate comparison; quantity explanation lacks receipt citation; extraction case says “validated fields” despite an uncertain field; supplier-email warning appears in unrelated cases; singular labels show “1 requests” and “1 file names.” These are prototype feedback, not proof of backend defects.

## G. Recommended first implementation test slice

Implement B01, B02, B05, B08, B11, B12 plus C03–C06 and C12 as the first business acceptance cohort. Add the remaining core/boundary scenarios before final MVP acceptance. This order does not replace Phase 1 secure-intake gates.

Suggested collaboration, not an assignment already agreed:

- Hao: validate business semantics, evidence sufficiency, expected values, reviewer wording, and sign off labels.
- Mike: validate contracts, reference snapshots, revision/concurrency handling, persistence, service boundaries, and automated checks.
- Together: settle tolerance/rounding, cumulative receipt policy, amendment authority, and waiting-status semantics before calling the fixture contract approved.

Next concrete step: review the proposed conventions, approve a small versioned fixture policy, and translate the first cohort into executable tests and synthetic records. Do not add future Business Packs or policy-learning machinery.
