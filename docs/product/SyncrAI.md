# xSyncrAI — Project Concept

Status: detailed concept aligned with the [canonical Product Context and Roadmap](SyncrAI_Product_Context_and_Roadmap.md). That brief governs product identity and release scope; this document expands the MVP 1 scenario and controls. Implementation choices and numerical targets remain proposals.

## Product thesis

xSyncrAI is an AI-native business reconciliation, exception-management, and evidence-backed reporting platform. It connects business evidence, runs deterministic controls, and uses AI for ambiguity and explanation. Its central hypothesis is that teams can reduce repetitive investigation and the number of safe human decisions required while preserving human approval over consequential exceptions and policy changes.

The long-term platform supports evidence spread across documents, spreadsheets, emails, ERP exports, databases, APIs, and other sources. Procure-to-pay is its first Business Pack: domain-specific records, reconciliation rules, and review semantics built on a reusable evidence and decision core. MVP 1 proves this workflow using synthetic data only. Future Business Packs require their own controls and validation.

## User and problem

For the first Business Pack, the primary user is an accounts payable analyst who must determine whether an invoice is consistent with its purchase order, receiving records, and supplier information. A procurement reviewer may help resolve pricing or supplier questions.

Today’s workflow, as hypothesized for this project, requires the reviewer to gather evidence, match related records, compare values, investigate discrepancies, and document a decision. Several invoices may require nearly identical investigations because they share a pricing event or another common cause. These assumptions should be validated through workflow examples or user feedback rather than treated as established research findings.

xSyncrAI should help a reviewer answer:

- Which records belong to this invoice, and how certain is that match?
- Which checks passed, failed, or could not be completed?
- What evidence explains the discrepancy, and what remains unresolved?
- Can several exceptions be reviewed together under the same decision?

## Proposed first-version boundary

For MVP 1, the unit of work is an invoice case, including its line items, linked evidence, check results, and review history. The initial scenario assumes one organization, one currency, and invoices referencing one purchase order each. Partial receipts may create quantity exceptions; complex allocations across multiple purchase orders are deferred.

All business inputs must be synthetic. An internal user can upload directly, or an external client can submit through an owner-created request protected by an expiring email code and an upload-only session. The owner reviews received submissions before starting reconciliation. See [secure client intake](../architecture/SyncrAI-Client-Intake.md). Inputs are uploaded or generated files: invoice PDFs, structured purchase orders, supplier master data, receiving records, and selected supplier emails. Live ERP, database, and email integrations are future extensions. Image-only documents and broad document-layout support can be added after the core workflow is demonstrated.

The first version produces reconciliation outcomes and recorded review decisions. Auto-clear means no reconciliation exception was detected under the applicable policy, with all required inputs and checks satisfied. It does not authorize payment, execute a payment, or update an ERP.

### Core demonstration

1. Ingest a synthetic batch and retain references to the original evidence.
2. Extract invoice fields and link each invoice to candidate purchase orders, suppliers, and receipts.
3. Run explicit checks for required evidence, supplier identity, price, quantity, and possible duplicates.
4. Automatically clear eligible cases; route failed or unresolved checks to review with an explanation.
5. Let a reviewer inspect evidence, record a decision, and see the resulting case history.

MVP 1 stretch scope includes suggested exception groups, scoped batch decisions, and CSV export. MVP 2 focuses on exception intelligence and decision compression. MVP 3 introduces human-approved reusable policy proposals and governed deterministic execution. These later-release capabilities are not MVP 1 requirements.

## Division of responsibility

| Responsibility | Proposed approach |
| --- | --- |
| Extract fields from an invoice or email | AI-assisted extraction with source references and validation |
| Match records | Exact identifiers first; AI may suggest ambiguous matches for review |
| Calculate differences and apply tolerances | Deterministic checks using explicit, versioned rules |
| Explain an exception | AI-generated summary grounded in the linked evidence and check results |
| Suggest common causes or groups | AI-assisted suggestions, validated against explicit grouping criteria |
| Approve an exception or activate a new rule | Human decision recorded with rationale and scope |

AI confidence alone is insufficient for auto-clearance. A supplier email describing a price change is supporting evidence, not automatic authorization to override a purchase order. An unresolved identity, missing required record, extraction ambiguity, or conflicting evidence keeps the case in review.

## Case outcomes and decisions

A case is **auto-cleared** only when required evidence is present, required fields and links are validated, and every applicable check passes under the configured rules. Otherwise, it is **awaiting review**, with failed checks distinguished from checks that could not run.

A reviewer may resolve an exception with a documented justification, reject the invoice, or request missing information and leave the case open. Human-resolved cases remain distinguishable from auto-cleared cases. New evidence or a changed rule requires reevaluation of affected checks; prior decisions remain in the history.

Each outcome should show the evidence used, relevant values, rule version, check results, and any human decision. Explanations should identify uncertainty rather than invent missing facts.

## Example scenario

A purchase order lists a unit price of $100. Three invoices from the same supplier list $105. A supplier email announces a price increase effective on a specified date.

xSyncrAI detects the price differences and links the email as a possible explanation. The cases remain exceptions unless an authorized business rule already permits the change. A reviewer can inspect whether the email applies to the specific items and dates and whether the organization has accepted the change.

If the MVP 1 grouping stretch feature is included, and the same decision applies to all three invoices, the reviewer may resolve them together. An invoice outside the effective period, with a different item, or with an additional quantity issue must be excluded or reviewed separately. The example demonstrates how one investigation may support several decisions without assuming that similar exceptions are equivalent.

## Grouping and rule suggestions

Grouping and scoped batch approval are MVP 1 stretch capabilities and an MVP 2 focus. Reusable policy suggestions belong to MVP 3.

