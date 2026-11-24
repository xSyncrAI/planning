# Planned PDF v4 contract candidate

These schemas are planning candidates, not advertised runtime availability. The
service CURRENT release and historical transports remain unchanged. Each service
exports and verifies this candidate independently; `scripts/contracts.py check`
compares both exports and their frozen schema digests. Promote through the normal
versioned contract release workflow only when runtime consumers are implemented.

Server configuration requires an explicit OpenAI model, parser version, token
limits, authorized-run UUID, request limits, positive price ceilings and finite
batch/run spend ceilings. Browser Start commands cannot supply these settings.
The owner-submission extraction generation permits retrying known transient
failures using remaining aggregate allowance; successes are reused, automatic
retries retain their generation and indeterminate dispatches remain held.
