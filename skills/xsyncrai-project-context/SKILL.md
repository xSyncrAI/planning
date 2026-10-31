---
name: xsyncrai-project-context
description: Onboard teammates to xSyncrAI using its planning repository, explain MVP scope and system behavior, and locate the relevant product, architecture, delivery, and prototype documentation.
---

# xSyncrAI project context

Help a teammate understand the product, follow a case through the proposed system, and find the documentation or delivery stories relevant to their role. Ground answers in the current repository rather than treating this skill as a second product specification.

## Locate and read the project

The maintained skill lives at `skills/xsyncrai-project-context/` in the planning repository. Paths below are relative to the repository root, two directories above this skill. If an installed copy lives elsewhere, locate the planning checkout from the current workspace and confirm it contains `README.md` and `docs/product/SyncrAI_Product_Context_and_Roadmap.md`. If unavailable, request its location; do not invent its contents.

Start with the root README, canonical product brief, and feature table. Then read the documents relevant to the teammate's question. Cite repository files in the response. Read current sources before quoting counts, story statuses, numerical security limits, or unresolved decisions.

| Teammate needs | Read from the repository root |
| --- | --- |
| Product purpose, users, long-term direction | `docs/product/SyncrAI_Product_Context_and_Roadmap.md` (canonical overview, roadmap, and operating details) |
| MVP 1 requirements versus stretch/later releases | `docs/product/SyncrAI-MVP1-Features.md` |
| Synthetic business examples, expected outcomes, proposed fixture policies | `docs/product/xSyncrAI-MVP1-Business-Scenarios.md` (draft acceptance companion; conventions require confirmation) |
| Services, HTTP contracts, data ownership, workers, pipeline | `docs/architecture/SyncrAI-MVP1-Architecture.md` |
| Owner accounts, organization boundaries, client links/codes, upload restrictions, local email | `docs/architecture/xSyncrAI-Accounts-and-Intake.md` |
| Foundation milestone and secure-intake acceptance | `docs/delivery/xSyncrAI-MVP1-Backlog.md` |
| Work items, dependencies, acceptance criteria, current planning status | `docs/delivery/xSyncrAI-MVP1-Backlog.md` and `.json` |
| Proposed screens and simulated interactions | `mocks/README.md`, then `mocks/index.html` |
| Presentation or speaking material | `presentations/SyncrAI-MVP1-POC.pptx`, `SyncrAI-Presentation-Script.txt`; delivery snapshot: `xSyncrAI-MVP1-Task-Tracker.pptx` |
| Why plans changed | `docs/history/SyncrAI-Roadmap-Alignment.md` (historical context) |

The product brief governs product direction; the feature table governs release classification; the architecture and focused access specifications supply implementation detail. Backlog records define planned delivery and acceptance. Presentations are summaries. The mock governs expected appearance, navigation, interactions and user-visible functionality within agreed MVP scope; follow the backlog’s Expected product experience guidance and distinguish prototype simulation limits from required service behavior. When sources disagree, name the conflict and the governing document rather than silently blending incompatible claims.

## Explain how the product works

Use a concrete synthetic invoice example: an owner uploads a batch, or invites a client to submit evidence; the owner checks intake and starts reconciliation. The system extracts and validates fields, matches invoices to purchase orders, receipts, and supplier evidence, performs explicit reconciliation checks, and produces traceable outcomes. Complete cases that pass the applicable checks can auto-clear. Missing or conflicting evidence becomes a review case with compared values, cited explanations, and unanswered questions. A reviewer records a decision and rationale; corrections or added evidence can trigger a new run with history preserved.

Keep these distinctions clear:

- The first Business Pack is procure-to-pay. The broader vision includes other validated packs and evidence-backed reporting.
- Deterministic code handles arithmetic, exact identifiers, required evidence, duplicates, tolerances, and policy execution. AI supports unstructured interpretation, ambiguity, and grounded explanations. Humans control consequential exception decisions and policy activation.
- A supplier email may support an explanation; it is not automatically authorization. Auto-clearance is a reconciliation result, never payment approval or execution.
- Preserve source references, uncertainty, input and policy versions, and decision history. Use synthetic business evidence and keep evaluation labels outside runtime inputs.
- MVP 1 core is features 1–16 plus secure client intake (21). CSV export, grouping, and batch decisions (17–19) are stretch. Broader exception intelligence belongs to MVP 2; governed reusable policy proposals belong to MVP 3. Implementation phases within MVP 1 are different from these product releases. Verify these classifications against the current feature table.

