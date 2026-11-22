# xSyncrAI — Product Overview and Roadmap
Canonical product direction and release boundaries. Start with the short overview below; detailed platform direction follows.

## Start here

xSyncrAI helps accounts payable reviewers compare synthetic invoices with purchase orders, receipts, supplier records, and emails. Deterministic controls calculate differences; AI supports extraction and grounded explanations; humans resolve exceptions. Auto-clearance never authorizes payment.

MVP 1 core scope is the end-to-end procure-to-pay workflow plus secure client intake. CSV export, grouping, and batch decisions are stretch. MVP 2 adds exception intelligence; MVP 3 adds governed reusable policies. See the [feature table](SyncrAI-MVP1-Features.md) for release classification.

Current implementation: the application API, React/Material UI navigation shell, and credential-free LangGraph demo service are complete as independent scaffolds. Integration, persistence, accounts, intake, and business reconciliation remain planned; see the [task index](../../tasks/README.md).

**Purpose:** This is the source-of-truth context for SyncrAI. Give this file to teammates or AI assistants so future planning, coding, and design stays aligned with the product vision.

## MVP decision criteria: simplicity, cost, and ease of integration

Every MVP scope and design decision should account for three priorities:

- **Simplicity:** deliver the smallest complete procure-to-pay flow: intake, validation/correction, reconciliation, exception review, and traceable decisions. Keep supported formats and layouts narrow, use explicit rules and exact identifiers first, and keep the review experience straightforward. Prefer existing components and the simplest implementation that meets agreed requirements. New abstractions, dependencies, configuration, and automation need a concrete MVP use case. Preserve required security, evidence provenance, and human decision controls. Release classifications remain governed by the [feature table](SyncrAI-MVP1-Features.md).
- **Cost:** make operating costs visible and bounded. Use deterministic parsing and checks where suitable; reserve model calls for interpretation and grounded explanations. Plan limits for input size, model calls, output tokens, retries, and reruns, with a clear review/fallback outcome when a limit is reached. Reuse valid prior extraction/results when evidence and relevant processing versions are unchanged, while preserving run history.

- **Ease of integration:** make it straightforward to supply evidence and connect the existing frontend, application API, and workflow service. Use documented HTTP contracts and supported file schemas, with sample requests/files, explicit required fields, clear validation errors, and concise setup instructions. Keep source-specific mappings at the intake boundary so reconciliation can operate on normalized evidence. Evaluate integration effort through time to first successful supported import or API call, required configuration, and custom mapping work. MVP 1 uses the agreed file-based intake and internal service contracts; live ERP/accounting connectors remain outside its scope.

The MVP cost model should separate fixed environment costs (application/workflow hosting, database, and baseline storage) from usage costs (model input/output tokens, paid extraction/OCR where used, incremental storage, email, and network transfer). Track development/demo spending separately from an estimated hosted operating scenario; local execution does not establish hosted cost.

For a stated period and workload:

`total operating cost = fixed environment cost + model/extraction cost + other usage cost`

Report cost per processed invoice, including its share of supporting-document processing, failed attempts, and reruns; also report cost per resolved case and the unresolved-case count. Record document/page volumes, model/provider and pricing date, token usage, retry/rerun rates, and latency so estimates can be compared with measured runs. Track reviewer time separately to assess whether automation saves effort. Distinguish estimated costs from actual billed spending.

Before selecting paid services or expanding supported inputs, state the expected demo/monthly volume, spending ceiling, target unit cost, and what happens when the budget is exhausted. These amounts, provider choices, and any customer pricing remain open decisions; this principle does not establish a subscription or per-invoice selling price. New features should explain their user benefit, added complexity, expected cost impact, and integration effort before joining MVP scope.

### Potential messaging integrations: Slack and WhatsApp

Evaluate these as optional integration candidates, not additional MVP 1 core commitments. The initial experiment should send a short status notification with a link back to the authenticated application, such as “Batch ready: 3 cases need review.” Keep document intake, evidence access, and reviewer decisions in their existing application flows. Avoid sending invoice contents or access codes into shared conversations.

