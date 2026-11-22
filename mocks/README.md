# xSyncrAI MVP 1 UI prototype

Open `index.html` directly in a browser. It is a self-contained, offline HTML/CSS/JavaScript prototype with no install step, external assets, backend, or live AI calls.

The visual direction follows Material UI conventions. This standalone mock does **not** load React or the Material UI packages; the production frontend can translate these layouts into the selected React/Material UI stack.

## Delivery reference

This mock is the source of truth for the expected final MVP 1 appearance, navigation, interactions and user-visible functionality within the agreed MVP scope. The [delivery backlog](../docs/delivery/xSyncrAI-MVP1-Backlog.md#expected-product-experience) records how stories must use it during grooming, implementation and review. Surface disagreements with story acceptance or maintained product/security specifications before implementing the affected behavior.

The simulation limits below describe prototype mechanics; real services must implement the specified persistence, authorization, validation and processing.

## Owner login and account preview

The mock now opens on **Sign in**. The design uses the workspace’s navy, warm neutral and terracotta palette, with an evidence illustration alongside the form. On narrow screens the illustration collapses to a compact brand header.

1. Expand **Explore this prototype**, choose **Fill sample sign-in**, then **Sign in**. Sample credentials are `jamie@acme.example.test` / `Synthetic glacier 81`. Never enter a real password. Successful sign-in opens the existing Acme Industries review workspace.
2. Try blank/invalid email, a short password, password visibility, paste, keyboard Enter and Caps Lock feedback. Fields have labels, inline errors, focus handling and autofill hints. Submitting shows a loading state and prevents duplicate submission.
3. Fill the sample, then choose the next result in **Explore this prototype**: incorrect credentials, email verification required, too many attempts, service unavailable, expired sign-in page, or no active organizations. These preview controls are separate from the proposed product form. Wrong credentials use a generic error and clear the password; outage feedback allows retry; expired-page feedback offers a refresh; no-membership feedback offers sign-out without workspace access.
4. The **Too many attempts** preview uses a shortened 30-second countdown. Ten actual incorrect attempts in this browser preview also produce a 15-minute pause. **Fill sample sign-in** resets the simulated throttle. The real service’s shared email/IP limits remain defined by the account policy; browser counters cannot enforce them.
5. From verification-required feedback, request a verification link, inspect the 60-second resend cooldown, and open the clearly labelled sample mail link. Verification requires an explicit confirmation and returns to sign-in; it does not automatically sign in.
6. **Forgot password?** opens email entry and a generic confirmation that does not disclose account existence. The prototype mail shortcut opens a new-password form with length/matching validation. Saving returns to sign-in and changes only this preview’s in-memory sample password; **Fill sample sign-in** uses the updated value. Real recovery APIs remain story 014.
7. **Create an account** previews name, organization, email and password entry, followed by email verification. This is a layout/interaction concept, not account provisioning: every successful sign-in still opens the fixed synthetic Acme Industries workspace. A newly entered email/password becomes the in-memory sample identity for this preview.
8. In the workspace, use **Sign out**, or open the sidebar and choose **Preview session expiry**. Both return to sign-in with appropriate feedback and clear the password. Sessions also expire after eight hours in the preview; no remember-me or automatic renewal is offered. Workspace sample changes survive a simulated sign-out but disappear on page refresh.

Password creation and reset accept **5–128 characters** in this mock, and sample sign-in accepts those passwords. This preview-only minimum differs from the maintained API policy of 15–128 characters.

The account preview makes no API calls, sends no mail, creates no cookies or accounts, and stores nothing in local/session storage. Mail links are labelled simulation shortcuts, not real token URLs. It does not demonstrate real CSRF, token-fragment removal, single-use links, compromised-password rejection, recovery-session revocation or authorization; those remain required in the owning implementation stories. Existing workspace and restricted client-intake interactions remain available after sample sign-in.

Validation: the complete inline JavaScript passed `node --check`; HTML structure and scoped whitespace were checked. Interactive browser/visual QA is pending: the connected browser’s policy refused the local `file:` URL. Open this file locally to review the design and walkthrough above.

## Review-workflow update walkthrough

This update incorporates teammate feedback and the new business-scenario draft. To review the changes:

1. **Review queue:** “Amount” is now **Invoice amount**, alongside **Discrepancy / exposure**. Northstar's $4,200 invoice has a $200 price discrepancy; Apex's $3,600 invoice has $600 of unsupported quantity. Unknown or unconfirmed discrepancies are labeled accordingly.
2. **Apex quantity case:** Open Apex Components to compare **Invoice / PO / Receipt / Difference** together: 60 units invoiced, 50 received, and 10 unsupported. Click **[3] Receipt, record 1** beneath the explanation to inspect the receiving source.
3. **Request information:** Enter a rationale and save. **Awaiting information** appears in the case and queue, including a dedicated tab. The business case stays open; no email is sent.
4. **Save & next:** Choose a decision and enter a rationale. Saving opens another actionable case within the current queue filters, skips waiting cases, or returns to the queue when none remain.
5. **Duplicate candidates:** Open either Northstar duplicate to compare both records' fields, source IDs, statuses, and invoice previews. Open the other candidate directly, reject the erroneous record, and record a human resolution to retain the original. Both records and histories remain available.
6. **Correction and rerun:** Open Harbor Packaging and correct `PO-1O45` to `PO-1045`. Both **Input revision** and **Analysis run** increase. An unchanged rerun increases only the run count; uncertain extraction is no longer described as validated.
7. **Copy and demo limits:** Warnings match each exception; batch labels distinguish **Processing complete** from review completion; singular/plural labels are corrected. The sidebar discloses that refreshing resets decisions, corrections, requests, and submissions.

Validation: checked the review interactions, receipt citation, duplicate decisions, correction/rerun, and client-request creation in Chrome. JavaScript syntax and Git whitespace checks passed. These checks validate the prototype interactions, not backend acceptance requirements.

## Other interactions

- Review the queue, select summary cards to filter, and search by invoice, supplier, or purchase order. Invoices processed shows all cases; Auto-cleared shows passing cases; Review required and Amount under review show open review cases, including awaiting information.
- Filter exception types and open individual cases by clicking anywhere on a row. The underlined supplier button also supports Tab followed by Enter or Space. There is no separate arrow column.
- Inspect invoice, purchase-order, receipt, and email evidence using the case tabs and source citations.
- Compare Invoice / PO / Receipt / Difference together above the source viewer. The queue separates invoice amount from price discrepancy or unsupported quantity value; unknown values remain “Not evaluated” or “Not determined.” Duplicate candidates are not a confirmed loss.
- Record a scoped resolution, rejection, or information request with a required rationale. Missing evidence and extraction issues block resolution.
- Request information to display **Awaiting information** in the case and queue, with a dedicated queue tab. The business case remains review-required; the request is recorded locally and sends no message.
- Use **Save & next**, choose a decision, and supply a rationale to save and open another actionable case in the current filtered queue. Waiting cases stay open but are skipped for this navigation; if none remain, the queue is shown.
- Compare both duplicate candidates side by side, including invoice previews and separate source record IDs. The demo supports rejecting the erroneous record, then recording a human resolution to retain the other; neither record is deleted or auto-cleared by that decision.
- Open Harbor Packaging's extraction exception, correct `PO-1O45` to `PO-1045`, and simulate reevaluation and automatic clearance.
- An unchanged rerun increments **Analysis run** while retaining **Input revision**; the verified PO correction increments both.
- Inspect the case history after actions.
- Use New batch to preview filenames and load two fixed synthetic invoices. Selected files are never uploaded, read, or parsed.
- Explore Overview, Batches, Evidence library, and Evaluation through the sidebar.
- Reset sample data to restart. **Refreshing the page also resets all demo changes**, including decisions, corrections, requests, and submissions. A persistent sidebar notice discloses this limitation.

## Scope and limitations

All business data and source documents are synthetic. AI explanations and processing steps are illustrative. The evaluation screen intentionally shows “Not evaluated” for performance metrics; workflow counters reflect the current sample state. Reconciliation clearance does not authorize payment.

Client intake includes a browser-only simulation of codes and sessions, not real authentication or access control. Grouping, batch approval, reusable policies, reporting, actual document extraction, and API integration remain outside this mock. The responsive layout supports desktop and narrow screens. This is a design exploration, not an implemented reconciliation engine.

## Business-scenario alignment

The [business scenarios and expected results](../docs/product/xSyncrAI-MVP1-Business-Scenarios.md) informed the waiting substatus (C06), duplicate comparison (B11), invoice-versus-discrepancy amounts, receipt citations (C12), and separate input/run counters (C03). These are interaction demonstrations, not executable backend acceptance evidence. The existing eight-case dataset remains intentionally limited; this update does not implement every proposed fixture, concurrency control, or policy in that draft. Tolerances, receipt aggregation, and amendment authority still require team confirmation.

Batch labels distinguish **Processing complete** from outstanding review. Warnings are specific to the current exception, and an uncertain extraction is not described as validated.

## Client-upload simulation

Open **Client requests** and create a request. Preview the client flow, request a demo code, and enter the code shown in the clearly labeled demo mail preview. The code expires after 10 minutes; five failed guesses block verification. A resend has a 60-second cooldown and does not reset failed attempts. The invitation lasts 24 hours and the verified session 30 minutes. Use the simulation buttons to explore expiry without waiting.

Select synthetic files and submit their filenames. Return to the owner view to see the submission inbox. Owners can revoke an outstanding request. No email is sent, no file contents are read, and no actual files are transferred. All state disappears on refresh/reset. These browser checks demonstrate UX only; see [the security specification](../docs/architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake) for required server enforcement, quotas, file validation, and delivery controls.

## Animated batch-processing preview

Choose **New batch → Run sample batch** to see an approximately eighteen-second, five-stage animation: validation, extraction, matching, reconciliation checks, and outcomes. **Continue browsing** (or the close button) dismisses the dialog while the preview runs; use the workspace banner’s **View progress** to reopen it. Completion adds the same two fixed auto-cleared sample invoices. Refreshing resets the simulation.

Stage labels and progress are simulated, not real worker telemetry or elapsed-time predictions. The animation respects reduced-motion preferences. Production design should use server-reported per-stage counts, processed/total files, early case outcomes, last-progress time, and explicit retry/failure states. Large batches should run durably while users browse; polling or events reconnect to the actual job. Do not invent percentages or completion estimates. Processing completion and human review completion remain separate.

Animation design controls: **Previous stage** and **Next stage** step through the five stages and pause automatic advancement. The boundary buttons are disabled at the first/last stage. Toggle **Auto-play** to resume and finish the sample batch. These controls are for mock design, not production job controls.

The processing preview uses a five-stage carousel: shield (validation), scan lines (extraction), linked records (matching), scales (reconciliation), and checked report (outcomes). The current stage is centered and enlarged; neighboring stages are smaller and muted. Previous/Next and Auto-play move the same carousel. Each stage retains its own color; reduced-motion disables sliding and floating.

Carousel transitions slide, scale, and fade over 1.4 seconds; Auto-play advances every 3.6 seconds so each stage settles before the next transition. Reduced-motion preferences intentionally keep transitions instant.

The processing layout now shows only the stage carousel and a centered explanation of the current stage beneath it. The duplicate stage checklist and completed-stage counter were removed; design navigation and Auto-play remain available.

Review queue styling: alternating white/soft neutral rows, a stronger mint hover/keyboard-focus highlight with a teal leading accent, and warm amber rounded Review required badges. Awaiting information retains its own blue mail badge; status text and icons remain visible alongside color.

Pending-review badges in the invoice table have a slow amber shadow pulse and a steady status dot. The animation does not change row size, move text, or flash; reduced-motion preferences disable the pulse. Awaiting-information and completed outcomes do not pulse.

The review queue no longer repeats status filters as table tabs. Summary cards are keyboard-accessible filter buttons with a selected state. Selecting a card clears search/exception filters and updates the table heading. Both Review required and Amount under review describe the same open-review cohort and highlight together. Earlier tab walkthroughs describe the prior design.

Case reconciliation checks now use compact cards with a passed-check count, distinct labeled status badges, and check/alert/clock/shield icons. Items needing review or not evaluated appear first. Human resolutions remain distinct from deterministic passes and do not increase the passed count. This is presentation of the existing synthetic check data, not new rule execution.

Workspace canvas: warm ivory with understated teal and peach ambient gradients, white content surfaces, and soft panel shadows. The navy navigation and semantic status colors remain; evidence and tables retain neutral reading surfaces.

Current palette experiment: dark slate canvas and slate content panels, lighter text, teal row selection, and preserved semantic badges. Source-document paper and dialogs remain light for reading and animation design. This supersedes the earlier ivory canvas experiment. Visual browser review remains required.

Palette revision: the dark slate experiment was removed in favor of a light blue-slate canvas, consistent white content cards, cool panel headers, and a pale blue explanation panel with dark text. The navy sidebar remains. This supersedes both the ivory and dark slate experiments.

The processing dialog now shares the light blue-slate workspace palette, with a cool header, blue simulation notice, and neutral cool guidance panel; stage icon colors remain distinct.

Action palette: indigo primary buttons, accent labels/links, focus indicators, and navigation accents replace terracotta. Amber review warnings and the stage-specific carousel colors retain their semantic roles.
