## Why

Owners can inspect cases and recorded correction history, but cannot correct values through the app. Add the first field-correction controls to 058 over the existing owner-only 037 API.

## What changes

An owner explicitly corrects one current invoice header or line field, selects an original source cell for that invoice and field and supplies a rationale. A review step discloses exact old/raw replacement values, possible batch-wide staleness and absence of automatic recalculation or analysis. The browser preserves an identical command for explicit retry after an uncertain response.

Supported fields: PO number and invoice total; line PO number, quantity, unit price and line amount. This is a deliberately limited slice of 058, not full editing, evidence-link confirmation, decisions or reruns. Adds an owner source lookup and validates source relevance in the existing write path. Contract candidate 14.0.0 records the tightened behavior.

## Impact

Case review UI, focused transport/component/route tests and task/evidence records. Full 058 remains In Progress. Existing demos are not changed; independent actual-service validation is required before merge.