| Candidate | Initial use case | Simplicity and cost considerations |
| --- | --- | --- |
| Slack | Notify an internal review channel when processing finishes or cases need attention. | A Slack app with an incoming webhook can post JSON messages to a selected channel. This is the recommended first experiment if target reviewers already use Slack. Account for workspace installation/approval, secret configuration, existing workspace plan constraints, and delivery operations; do not assume the whole integration is free. |
| WhatsApp Business Platform | Notify an opted-in client about a status update or missing information, with a link to the existing application flow. | Validate business/phone onboarding, recipient consent, template requirements and customer-service-window rules before selecting a flow. Estimate delivered-message costs using recipient markets, message categories, volumes, applicable free windows, and any provider fees. Prioritize only if target clients prefer WhatsApp enough to justify the additional setup. |

Use a narrow notification payload and a channel-specific sender rather than building a general messaging platform. Notification failure must not block reconciliation or change a case decision. Evaluate delivery reliability, duplicate notifications, time to first successful notification, setup effort, and cost per notified batch. Bidirectional chat, conversational document uploads, and chat-based approvals require a separate scope decision covering identity, organization boundaries, evidence handling, and audit history.

Select a channel after confirming the intended users, notification trigger, expected volume, available test workspace/business account, and budget. No channel is selected or implemented by this assessment.

