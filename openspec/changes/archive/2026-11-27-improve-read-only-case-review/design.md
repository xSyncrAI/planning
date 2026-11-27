# Read-only case review design

## Boundaries and reference

Original base: main `a03e3dd80d8d7819fdcc2c7e84a17cc2e6df1922`.
Review revision integrates main `6b2d0a0ec1d8ffe10bf6fc9b3994d8177adb6e77`
while preserving the reviewed PR commit as a merge parent. Overview, live matching
assistance, creation-intent handling and contract release 13.0.0 from main are retained. The source snapshot used for
implementation is partial; GitHub commits must build on the complete base tree and
include only explicitly changed paths. Do not push the local snapshot's synthetic
history. The existing Mac demo and the 046/048 worktrees are not execution targets.

The mock's `comparison`, `detailPage` and source-evidence flow guide this slice.
Its fixed calculated sample matrix is adapted into **per-check accepted-value tables**
and a separate current-invoice table: the present explanation API does not bind every
finding to a printed invoice line. No source/line join is invented from sentence text. The closed canonical
`check-sentences-v1` input-validation subject grammar supplies the field identifier
for a visible PO number or PO line number validation title; known codes in its
Findings clause receive local labels. Unknown prose retains a generic label and its
original technical text. No calculation or outcome is inferred from prose. The
`/checks` collection exposes storage IDs, whereas explanations expose canonical
check IDs (`business_inspection.py` and app_0018 promotion); these are not joined
by assuming that the IDs are interchangeable. No backend/contract change is needed.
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
demand remain distinct. With `scope=po_line`, both labels explicitly describe totals
across the PO line, not the current invoice. Own invoice quantities remain in their
separate table. The PO ceiling excess is labeled Quantity above the PO order limit,
not a receipt shortfall. A null shortfall on a passed bounded-demand check is
omitted from the business table, never replaced with zero. Other unavailable values
remain explicit. No subtraction, allocation, currency conversion or reconciliation
calculation runs in the browser. Current invoice currency is not applied to a
historical analysis's comparisons.

Needs-attention checks appear before collapsed passes, with stable type/scope/ID
order **within the loaded page**. More checks and Previous checks remain explicit; page counts never
claim all checks passed. Later pages remind readers that earlier pages may contain
attention items, even when the current page only contains passes. Accordion summaries
contain inline labels, not nested headings, with explicit readable typography. Each check has expandable Technical details holding the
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

Explicit citation inspection fetches at most five pages of 100 references per block.
Same-context references are grouped by document and exact source location, with every
original citation ID, field path and individual quote action retained in Reference
details. Document filenames come from the existing guarded batch document list;
short document IDs distinguish identical filenames and full IDs remain in details.
A missing filename falls back to an identified document, not a guessed invoice/PO role.
Document and field filters operate only within the loaded block. Ten groups are shown
per local page, with Previous/Next navigation. Server blocks also have a back stack.
Derived references are hidden behind an explicit toggle, show their calculation field,
and are labeled lineage records rather than direct document evidence.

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
remain intentionally available. The source list has guarded filenames but lacks a
per-finding participant/line map, so this UI does not invent one. Source locations
are inspectable but this slice does not add a document highlight viewer or a side-by-
side authoritative line join. Current invoice lines may differ from historical checks.

The Linux executor lacks Docker and cannot rebuild the retained Mac demo. Its local
headless Chromium launch failed; no browser visual/390px or native Finder check is
claimed for this patch. Keep the PR draft until independent review and Mac browser
verification, including exact decimal display, narrow table containment, keyboard
expansion, real source reads and foreground/session rechecks. Do not mark 058 Done.

## Explicitly deferred foreground behavior

The existing session boundary unmounts private pages while checking access. Returning
from another app therefore still resets opened details, quotes, pagination and scroll.
This revision does not retain private DOM/data through a check or alter session gating.
A future bounded UI-intent restoration change must revalidate the same authority and
accepted revision before reopening anything. The broader transition work was deferred
by the owner; this inherited UX issue remains visible rather than claimed fixed here.

## Follow-up after independent review of 4fbffbb

Field search matches the actual CSV column, email header or terminal field token,
not enclosing check names in internal reference paths. Underscores, whitespace and
case are normalized for the query and field. Document selection is a separate filter;
searching a field does not imply an invoice/PO relationship from a check prefix.

Filename lookup is optional display metadata. A 503, transport failure or malformed
metadata response gives a nonblocking notice and document-ID fallback while retaining
authorized citations, quotes and invoice lines. A 401, 403 or 409 from that lookup is
not downgraded: it still ends the session or clears the source view as appropriate.
Citation/quote context or access failures also remain blocking. Missing names never
permit unvalidated citations or bypass the original-document guard.

Asynchronous source-read controls use aria-disabled while busy and keep their native
focusability. Click handling plus the read lock prevent repeated dispatch. The UI
does not force focus back if the reader tabs elsewhere. This is separate from the
existing window-focus session reset, which remains deferred. PO order-limit cards
use a generic shared-finding counting note, not receipt-shortfall wording. Technical
accordions use h5 headings beneath h4 card titles, without nested heading children.

## Pagination focus follow-up after review of cabd065

Successful explicit pagination moves focus to a programmatically focusable heading
of the newly loaded section: Reconciliation checks, Cited source values, or Current
invoice lines. This covers local source-page edge buttons becoming disabled, server
block/line controls disappearing, and check controls removed during reload. Native
button eligibility and bounded data reads remain unchanged. A visible focus outline
is supplied on keyboard-focused section headings.

The shared hook records only the initiating element and a heading ref. After React
commits the new content it moves focus only if the reader has not focused another
control. Deliberate Tab movement cancels restoration; initial loads, source/quote
opening and filters do not trigger pagination focus. Request failure cancels pending
restoration and unmount removes the listener and origin reference. No private content
or authority is retained across the existing session boundary, whose window-focus
reset remains explicitly deferred.
