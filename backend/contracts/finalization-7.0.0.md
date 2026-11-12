# Contract candidate 7.0.0: intake finalization

This candidate follows 6.2.0 and adds the explicit owner-session batch finalization
operation plus optional finalization receipt metadata in batch inspection.
Preserve prior candidates. The conservative major version accounts for the
expanded shared intake error enum and closed-batch upload semantics.

Explicitly upgrade application schema to app_0012 before deploying this API.
Startup never migrates. No historical finalization receipts are fabricated.

Writers use POST /api/v1/organizations/{organization_id}/batches/{batch_id}/finalize
with the current session, trusted Origin, X-CSRF-Token and a distinct
Idempotency-Key. JSON requires included_document_ids and excluded_document_ids;
the included set must be nonempty and both unique sets must partition admitted
inventory. Only terminal security-failed files can be explicitly excluded.
The operation returns 201 on first commit and 200 with the same receipt on replay.
Reordering either set preserves equality; changed membership conflicts. New
uploads to closed batches fail with batch_closed; old admitted upload replays
retain their original ordered mapping, including excluded files.

Ready means security-validated intake membership, with separate normalization
and extraction progress. Browser batch/library integration is story 054. No
cases, analysis, clearance or payment authority is created by finalization.
