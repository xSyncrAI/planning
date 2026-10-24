# SyncrAI — MVP 1 POC Features

Feasibility assumes synthetic data, limited document formats, and a single-reviewer prototype. These are proposed scope assessments; final commitments depend on the project timeline and team capacity.

| # | Feature | Brief description | MVP 1 POC assessment |
|---|---|---|---|
| 1 | **File upload and batch intake** | Upload invoices, purchase orders, supplier records, receipts, and saved email text together. | **Include.** Use predefined file formats. |
| 2 | **Invoice data extraction** | Extract invoice numbers, suppliers, dates, quantities, prices, and totals from PDFs. | **Include with limits.** Support a few known layouts initially. |
| 3 | **Field validation and correction** | Flag missing or ambiguous values and let users correct them before reconciliation. | **Include.** Essential for handling extraction errors. |
| 4 | **Record matching** | Connect invoices to purchase orders, suppliers, and receipts using identifiers. | **Include.** Start with exact matches; flag ambiguity for review. |
| 5 | **Supporting evidence linking** | Attach relevant emails or documents to an invoice case. | **Include a basic version.** Manual attachment or matching by explicit identifiers. |
| 6 | **Reconciliation checks** | Detect price differences, quantity mismatches, missing records, arithmetic errors, and possible duplicates. | **Include.** Keep rules explicit and narrowly defined. |
| 7 | **Automatic clearance** | Clear cases only when required evidence is present and all applicable checks pass. | **Include.** Clearance records a reconciliation result, not payment approval. |
| 8 | **Exception routing** | Send failed or incomplete cases to human review with the reasons identified. | **Include.** A shared review queue is sufficient. |
| 9 | **Review queue** | List cases with statuses, amounts, suppliers, and exception types; offer basic filtering. | **Include.** Avoid complex assignment or prioritization logic. |
| 10 | **Case review workspace** | Show the invoice, supporting records, compared values, and unresolved issues together. | **Include.** This is the main user interface. |
| 11 | **AI exception explanations** | Summarize discrepancies, cite supporting evidence, and identify unanswered questions. | **Include with limits.** Generate summaries from existing check results and linked evidence. |
| 12 | **Human review decisions** | Let a reviewer resolve an issue, reject an invoice, or request more information. | **Include.** Require a rationale for exception resolution. |
| 13 | **Case history** | Record corrections, check results, and reviewer decisions with timestamps. | **Include a basic version.** A chronological activity log is enough. |
| 14 | **Reevaluation after changes** | Rerun affected checks when a user corrects data or adds evidence. | **Include a basic version.** A manual “rerun checks” action is sufficient. |
| 15 | **Synthetic demonstration data** | Supply clean cases and controlled exceptions with known expected outcomes. | **Include.** Necessary to demonstrate and evaluate the POC. |
| 16 | **Evaluation summary** | Report clearance counts, exception detection, incorrect clearances, and unresolved cases. | **Include a basic version.** Use known labels; advanced analytics can wait. |
| 17 | **CSV results export** | Download case outcomes, exceptions, and review decisions. | **Optional.** Useful and relatively contained. |
| 18 | **Suggested exception groups** | Identify invoices that may share the same underlying issue, such as one price change. | **Stretch.** Begin with one explicit grouping scenario. |
| 19 | **Batch review decisions** | Apply one reviewer decision to confirmed group members while preserving individual histories. | **Stretch.** Requires checks to prevent unrelated issues from being cleared. |
| 20 | **Reusable rule suggestions** | Propose a future business rule based on repeated approved decisions. | **Defer.** Adds policy and evaluation complexity beyond the core POC. |

**Scope recommendation:** Include features **1–16 in deliberately limited forms**, add **17** if useful, and treat **18–19 as the main scope tradeoff**. If grouping is the centerpiece of the project, make one narrow grouping scenario required and reduce document-format variety or interface polish to accommodate it.

Live integrations, payment execution, broad document support, multiple currencies, and production administration remain outside the proposed POC.