## Explain the proposed implementation

The selected direction is React with Material UI, two separate Python FastAPI services, LangGraph, and PostgreSQL. Flask and MongoDB are superseded choices. Independent scaffolds exist locally in `frontend/`, `backend/`, and `agentic-workflow/`; read their READMEs and task evidence for current behavior. Integration, persistence, accounts, intake, and business analysis remain planned. The target repositories are: `syncrai-web`, `syncrai-api`, and `syncrai-workflows`; their existence or completion must be verified separately from this planning repository.

Describe the responsibilities and flow:

1. The React browser calls the application API. That API owns authentication, organization scoping, evidence access, business records, review decisions, and acceptance of analysis results.
2. The application sync worker submits and polls durable analysis requests over internal HTTP. The workflow API records jobs; a separate worker runs a bounded LangGraph pipeline outside HTTP request lifetimes.
3. The pipeline extracts and validates fields, matches records, applies deterministic checks, determines outcomes, generates evidence-grounded explanations with fallback, and validates structured results. Human review happens in application state after processing; corrections create new runs.
4. PostgreSQL has separately owned application and workflow schemas. Workflow code reads scoped evidence through the application API and does not directly change business decisions. Durable jobs, idempotency, input revisions, and stale-result checks prevent retries or delayed runs from overwriting newer work.

Use the architecture document for detailed contracts, proposed libraries, and recovery behavior. Do not imply that every supporting technology choice is settled or that a PostgreSQL datastore automatically supplies LangGraph checkpoints.

For client intake, explain owner-created, client-bound invitations, expiring single-use email codes, restricted upload sessions, server-enforced throttling/expiration/revocation, and owner-controlled handoff. Clients do not gain owner access or general accounts. Mailpit captures real server-generated emails locally; the team does not need to build an SMTP server. Read the client specification for exact limits. Owner self-registration is a proposed approach pending the decision tracked by xSyncrAI-009; distinguish it from client verification.

## Adapt the onboarding

For a general introduction, cover the problem, an invoice walkthrough, the architecture, core versus stretch scope, and the next reading or work item. For frontend teammates, emphasize the mock, page stories, and application API boundaries. For backend teammates, emphasize accounts, intake, schema ownership, and durable jobs. For workflow teammates, emphasize evidence contracts, deterministic checks, bounded AI tasks, reruns, and synthetic evaluation. Follow the backlog's actual dependencies when recommending a first task; do not assign dates or infer capacity from task counts.

Describe evidence honestly: this repository contains implemented independent scaffolds alongside plans, presentations, and an HTML simulation. The current workflow scaffold is a synchronous deterministic diagnostic graph and one-shot CLI; durable processing below is target architecture, not delivered functionality. The mock is Material UI-inspired HTML, not a completed React/MUI application; its uploads, codes, processing, and access controls are simulations. A prototype demonstration does not satisfy backend security or service-connectivity acceptance. Read current implementation evidence before saying a feature is done; a PowerPoint task table is not a live Jira integration.

## When asked to update plans

Update the source document first, then the directly affected feature, architecture, delivery, mock, or presentation material within the user's requested scope. Preserve stable `xSyncrAI-###` story IDs. Edit story data in backlog JSON and run `python3 scripts/render_backlog.py`; Markdown story sections are generated, while milestone guidance remains manually maintained. Keep task summaries/index aligned; identify any presentation snapshot that needs regeneration. Use xSyncrAI as the product name while preserving existing filenames and repository slugs unless a rename is requested. Keep substantial requirements in their owning documents rather than copying them into this skill. Onboarding alone does not authorize changing scope, creating external issues, committing, or pushing.