Research sources checked November 7, 2026: [Slack incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) and [WhatsApp Business Platform pricing](https://business.whatsapp.com/products/platform-pricing). Recheck provider setup requirements and rates when planning implementation; no fixed message rate is assumed here.

# 1. Product Identity

**xSyncrAI** is an AI-native business reconciliation, exception-management, and evidence-backed reporting platform.

**One-sentence definition:**  
xSyncrAI connects business evidence from multiple sources, automatically handles deterministic cases, compresses repetitive exceptions into a small number of human decisions, learns from approved resolutions through governed policies, and produces traceable business reports.

# 2. Mission

xSyncrAI reduces repetitive investigation and decision-making while preserving human control over consequential decisions.

> **Automate the obvious. Group the repetitive. Escalate the ambiguous. Ask humans only for decisions that matter.**

> **Rules handle certainty. AI handles ambiguity. Humans review and approve consequence.**

The system should do as much work as possible before asking a human for attention.

# 3. Problem

Business information is fragmented across PDFs, images, spreadsheets, emails, ERP exports, databases, APIs, JSON, forms, CRM exports, and operational systems.

Finance, procurement, operations, and related teams often need to compare records, investigate discrepancies, find supporting evidence, resolve repeated exceptions, and turn those results into reports.

A typical procure-to-pay example may involve:
- an invoice
- a purchase order
- a goods receipt
- supplier master data
- a supplier pricing-change email

Today, a human may need to manually find and reconcile all of this evidence before making a decision.

# 4. Product Vision

xSyncrAI is **not** an invoice-only application.

Procure-to-pay is the first complete **Business Pack** used to prove the platform.

The reusable platform core should eventually provide:
- multi-source ingestion
- normalization
- evidence provenance
- entity resolution
- evidence linking
- configurable reconciliation
- deterministic policy execution
- AI reasoning for ambiguity
- exception routing
- exception grouping
- human review and approval
- audit history
- governed reusable policies
- evidence-backed reporting

Future Business Packs may include:
- Expense ↔ Receipt ↔ Policy
- Inventory Count ↔ ERP Balance
- Sales Order ↔ Shipment
- Quote ↔ Invoice
- Bank Transaction ↔ Ledger
- Contract ↔ Billing
- Timesheet ↔ Schedule

These are future directions, not MVP 1 commitments.

# 5. High-Level Architecture

```text
BUSINESS SOURCES
PDF / Image / Excel / CSV / Email / API / DB / ERP / JSON
        ↓
UNIVERSAL INGESTION
        ↓
NORMALIZED EVIDENCE LAYER
        ↓
ENTITY RESOLUTION + EVIDENCE LINKING
        ↓
┌────────────────────────────┬────────────────────────────┐
│ DETERMINISTIC CONTROLS     │ AI REASONING               │
│ exact matching             │ ambiguous identity         │
│ arithmetic                 │ semantic interpretation    │
│ tolerances                 │ exception similarity       │
│ required evidence          │ root-cause hypotheses      │
│ policy execution           │ explanation/reporting      │
└───────────────┬────────────┴───────────────┬────────────┘
                ↓
          DECISION ENGINE
                ↓
      AUTO-CLEAR / REVIEW / ESCALATE
                ↓
         EXCEPTION COMPRESSION
                ↓
          HUMAN REVIEW + APPROVAL
                ↓
   REUSABLE POLICY / LEARNED RESOLUTION
                ↓
 EXCEPTION INTELLIGENCE + BUSINESS REPORTING
                ↓
             AUDIT TRAIL
```

# 6. Multi-Source Ingestion Philosophy

xSyncrAI is evidence-centric, not document-centric.

Use the right tool for each source:
- PDF / image / scan → multimodal AI extraction + validation
- CSV / Excel → deterministic parser + schema mapping
- JSON / API → deterministic parsing
- Database → query / connector layer
- ERP export → source adapter + schema mapping
- Email → structured metadata plus AI only where semantic interpretation is needed

Every important value should retain provenance to its original source.

# 7. Evidence Layer

xSyncrAI should connect related business evidence instead of treating each file independently.

Example:

```text
Supplier
   ↕
Purchase Order
   ↕
Goods Receipt
   ↕
Invoice
   ↕
Supplier Email / Contract
   ↕
Downstream record
```

Each important field or conclusion should preserve:
- source
- evidence reference
- extraction/matching method
- uncertainty when relevant
- policy version
- decision history

# 8. Deterministic Controls vs AI

## Deterministic logic handles
- exact IDs
- arithmetic
- required fields
- tolerances
- duplicates
- thresholds
- known comparison rules
- policy execution

## AI handles
- ambiguous supplier identity
- unstructured document interpretation
- semantic evidence such as emails
- exception similarity
- explanations
- possible root-cause patterns
- policy suggestion drafting
- management narrative generation

AI should not replace deterministic logic where ordinary code is more reliable.

## User-configurable exception handling and guardrails

MVP 1 should give authorized owners a simple settings form to configure how the agentic pipeline handles supported errors and business exceptions before analysis. Use predefined conditions and actions rather than a general workflow builder. Settings should cover required evidence, allowed business tolerances, ambiguity handling, and recovery actions: request correction or more information, require human review, stop affected processing, or retry transient technical failures within a system-enforced limit.

For example: “missing receipt → request more information,” “ambiguous supplier → human review,” and a bounded retry count for transient model errors. Retrying a technical failure must not clear a business discrepancy. Unknown errors, conflicting instructions, and exhausted retries must produce explicit unresolved or failed outcomes with reasons; AI must not invent values, assume missing evidence, or guess that a failed check passed.

Optional explanatory instructions can guide AI interpretation, but structured controls take precedence. Configuration cannot bypass organization isolation, evidence traceability, mandatory checks, system spending/retry ceilings, or the prohibition on payment authorization. Validate settings before a run and show their effective defaults. Freeze the configuration and version with the analysis input; record the triggering exception, rule applied, recovery action, and outcome in history. Setting changes require a new run rather than rewriting earlier results. Enforce controls in application/workflow code and validate model outputs against them; a prompt alone is not a guardrail.

This is a product requirement requiring implementation planning and verification, not a claim of delivered functionality. Bounded user-authored settings belong to MVP 1; AI-generated reusable policy suggestions and a general policy editor remain later-release work.

# 9. Human Role

Humans are a scarce approval resource.

Humans should mainly:
- review consequential or ambiguous exceptions
- approve or reject recommendations
- approve grouped decisions when safe
- approve reusable rule/policy proposals

Humans should generally not need to:
- manually extract data
- search across files
- calculate discrepancies
- review clean cases
- resolve equivalent exceptions one-by-one
- rebuild the same report manually

# 10. Exception Compression

A major product direction is reducing the number of safe human decisions required.

Instead of:

```text
47 exceptions
→ 47 human reviews
```

Target:

```text
47 exceptions
→ identify shared cause / evidence / resolution
→ 5 decision groups
→ 5 human approvals
```

Example:

```text
18 invoices
Same supplier
Same effective date
Same price-change notice
Same discrepancy pattern

Suggested resolution:
Apply validated supplier price change

[Approve 18]
```

Grouping must only happen when cases are sufficiently equivalent for safe bulk treatment.

# 11. Human-to-Policy Learning

Repeated approved resolutions can become candidates for reusable deterministic rules.

```text
Repeated approved resolution
        ↓
Pattern detected
        ↓
AI proposes reusable rule
        ↓
Human approves
        ↓
Versioned deterministic policy
        ↓
Future equivalent cases no longer require review
```

Governance principle:

> **AI proposes. Human approves. Deterministic rules execute.**

AI must never silently change business policy.

# 12. Exception Intelligence

xSyncrAI should eventually identify patterns across many cases.

Example:

```text
23 price exceptions
↓
18 same supplier
↓
17 same SKU family
↓
all begin after Oct 1
↓
linked supplier pricing email
```

The system may produce an evidence-backed **root-cause hypothesis**, not an unsupported fact.

# 13. Evidence-Backed Reporting

Reporting is part of the broader vision.

Potential audiences:
- CFO / finance leadership
- procurement
- AP analysts
- operations
- audit / controls

The reporting rule is:

> **The report should be able to defend every important sentence.**

Example:

```text
Report claim
→ metric
→ exception groups
→ cases
→ transactions
→ source evidence
```

Reports should be grounded in verified metrics and evidence, not generic AI summaries.

# 14. Product Roadmap

## MVP 1 — Procure-to-Pay POC

**Goal:** Prove the complete end-to-end workflow with synthetic data.

**Phase 1:** Deliver foundations and secure direct/client intake, including expiring email-code verification, upload-only sessions, owner inbox, revocation, and server-side file/access controls. This is required MVP 1 scope. See the [Phase 1 plan](../delivery/xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake).

Core scope:
- secure client upload requests with expiring verification codes, request-scoped access, and owner intake review
- batch intake
- invoice extraction
- field validation / correction
- supplier resolution
- invoice-to-PO matching
- purchase-order / receipt / supplier evidence linking
- deterministic price and quantity checks
- arithmetic validation
- missing evidence detection
- duplicate detection
- auto-clear eligible cases
- exception queue
- case review workspace
- grounded AI explanation
- human review / decision
- case history
- rerun after corrections
- synthetic evaluation dataset
- evaluation against known ground truth

Current technical direction (updated October 25, 2026):
- React frontend with Material UI
- FastAPI application API
- FastAPI + LangGraph workflow service
- background workers
- PostgreSQL
- persistent evidence storage

MVP 1 stretch:
- suggested exception groups
- scoped batch decisions / approvals
- CSV export

**Important:** Auto-clear means no reconciliation exception was detected under the applicable policy. It does **not** authorize payment.

## MVP 2 — Exception Intelligence

**Goal:** Reduce human decisions.

Potential capabilities:
- broader structured-input support
- stronger evidence linking
- exception grouping
- safe batch approval
- common-cause detection
- root-cause hypotheses
- decision-compression metrics

Primary question:

> Can xSyncrAI transform many raw exceptions into a much smaller number of safe human decisions?

## MVP 3 — Reusable Automation

**Goal:** Turn repeated approved decisions into governed deterministic automation.

Potential capabilities:
- repeated-resolution pattern detection
- reusable rule suggestions
- natural-language policy proposals
- human policy approval
- policy versioning
- rollback / auditability
- configurable reconciliation engine

## Final Vision

```text
Multi-source evidence
        ↓
Reusable Business Packs
        ↓
Deterministic controls + AI reasoning
        ↓
Exception compression
        ↓
Minimal human approvals
        ↓
Approved patterns become reusable policy
        ↓
Evidence-backed reporting
```

The final platform should support multiple business workflows without rewriting the core engine for every domain.

# 15. Evaluation Strategy

Do not evaluate xSyncrAI only on extraction accuracy.

Measure:
- extraction accuracy
- structured-output validity
- reconciliation correctness
- exception precision / recall
- false auto-clear rate
- unsafe auto-clear count
- raw exceptions
- human decisions required
- cases resolved per approval
- individual reviews avoided
- future decisions avoided after an approved policy
- evidence traceability completeness
- report-claim grounding
- latency / retries / failure isolation

## Decision Compression Ratio

```text
Decision Compression Ratio
=
Raw Exceptions / Human Approval Decisions
```

Example:

```text
48 raw exceptions
6 human decisions
→ 8× decision compression
```

# 16. Synthetic Data Policy

Use synthetic business data only.

Do not use:
- confidential employer data
- real internal operational data
- private credentials
- proprietary production datasets

Synthetic scenarios can include:
- clean transactions
- price mismatches
- quantity mismatches
- duplicate invoices
- missing purchase orders
- ambiguous supplier names
- conflicting records
- missing fields
- arithmetic errors
- supplier pricing-change communications
- repeated exception patterns

# 17. Non-Goals

Do not turn xSyncrAI into a generic “AI does everything” platform.

Avoid:
- generic chatbot-first design
- unnecessary vector DBs
- multi-agent swarms for novelty
- AI doing deterministic math
- AI silently approving consequential exceptions
- AI silently changing policy
- claiming auto-clear means payment approval
- unsupported “production-ready” claims
- claiming one generic workflow automatically works for every industry

The core may be reusable, but Business Packs require domain-specific controls and validation.

# 18. Preferred Terminology

- **auto-clear** = no reconciliation exception detected under the applicable policy
- **review required** = human judgment or confirmation is needed
- **exception group / decision unit** = sufficiently equivalent cases grouped for one possible human decision
- **Business Pack** = domain-specific configuration and logic built on the reusable core
- **evidence-backed report** = important report claims can be traced to structured data and source evidence
- **policy proposal** = suggested rule that is inactive until human approval
- **human approval** = governance over consequential decisions; not necessarily payment authorization

Avoid:
- “AI approves invoices”
- “AI pays invoices”
- “100% accurate”
- “fully autonomous”
- “replaces finance staff”
- “works for every business automatically”

# 19. Team Contribution Model

## Business / Product / Domain
- workflow definition
- reconciliation semantics
- financial materiality
- exception design
- automation boundaries
- synthetic scenarios
- evaluation metrics
- reporting requirements
- reviewer UX

## Software Engineering
- ingestion adapter architecture
- backend / API
- evidence model
- data persistence
- service boundaries
- async processing
- rule-engine abstraction
- exception-grouping infrastructure
- policy versioning
- AI tool orchestration
- observability
- deployment

Both sides meet in the **decision layer**.

# 20. Instructions for AI Assistants

When using this file as context:

1. Treat it as the canonical product direction unless explicitly overridden.
2. Preserve the separation between deterministic controls, AI reasoning, and human approval.
3. Do not redesign xSyncrAI as a generic chatbot.
4. Do not make the entire product invoice-only; procure-to-pay is the first Business Pack.
5. Prefer minimal human interaction.
6. Prefer safe exception grouping when justified.
7. Never let AI silently activate business policies.
8. Keep important outputs traceable to evidence.
9. Keep reporting grounded in verified structured data.
10. Do not weaken controls just to increase automation.
11. Distinguish what is required now from future extensibility.
12. Do not implement future roadmap items inside MVP 1 unless explicitly requested.
13. Do not claim capabilities that have not been implemented or evaluated.

# 21. Short Team Alignment Version

## What are we building now?

A procure-to-pay reconciliation POC that connects invoice evidence, runs deterministic checks, uses AI for ambiguity and explanation, auto-clears eligible cases, and sends true exceptions to a reviewer.

## What makes the broader product more interesting?

It progressively reduces human work by grouping equivalent exceptions, converting repeated approved resolutions into governed deterministic policies, and automatically generating evidence-backed reports.

## What does it become eventually?

A reusable business evidence and decision platform where procure-to-pay is the first Business Pack, not the entire product.

# Final Product Principle

> **xSyncrAI should make the system do the work and make the human make only the decisions that matter.**

## MVP 1 scope addition: secure client intake

Clients may submit synthetic documents directly to an owner-designated intake request using an expiring invitation and email verification code. This adds a restricted external uploader, not a general client portal or approval role. The [client-intake specification](../architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake) defines proposed lifetimes, server-side enforcement, file controls, and acceptance cases.

## Local delivery tracking and accounts

The project name is xSyncrAI. Track implementation in the [MVP 1 backlog](../delivery/xSyncrAI-MVP1-Backlog.md) using xSyncrAI-prefixed IDs. MVP 1 implementation phases are distinct from later MVP 2/MVP 3 releases. Local code delivery uses Mailpit with real generated expiring codes. Owner registration/email verification and organization creation are a proposed onboarding path to settle in xSyncrAI-009; clients use request-scoped links and do not create general accounts. See [account access](../architecture/xSyncrAI-Accounts-and-Intake.md#owner-accounts).

## MVP 1 operating details and open decisions

The following details consolidate the former project-concept document. Proposed conventions and acceptance targets remain proposals; the [business scenarios](xSyncrAI-MVP1-Business-Scenarios.md) supply concrete expected outcomes.

### Proposed first-version boundary

For MVP 1, the unit of work is an invoice case, including its line items, linked evidence, check results, and review history. The initial scenario assumes one organization, one currency, and invoices referencing one purchase order each. Partial receipts may create quantity exceptions; complex allocations across multiple purchase orders are deferred.

All business inputs must be synthetic. An internal user can upload directly, or an external client can submit through an owner-created request protected by an expiring email code and an upload-only session. The owner reviews received submissions before starting reconciliation. See [secure client intake](../architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake). Inputs are uploaded or generated files: invoice PDFs, structured purchase orders, supplier master data, receiving records, and selected supplier emails. Live ERP, database, and email integrations are future extensions. Image-only documents and broad document-layout support can be added after the core workflow is demonstrated.

The first version produces reconciliation outcomes and recorded review decisions. Auto-clear means no reconciliation exception was detected under the applicable policy, with all required inputs and checks satisfied. It does not authorize payment, execute a payment, or update an ERP.

#### Core demonstration

1. Ingest a synthetic batch and retain references to the original evidence.
2. Extract invoice fields and link each invoice to candidate purchase orders, suppliers, and receipts.
3. Run explicit checks for required evidence, supplier identity, price, quantity, and possible duplicates.
4. Automatically clear eligible cases; route failed or unresolved checks to review with an explanation.
5. Let a reviewer inspect evidence, record a decision, and see the resulting case history.

MVP 1 stretch scope includes suggested exception groups, scoped batch decisions, and CSV export. MVP 2 focuses on exception intelligence and decision compression. MVP 3 introduces human-approved reusable policy proposals and governed deterministic execution. These later-release capabilities are not MVP 1 requirements.

### Case outcomes and decisions

A case is **auto-cleared** only when required evidence is present, required fields and links are validated, and every applicable check passes under the configured rules. Otherwise, it is **awaiting review**, with failed checks distinguished from checks that could not run.

A reviewer may resolve an exception with a documented justification, reject the invoice, or request missing information and leave the case open. Human-resolved cases remain distinguishable from auto-cleared cases. New evidence or a changed rule requires reevaluation of affected checks; prior decisions remain in the history.

Each outcome should show the evidence used, relevant values, rule version, check results, and any human decision. Explanations should identify uncertainty rather than invent missing facts.

### Example scenario

A purchase order lists a unit price of $100. Three invoices from the same supplier list $105. A supplier email announces a price increase effective on a specified date.

xSyncrAI detects the price differences and links the email as a possible explanation. The cases remain exceptions unless an authorized business rule already permits the change. A reviewer can inspect whether the email applies to the specific items and dates and whether the organization has accepted the change.

If the MVP 1 grouping stretch feature is included, and the same decision applies to all three invoices, the reviewer may resolve them together. An invoice outside the effective period, with a different item, or with an additional quantity issue must be excluded or reviewed separately. The example demonstrates how one investigation may support several decisions without assuming that similar exceptions are equivalent.

### Synthetic data and evaluation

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

### Decisions before implementation planning

1. **Project setting and constraints:** Is this a course prototype, portfolio demonstration, or product intended for operational use? What timeline and team capacity apply?
2. **MVP 1 stretch commitment:** The core demonstration is end-to-end procure-to-pay reconciliation. Decide whether capacity also permits grouping, scoped batch decisions, and CSV export; policy learning remains MVP 3.
3. **Review authority:** Who may resolve a pricing or quantity exception, and what evidence counts as authorization in the synthetic business scenario?
4. **Business rules:** What tolerances, receipt requirements, duplicate criteria, and invoice-date conventions apply? These need explicit examples and expected outcomes.
5. **Input complexity:** How many document layouts, invoice lines, suppliers, and exception combinations must the first version support?
6. **Acceptance targets:** What evaluation-set size and thresholds define a successful demonstration?

Resolve these open product decisions in the relevant backlog stories before implementing the affected business behavior.
