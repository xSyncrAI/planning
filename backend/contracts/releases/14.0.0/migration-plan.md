# 14.0.0 correction source migration

Deploy the application API before deploying the updated correction form. The new
owner-only GET /api/v1/organizations/{organization_id}/cases/{case_id}/correction-sources
returns original CSV cells for the selected invoice field and, for line fields, the
selected stable invoice line.

Existing POST correction bodies and receipts retain their wire shape. A new field
correction now requires every citation to match the source record, field and applicable
line. Legacy clients using any batch citation must look up eligible IDs with the new GET.
No eligible source means the CSV field is not editable through this operation. Pure link
operations retain their rules. Valid retries of already recorded commands replay their
original receipt; prior records are not rewritten. No database migration is required.
