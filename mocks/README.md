# xSyncrAI MVP 1 UI prototype

Open `index.html` directly in a browser. It is a self-contained, offline HTML/CSS/JavaScript prototype with no install step, external assets, backend, or live AI calls.

The visual direction follows Material UI conventions. This standalone mock does **not** load React or the Material UI packages; the production frontend can translate these layouts into the selected React/Material UI stack.

## Explore

- Review the queue, switch status tabs, and search by invoice, supplier, or purchase order.
- Filter exception types and open individual cases.
- Inspect invoice, purchase-order, receipt, and email evidence using the case tabs and source citations.
- Record a scoped resolution, rejection, or information request with a required rationale. Missing evidence and extraction issues block resolution.
- Open Harbor Packaging's extraction exception, correct `PO-1O45` to `PO-1045`, and simulate reevaluation and automatic clearance.
- Inspect the case history after actions.
- Use New batch to preview filenames and load two fixed synthetic invoices. Selected files are never uploaded, read, or parsed.
- Explore Overview, Batches, Evidence library, and Evaluation through the sidebar.
- Reset sample data to restart. Changes last only for the current page session.

## Scope and limitations

All business data and source documents are synthetic. AI explanations and processing steps are illustrative. The evaluation screen intentionally shows “Not evaluated” for performance metrics; workflow counters reflect the current sample state. Reconciliation clearance does not authorize payment.

Client intake includes a browser-only simulation of codes and sessions, not real authentication or access control. Grouping, batch approval, reusable policies, reporting, actual document extraction, and API integration remain outside this mock. The responsive layout supports desktop and narrow screens. This is a design exploration, not an implemented reconciliation engine.

## Client-upload simulation

Open **Client requests** and create a request. Preview the client flow, request a demo code, and enter the code shown in the clearly labeled demo mail preview. The code expires after 10 minutes; five failed guesses block verification. A resend has a 60-second cooldown and does not reset failed attempts. The invitation lasts 24 hours and the verified session 30 minutes. Use the simulation buttons to explore expiry without waiting.

Select synthetic files and submit their filenames. Return to the owner view to see the submission inbox. Owners can revoke an outstanding request. No email is sent, no file contents are read, and no actual files are transferred. All state disappears on refresh/reset. These browser checks demonstrate UX only; see [the security specification](../docs/architecture/SyncrAI-Client-Intake.md) for required server enforcement, quotas, file validation, and delivery controls.
