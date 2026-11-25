# Progress discovery metadata correction

Candidate 19.0.0 corrects the OpenAPI declaration of the new organization-scoped
progress discovery route introduced in candidate 18.3.0. The conservative contract
checker requires a major candidate version when an existing operation's schema
changes. The runtime already required the organization UUID in the path and a
current authorized owner-account session; no authentication or existing analysis
command/result behavior changes.

Consumers use `/api/v1/organizations/{organization_id}/analysis-progress` with the
current organization UUID and same-origin owner cookie. Page size is capped at
20; follow the opaque cursor. No old path is removed. Existing execution reads,
frozen business envelopes, results and released skeleton models stay compatible.
Deploy app_0030/wf_0008 explicitly for detailed telemetry; legacy stage detail
remains unavailable while existing execution totals can still be inspected.