A proposed review group should identify its shared cause, applicable supplier and items, effective dates, and common rule failures. The reviewer must be able to inspect every member, remove cases, and see cases that have additional unresolved issues. A group decision applies only to its stated scope; it cannot silently clear unrelated failures. Each affected case retains its own decision record.

Repeated approved decisions may later generate a suggested rule with explicit conditions and limits. Suggestions require human approval before activation and should be evaluated against historical examples, including counterexamples. A previous exception approval does not itself create a standing policy.

## Synthetic data and evaluation

Use synthetic business data only; exclude confidential employer records, real internal operational data, and proprietary production datasets. Generate linked invoices, purchase orders, supplier records, receipts, and emails with known ground truth. Include clean cases, price and quantity differences, duplicate invoices, missing purchase orders, ambiguous supplier names, and conflicting or incomplete evidence. Include cases that look similar but should not share a group decision.

Keep the ground-truth labels separate from the inputs the system can access. Reserve unseen scenarios for evaluation and avoid putting variations of the same underlying pricing event in both development and evaluation sets. Evaluate the reconciliation logic on validated structured inputs separately from the complete document-to-decision workflow so extraction failures can be distinguished from reconciliation failures.

| Question | Measure |
| --- | --- |
| Were fields extracted correctly? | Field-level accuracy, with identifiers and monetary values reported separately |
| Were model outputs structurally usable? | Structured-output validity rate, reported separately from factual accuracy |
| Were records linked correctly? | Link precision and recall, including ambiguous and unmatched cases |
| Were exceptions found? | Precision and recall by exception type |
| Were unsafe cases auto-cleared? | Incorrect auto-clears divided by all auto-cleared cases, reported with counts |
| How much work was eligible for automation? | Auto-cleared cases divided by all cases |
| Were groups valid? | Membership accuracy and cases incorrectly included in a shared decision |
| Did grouping reduce review work? | Review actions for grouped cases versus individual review, including group inspection and corrections |
| Could a reviewer verify the explanation? | Correct source references and support for material claims in a reviewed sample |
| Is evidence provenance complete? | Required values and material conclusions with valid source, method, uncertainty where relevant, and policy/run references divided by those requiring provenance |
| Did processing behave reliably? | End-to-end latency, retry counts, terminal failures, and whether one failed case leaves other cases processable |

For MVP 1, compare deterministic reconciliation alone with reconciliation plus AI-assisted investigation on the same cases. Add the grouping comparison only if the stretch feature is implemented; otherwise evaluate it in MVP 2. Define how ambiguous cases should be routed in the ground truth so the baseline is evaluated fairly. Report review-action reduction as a proxy for workload; claim time savings only if review time is actually measured.

Proposed acceptance conditions are that every outcome is traceable to evidence and check results, unresolved required checks prevent auto-clearance, and group approvals preserve individual case histories. Target zero incorrect auto-clears in the held-out demonstration set, while reporting the sample size and recognizing that this does not establish a production error rate. Numerical accuracy and workload targets remain to be agreed.

## Release direction and reporting

| Stage | Purpose | Scope boundary |
| --- | --- | --- |
| MVP 1 | Prove end-to-end procure-to-pay reconciliation | Existing core workflow; grouping, batch decisions, and CSV export are stretch |
| MVP 2 | Reduce human decisions through exception intelligence | Grouping, safe batch approval, common-cause hypotheses, and decision-compression metrics |
| MVP 3 | Convert approved patterns into governed automation | Policy proposals, explicit human activation, versioning, rollback, and configurable reconciliation |
| Longer-term platform | Support additional Business Packs and evidence-backed reporting | Reuse the core while validating each domain separately |

When grouping is evaluated, use Decision Compression Ratio = raw exceptions / human approval decisions on the same fixed cohort. Define the counting unit and resolution coverage, count partial or failed group handling, and report the underlying counts. A zero denominator is undefined, not an infinite improvement. Also report cases resolved per approval, individual reviews avoided, and inspection/correction effort so grouping does not hide work. Future decisions avoided after policy activation belongs to MVP 3 evaluation.

Business reporting is broader than the MVP 1 evaluation summary. Future report claims must trace through verified metrics, groups where relevant, cases, transactions, and source evidence. AI-generated root-cause statements remain hypotheses unless evidence establishes them. Report-claim grounding is a future reporting measure, not an implied MVP 1 deliverable.

## Deferred scope

- Payment execution and ERP write-back.
- Live enterprise connectors and organization-wide access management.
- Multi-currency reconciliation, tax treatment, and complex purchase-order allocation.
- MVP 3 policy proposals and governed activation are deferred from MVP 1. Silent AI policy changes remain prohibited across releases.
- Additional Business Packs and management reporting are future scope. Avoid a generic chatbot, unnecessary vector databases, or agent swarms without a demonstrated requirement.

## Decisions before implementation planning

1. **Project setting and constraints:** Is this a course prototype, portfolio demonstration, or product intended for operational use? What timeline and team capacity apply?
2. **MVP 1 stretch commitment:** The core demonstration is end-to-end procure-to-pay reconciliation. Decide whether capacity also permits grouping, scoped batch decisions, and CSV export; policy learning remains MVP 3.
3. **Review authority:** Who may resolve a pricing or quantity exception, and what evidence counts as authorization in the synthetic business scenario?
4. **Business rules:** What tolerances, receipt requirements, duplicate criteria, and invoice-date conventions apply? These need explicit examples and expected outcomes.
5. **Input complexity:** How many document layouts, invoice lines, suppliers, and exception combinations must the first version support?
6. **Acceptance targets:** What evaluation-set size and thresholds define a successful demonstration?

After these choices are settled, implementation planning can specify components, data structures, model choices, milestones, and test cases against a stable product scope.
