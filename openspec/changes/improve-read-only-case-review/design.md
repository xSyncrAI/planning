# Read-only case review design

## Boundaries and reference

Base: main `a03e3dd80d8d7819fdcc2c7e84a17cc2e6df1922`. The source snapshot used for
implementation is partial; GitHub commits must build on the complete base tree and
include only explicitly changed paths. Do not push the local snapshot's synthetic
history. The existing Mac demo and the 046/048 worktrees are not execution targets.

The mock's `comparison`, `detailPage` and source-evidence flow guide this slice.
Its fixed calculated sample matrix is adapted into **per-check accepted-value tables**
and a separate current-invoice table: the present explanation API does not bind every
finding to a printed invoice line. No source/line join is invented from sentence text.
The user specifically requested readable labels, capitalization and removal of raw
technical attribution from the primary reading path.

## Presentation

`checkPresentation.ts` maps known check codes to sentence-case business titles. PO is
capitalized. Examples: Duplicate invoice check, Purchase order line match, Invoice
total check, Goods received check and Invoice price vs. PO price. Unknown check codes
have a mechanical readable fallback; no new policy outcome is inferred.

Comparisons preserve exact server strings. Invoice/PO unit prices and calculated vs.
stated totals get distinct names. `limit` means Eligible quantity received in receipt
coverage and PO quantity ordered in the PO ceiling check. Confirmed and potential
invoice demand remain distinct. A null shortfall on a passed bounded-demand check is
omitted from the business table, never replaced with zero. Other unavailable values
remain explicit. No subtraction, allocation, currency conversion or reconciliation
calculation runs in the browser. Current invoice currency is not applied to a
historical analysis's comparisons.

Needs-attention checks appear before collapsed passes, with stable type/scope/ID
order **within the loaded page**. More checks remains explicit; page counts never
claim all checks passed. Each check has expandable Technical details holding the
unmodified accepted sentence and existing bounded full-sentence reader. Closed
frontend summaries describe accepted result semantics, not new provider reasoning.

Possible duplicate links use only validated UUIDs from the supplied candidate list;
they identify candidates, not rejected invoices, and retain queue navigation context.
The destination performs normal scoped authorization. Shared PO-line checks explicitly
warn against multiplying one quantity shortfall by the number of participating cases.

## Current lines and citation reads

The existing `/cases/{id}/lines` and `/citations` pages supply current invoice data
and authorized case-level citations. These are not per-check citation joins. Each
page must match the parent detail's input revision, case version, accepted analysis ID
and current/historical flag. Continuations must be exact same-case collection paths
with only cursor/limit parameters. Collections remain bounded and user-paged.

Citation cards show their real CSV row/column, PDF page or email location when supplied.
Quoted text is fetched only after the user requests it, from the exact case-scoped
fragment path; revision context is checked before and after the fragment read. Long
values remain clearly labeled excerpts, with the original document as the recovery
path. Quotes render as text. Original-document links reuse the independently guarded
same-organization content endpoint, which controls authorization and safe delivery.
No raw file is fetched automatically and no content-authority bypass is introduced.

Request scopes abort on unmount and are recreated on StrictMode attachment. Source
read failure clears loaded source material. A 401 ends the established session;
403/409 cannot be presented as empty successful evidence. Technical-fragment denial
clears the displayed accepted checks. Session gating and role decisions remain in
the existing workspace boundary. No new mutations or credential handling are added.

## Limits and review gates

This is preparatory read-only work, not the full 058 workspace. Raw technical details
remain intentionally available. The source list lacks document filenames and a
per-finding participant/line map, so this UI does not invent either. Source locations
are inspectable but this slice does not add a document highlight viewer or a side-by-
side authoritative line join. Current invoice lines may differ from historical checks.

The Linux executor lacks Docker and cannot rebuild the retained Mac demo. Its local
headless Chromium launch failed; no browser visual/390px or native Finder check is
claimed for this patch. Keep the PR draft until independent review and Mac browser
verification, including exact decimal display, narrow table containment, keyboard
expansion, real source reads and foreground/session rechecks. Do not mark 058 Done.
