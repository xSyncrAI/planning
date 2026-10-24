# SyncrAI — Project Concept

Status: working concept for refinement before implementation planning. The scope below is a proposal; unresolved choices are listed at the end.

## Product thesis

SyncrAI is an AI-assisted reconciliation and exception review system. It brings together related business records, checks them against explicit rules, and gives reviewers an evidence-backed explanation of discrepancies. Its central hypothesis is that teams can reduce both manual investigation and repeated decisions while preserving human control over exceptions.

The long-term concept supports information spread across documents, spreadsheets, emails, ERP exports, databases, and APIs. The proposed first version focuses on accounts payable invoice reconciliation using synthetic procure-to-pay data.

## User and problem

The primary user is an accounts payable analyst who must determine whether an invoice is consistent with its purchase order, receiving records, and supplier information. A procurement reviewer may help resolve pricing or supplier questions.

Today’s workflow, as hypothesized for this project, requires the reviewer to gather evidence, match related records, compare values, investigate discrepancies, and document a decision. Several invoices may require nearly identical investigations because they share a pricing event or another common cause. These assumptions should be validated through workflow examples or user feedback rather than treated as established research findings.

SyncrAI should help a reviewer answer:

- Which records belong to this invoice, and how certain is that match?
- Which checks passed, failed, or could not be completed?
- What evidence explains the discrepancy, and what remains unresolved?
- Can several exceptions be reviewed together under the same decision?

## Proposed first-version boundary

The unit of work is an invoice case, including its line items, linked evidence, check results, and review history. The initial scenario assumes one organization, one currency, and invoices referencing one purchase order each. Partial receipts may create quantity exceptions; complex allocations across multiple purchase orders are deferred.

Inputs are uploaded or generated files: invoice PDFs, structured purchase orders, supplier master data, receiving records, and selected supplier emails. Live ERP, database, and email integrations are future extensions. Image-only documents and broad document-layout support can be added after the core workflow is demonstrated.

The first version produces reconciliation outcomes and recorded review decisions. Clearing a case means it satisfies the configured reconciliation checks; it does not authorize payment, execute a payment, or update an ERP.

### Core demonstration

1. Ingest a synthetic batch and retain references to the original evidence.
2. Extract invoice fields and link each invoice to candidate purchase orders, suppliers, and receipts.
3. Run explicit checks for required evidence, supplier identity, price, quantity, and possible duplicates.
4. Automatically clear eligible cases; route failed or unresolved checks to review with an explanation.
5. Let a reviewer inspect evidence, record a decision, and see the resulting case history.

Exception grouping is a proposed differentiator to add once individual-case reconciliation works. Reusable rule suggestions are a later extension, subject to the project’s timeline.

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

SyncrAI detects the price differences and links the email as a possible explanation. The cases remain exceptions unless an authorized business rule already permits the change. A reviewer can inspect whether the email applies to the specific items and dates and whether the organization has accepted the change.

If the same decision applies to all three invoices, the reviewer may resolve them together. An invoice outside the effective period, with a different item, or with an additional quantity issue must be excluded or reviewed separately. The example demonstrates how one investigation may support several decisions without assuming that similar exceptions are equivalent.

## Grouping and rule suggestions

A proposed review group should identify its shared cause, applicable supplier and items, effective dates, and common rule failures. The reviewer must be able to inspect every member, remove cases, and see cases that have additional unresolved issues. A group decision applies only to its stated scope; it cannot silently clear unrelated failures. Each affected case retains its own decision record.

Repeated approved decisions may later generate a suggested rule with explicit conditions and limits. Suggestions require human approval before activation and should be evaluated against historical examples, including counterexamples. A previous exception approval does not itself create a standing policy.

## Synthetic data and evaluation

Generate linked invoices, purchase orders, supplier records, receipts, and emails with known ground truth. Include clean cases, price and quantity differences, duplicate invoices, missing purchase orders, ambiguous supplier names, and conflicting or incomplete evidence. Include cases that look similar but should not share a group decision.

Keep the ground-truth labels separate from the inputs the system can access. Reserve unseen scenarios for evaluation and avoid putting variations of the same underlying pricing event in both development and evaluation sets. Evaluate the reconciliation logic on validated structured inputs separately from the complete document-to-decision workflow so extraction failures can be distinguished from reconciliation failures.

| Question | Measure |
| --- | --- |
| Were fields extracted correctly? | Field-level accuracy, with identifiers and monetary values reported separately |
| Were records linked correctly? | Link precision and recall, including ambiguous and unmatched cases |
| Were exceptions found? | Precision and recall by exception type |
| Were unsafe cases auto-cleared? | Incorrect auto-clears divided by all auto-cleared cases, reported with counts |
| How much work was eligible for automation? | Auto-cleared cases divided by all cases |
| Were groups valid? | Membership accuracy and cases incorrectly included in a shared decision |
| Did grouping reduce review work? | Review actions for grouped cases versus individual review, including group inspection and corrections |
| Could a reviewer verify the explanation? | Correct source references and support for material claims in a reviewed sample |

Compare three configurations on the same cases: deterministic reconciliation alone, reconciliation with AI-assisted investigation, and reconciliation with AI-assisted grouping. Define how ambiguous cases should be routed in the ground truth so the baseline is evaluated fairly. Report review-action reduction as a proxy for workload; claim time savings only if review time is actually measured.

Proposed acceptance conditions are that every outcome is traceable to evidence and check results, unresolved required checks prevent auto-clearance, and group approvals preserve individual case histories. Target zero incorrect auto-clears in the held-out demonstration set, while reporting the sample size and recognizing that this does not establish a production error rate. Numerical accuracy and workload targets remain to be agreed.

## Deferred scope

- Payment execution and ERP write-back.
- Live enterprise connectors and organization-wide access management.
- Multi-currency reconciliation, tax treatment, and complex purchase-order allocation.
- Autonomous policy changes or rules learned and activated without approval.
- General-purpose reconciliation across unrelated business processes.

## Decisions before implementation planning

1. **Project setting and constraints:** Is this a course prototype, portfolio demonstration, or product intended for operational use? What timeline and team capacity apply?
2. **Primary contribution:** Is success mainly explainable reconciliation, fewer decisions through grouping, or reusable rule suggestions? Choose one primary demonstration.
3. **Review authority:** Who may resolve a pricing or quantity exception, and what evidence counts as authorization in the synthetic business scenario?
4. **Business rules:** What tolerances, receipt requirements, duplicate criteria, and invoice-date conventions apply? These need explicit examples and expected outcomes.
5. **Input complexity:** How many document layouts, invoice lines, suppliers, and exception combinations must the first version support?
6. **Acceptance targets:** What evaluation-set size and thresholds define a successful demonstration?

After these choices are settled, implementation planning can specify components, data structures, model choices, milestones, and test cases against a stable product scope.
