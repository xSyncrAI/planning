# xSyncrAI — MVP 1 POC Features

Aligned with the [canonical Product Context and Roadmap](SyncrAI_Product_Context_and_Roadmap.md). MVP 1 proves the first procure-to-pay Business Pack within the broader reconciliation, exception-management, and evidence-backed reporting platform. Use synthetic business data only. Feasibility assumes limited document formats one internal reviewer and a restricted external uploader; exact limits and delivery estimates remain to be agreed.

| # | Feature | Brief description | MVP 1 POC assessment |
|---|---|---|---|
| 1 | **File upload and batch intake** | Upload invoices, purchase orders, supplier records, receipts, and saved email text together. | **Include.** Use predefined file formats. |
| 2 | **Invoice data extraction** | Extract invoice numbers, suppliers, dates, quantities, prices, and totals from PDFs. | **Include with limits.** Support a few known layouts initially. |
| 3 | **Field validation and correction** | Flag missing or ambiguous values and let users correct them before reconciliation. | **Include.** Essential for handling extraction errors. |
| 4 | **Record matching** | Connect invoices to purchase orders, suppliers, and receipts using identifiers. | **Include.** Resolve suppliers and invoice-to-PO links using exact matches first; suggest ambiguous identities for review. |
| 5 | **Supporting evidence linking** | Attach relevant emails or documents to an invoice case. | **Include a basic version.** Link PO, receipt, and supplier evidence with source references; use exact identifiers where possible and manual correction as a fallback. |
| 6 | **Reconciliation checks** | Detect price differences, quantity mismatches, missing records, arithmetic errors, and possible duplicates. | **Include.** Keep rules explicit and narrowly defined. |
| 7 | **Automatic clearance** | Clear cases only when required evidence is present and all applicable checks pass. | **Include.** Auto-clear means no exception detected under the applicable policy with required checks satisfied. It does not authorize payment. |
| 8 | **Exception routing** | Send failed or incomplete cases to human review with the reasons identified. | **Include.** A shared review queue is sufficient. |
| 9 | **Review queue** | List cases with statuses, amounts, suppliers, and exception types; offer basic filtering. | **Include.** Avoid complex assignment or prioritization logic. |
| 10 | **Case review workspace** | Show the invoice, supporting records, compared values, and unresolved issues together. | **Include.** This is the main user interface. |
| 11 | **AI exception explanations** | Summarize discrepancies, cite supporting evidence, and identify unanswered questions. | **Include with limits.** Generate summaries from existing check results and linked evidence. |
| 12 | **Human review decisions** | Let a reviewer resolve an issue, reject an invoice, or request more information. | **Include.** Require a rationale for exception resolution. |
| 13 | **Case history** | Record corrections, check results, policy versions, evidence references, and reviewer decisions with timestamps. | **Include a basic version.** A chronological activity log is enough. |
| 14 | **Reevaluation after changes** | Rerun affected checks when a user corrects data or adds evidence. | **Include a basic version.** A manual “rerun checks” action is sufficient. |
| 15 | **Synthetic demonstration data** | Supply clean cases and controlled exceptions with known expected outcomes. | **Include.** Necessary to demonstrate and evaluate the POC. |
| 16 | **Evaluation summary** | Report known-ground-truth accuracy, structured-output validity, exception and unsafe-clear counts, evidence traceability, latency, retries, and unresolved cases. | **Include a basic version.** Use known labels; advanced analytics can wait. |
| 17 | **CSV results export** | Download case outcomes, exceptions, and review decisions. | **Stretch.** Useful and relatively contained; outside required core scope. |
| 18 | **Suggested exception groups** | Identify invoices that may share the same underlying issue, such as one price change. | **Stretch.** Begin with one explicit grouping scenario. |
| 19 | **Batch review decisions** | Apply one reviewer decision to confirmed group members while preserving individual histories. | **Stretch.** Requires checks to prevent unrelated issues from being cleared. |
| 20 | **Reusable rule suggestions** | Propose a future business rule based on repeated approved decisions. | **MVP 3.** AI drafts inactive policy proposals; humans approve activation and deterministic rules execute with versioning and rollback. |
| 21 | **Secure client upload requests** | Owner creates a client-bound invitation. A short-lived email code unlocks an upload-only session; submissions arrive in the owner’s intake inbox. | **Phase 1 core.** Expiration, single-use codes, throttling, revocation, and strict request isolation are required. [Feature specification](../architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake). |

**Scope recommendation:** Include features **1–16 plus 21 in deliberately limited forms**. Features **17–19 are MVP 1 stretch**, not core requirements. If capacity permits, demonstrate one narrowly defined grouping scenario without weakening evidence or approval controls. Broader exception intelligence and decision compression belong to MVP 2, and reusable policy proposals belong to MVP 3.

Apply the product overview's [simplicity, cost, and ease of integration decision criteria](SyncrAI_Product_Context_and_Roadmap.md#mvp-decision-criteria-simplicity-cost-and-ease-of-integration) to every included feature: choose the smallest complete behavior, justify added complexity, estimate its operating cost impact, and minimize setup and data-mapping effort through documented contracts and examples. Budget amounts and customer pricing remain open decisions. Live ERP/accounting connectors remain outside MVP 1.

Slack and WhatsApp are [potential messaging integrations to evaluate](SyncrAI_Product_Context_and_Roadmap.md#potential-messaging-integrations-slack-and-whatsapp), beginning with notifications and links to the application. Neither is a committed MVP 1 core feature; chat-based intake or approvals require a separate scope decision.

MVP 1 also requires [user-configurable exception handling and guardrails](SyncrAI_Product_Context_and_Roadmap.md#user-configurable-exception-handling-and-guardrails): bounded settings for supported evidence requirements, tolerances, ambiguity handling, and recovery actions, with enforced limits and versioned run history. Unresolved errors must remain explicit rather than being guessed away by AI. This requirement needs implementation planning and verification; AI-generated reusable policy suggestions remain MVP 3.

Every important value or conclusion should retain its source reference, extraction or matching method, relevant uncertainty, applicable policy version, and decision history. Parse supported structured inputs deterministically; use AI where document or email interpretation requires it. Field corrections remain a recovery path rather than the normal intake process.

MVP 2 adds stronger evidence linking, grouping, safe batch approval, and evidence-backed common-cause hypotheses. Evaluate raw exceptions, human decisions, cases resolved per approval, reviews avoided, and Decision Compression Ratio on a defined cohort, including review overhead and unresolved cases.

Additional Business Packs, live integrations, broad input support, multiple currencies, and production administration remain outside MVP 1. Evidence-backed business reports are part of the longer-term platform vision; the core evaluation summary is not a management-reporting engine. Payment execution is outside this POC, and AI may never silently approve consequential exceptions or activate policy.

Secure client intake is a required deliverable of [MVP 1 Phase 1: Foundations and Secure Intake](../delivery/xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake). The HTML simulation is not completion evidence for server-side security.
