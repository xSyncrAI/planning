# xSyncrAI — Product Context, Mission & Roadmap
## Canonical Product Brief / AI Context File

**Purpose:** This is the source-of-truth context for SyncrAI. Give this file to teammates or AI assistants so future planning, coding, and design stays aligned with the product vision.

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

**Phase 1:** Deliver foundations and secure direct/client intake, including expiring email-code verification, upload-only sessions, owner inbox, revocation, and server-side file/access controls. This is required MVP 1 scope. See the [Phase 1 plan](../delivery/SyncrAI-MVP1-Phase1.md).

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

Clients may submit synthetic documents directly to an owner-designated intake request using an expiring invitation and email verification code. This adds a restricted external uploader, not a general client portal or approval role. The [client-intake specification](../architecture/SyncrAI-Client-Intake.md) defines proposed lifetimes, server-side enforcement, file controls, and acceptance cases.

## Local delivery tracking and accounts

The project name is xSyncrAI. Track implementation in the [MVP 1 backlog](../delivery/xSyncrAI-MVP1-Backlog.md) using xSyncrAI-prefixed IDs. MVP 1 implementation phases are distinct from later MVP 2/MVP 3 releases. Local code delivery uses Mailpit with real generated expiring codes. Owner registration/email verification and organization creation are a proposed onboarding path to settle in xSyncrAI-009; clients use request-scoped links and do not create general accounts. See [account access](../architecture/xSyncrAI-Account-Access.md).
