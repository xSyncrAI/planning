# Application contract 6.1.0 — scoped evidence content

This additive candidate follows 6.0.0 and adds the organization-scoped document
content GET with owner-session read authority. Existing operation and schema
contracts are unchanged. Owners, reviewers and viewers may retrieve their own
organization's admitted security-validated originals. No workflow-service or
upload-only client authority is added.

The new operation returns complete original bytes with PDF inline, TXT/EML
inert plain text inline and CSV attachment responses. Its errors include
409 evidence_unavailable independently of normalization state, as well as the
existing 401/403/404/503 meanings. Headers specify no-store, nosniff, safe filename
encoding and exact Content-Length. Range/conditional headers do not enable
partial or cached responses. Consumers should request the operation as bytes
rather than JSON. Prior contract candidates stay immutable.

No database migration is expected: the current app_0010 application role already
has the required RLS-protected document and validation SELECT privileges.
Deploy the application route and refresh consumer snapshots together. A rollback
removes this additive route and restores the prior consumer CURRENT pointers
without deleting evidence. Publication is not runtime acceptance or user review;
see tasks/xSyncrAI-025.md for verification evidence.
