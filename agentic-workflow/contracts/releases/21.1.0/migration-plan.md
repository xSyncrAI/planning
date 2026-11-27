# 21.1.0 additive relationship discovery candidate

Adds owner-only GET link-target discovery and target citations under an existing case. No database migration, write behavior, source authority, or existing response schema changes. Limits: 25 default / 100 maximum items; 200 Unicode characters of literal identity search; 4,096-character context-bound cursor; 1 MiB response cap. PO-line/receipt reads require an existing stable invoice line. All reads retain finalized batch/security/normalization gates and correction compatibility policy.

Deploy compatible backend before exposing the new picker. Existing clients continue to work without these routes. A rolling older backend returns safe unavailable reads; do not substitute current analysis for history or generate writes from failed discovery. Roll back the frontend picker before rolling back the backend; no data reversal is needed. Retain immutable 21.0.0 artifacts. This is a local contract candidate, not a deployment record.
