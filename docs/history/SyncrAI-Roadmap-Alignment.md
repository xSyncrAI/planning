# xSyncrAI — Roadmap Alignment Review

Review date: October 25, 2026. Baseline: [Product Context and Roadmap](../product/SyncrAI_Product_Context_and_Roadmap.md), supplied as the canonical product brief. This review changes planning documentation, not implementation or release commitments.

## Comparison and updates

| Area | Earlier documentation | Alignment applied |
| --- | --- | --- |
| Product identity | Primarily reconciliation and invoice review | Broader evidence and decision platform including future evidence-backed reporting |
| Procure-to-pay | First use case, without an explicit Business Pack boundary | First Business Pack with domain-specific schemas, rules, matching, and review semantics |
| Release sequence | Grouping and rule suggestions loosely described as later extensions | MVP 1 end-to-end POC; MVP 2 exception intelligence; MVP 3 governed reusable policies |
| MVP 1 core | Core features 1–16 | Retained; no new future-release engine or integration added |
| Stretch scope | CSV export optional; grouping and batch review stretch | All three explicitly MVP 1 stretch |
| Evidence linking | Feature table could imply mostly manual attachment | PO, receipt, and supplier links with identifier-based matching; manual correction as a fallback |
| Ingestion | Mostly document-oriented descriptions | Source-specific parsing and schema mapping with a normalized evidence layer; broad adapters remain future scope |
| Provenance | Source references and case history | Explicit field/conclusion source, method, relevant uncertainty, policy/run version, and decision references |
| Evaluation | Primarily extraction, matching, exceptions, and review actions | Added structured-output validity, traceability completeness, latency, retries, and failure isolation; release-scoped advanced metrics |
| Decision compression | Review-action reduction without a named ratio | Defined raw exceptions / human approval decisions on the same cohort, with counts, counting units, coverage, and review overhead |
| Policy learning | Later extension subject to timeline | MVP 3 only; AI proposes, humans approve activation, deterministic policies execute with versions and rollback |
| Reporting | Evaluation summary and CSV export | Distinguished those from future evidence-backed business reports and report-claim grounding |
| Data policy | Synthetic demonstration assumption | Synthetic-only business evidence; no confidential employer or proprietary production data |
| Repository status | Architecture said no repositories existed | Planning repository exists; application implementation remains unestablished by these documents |
| Product choices | Open question whether policy learning should be the first demonstration | Core MVP 1 scope follows the roadmap; remaining choice concerns stretch capacity |

## Documents updated

- [Project concept](../product/SyncrAI_Product_Context_and_Roadmap.md#mvp-1-operating-details-and-open-decisions)
- [MVP 1 feature table](../product/SyncrAI-MVP1-Features.md)
- [Architecture and implementation plan](../architecture/SyncrAI-MVP1-Architecture.md)
- [Presentation script](../../presentations/SyncrAI-Presentation-Script.txt)
- [README and reading order](../../README.md)

The initial roadmap alignment preserved the supplied canonical brief. A subsequent October 25 stack decision updates that brief and the supporting documents to FastAPI and PostgreSQL. The three-application-repository direction, LangGraph workflow separation, asynchronous processing, and human decision controls remain intact.

## Presentation update

On October 25, the PowerPoint and Keynote presentations were updated to match the canonical roadmap and selected stack. They now show procure-to-pay as the first Business Pack, grouping/batch decisions/CSV export as stretch, MVP 2 exception intelligence, MVP 3 human-approved policies, FastAPI services, and PostgreSQL with separate application/workflow schemas. The five content slides and the user's closing Questions slide are preserved, along with the expanded problem statement. The current presentation script is embedded in PowerPoint speaker notes.

## Scope interpretation

Broad source support, additional Business Packs, management-report generation, generalized root-cause intelligence, and policy-learning infrastructure are not new MVP 1 requirements. Configured rule versions in MVP 1 are compatible with deferring policy proposal/approval/rollback tooling to MVP 3.

The roadmap's numeric compression examples are illustrations, not measured results or committed targets. For a compression experiment, define a fixed cohort and counting unit, disclose unresolved cases and resolution coverage, count all approval decisions in that experiment, and report review overhead separately. A zero approval denominator is undefined. Report-claim grounding and decisions avoided after policy activation only apply when their corresponding later capabilities exist.

Timeline, team capacity, dataset size, supported layouts, exact business policies, model selection, and hosted-demo requirements remain open implementation choices. No dates or performance claims have been invented to fill those gaps.

## Implementation stack update, October 25

User-selected changes: use FastAPI for both Python HTTP services and PostgreSQL instead of MongoDB. Updated the canonical brief, architecture, README, and presentation script. The architecture now specifies relational tables plus selected JSONB payloads, transactions for decisions/results, separate service schemas and roles, proposed SQLAlchemy/psycopg access, Alembic migrations, and PostgreSQL-backed leased jobs. In-process FastAPI background tasks do not replace the durable workers. These are planning changes, not a claim that applications or a database migration have been implemented. The binary presentations subsequently received matching updates, as described above.

## Frontend UI choice, October 25

Material UI is the selected React component system. The architecture proposes a shared theme and MUI X Community Data Grid for the review queue, without assuming a commercial license. Domain exception grouping remains a separately governed stretch capability and does not depend on Premium visual row grouping. Updated the architecture, canonical technical direction, and README. Presentation slides continue to show the high-level React frontend boundary.

## MVP 1 scope addition: secure client intake

The owner may invite an external client to upload through a client-bound request and expiring verification code. Feature #21 is core; existing IDs are retained. The client-intake specification documents proposed lifetimes and server-side controls. This supersedes the earlier assumption that all uploaders are internal users. Grouping/CSV/batch approval remain stretch. The PowerPoint, Keynote, and speaking script now include this addition as Phase 1 core scope.

## Phase 1 planning and presentation alignment

Created the dedicated Phase 1 delivery plan with foundation/intake deliverables and server-side acceptance gates. Updated the canonical roadmap, feature #21, architecture sequence, client-intake specification, README, speaking script, and both presentation formats. The solution, feature, architecture, and workflow slides now include client intake, while preserving five content slides plus Questions. This records intended delivery, not completion of implementation.

## xSyncrAI branding and local delivery backlog

Updated product prose and mock branding to xSyncrAI while keeping existing resource paths and repository slugs stable. Added a task-tracking deck plus Markdown/JSON backlog with acceptance criteria and dependencies. All stories start To Do, unassigned, and unestimated. Proposed owner onboarding and real-code delivery through local Mailpit are explicit planning work. These records do not create Jira issues or assert implementation completion.
