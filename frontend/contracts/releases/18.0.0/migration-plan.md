# 18.0.0 version-bound PDF quote requests

Explicitly upgrade through app_0027 before deploying these application readers.
The v4 worker still requires explicit workflow/app extraction configuration and
PDF-specific capability; startup never migrates or authorizes paid requests.

Case detail adds nullable extraction_url. The bounded extraction collection
returns pending/failed unknowns, immutable original interpretation, current owner
corrections, exact page/region citations and sanitized model/version/usage
metadata. Original revisions remain unchanged. Queue values and filters use the
same effective projection. Existing CSV fields and command receipts retain their
meaning; CSV detail has no PDF extraction URL.

PDF quote URLs bind the retained record and case version. Consumers must retain
these parameters and restart pagination after a version/freshness change. They
must not substitute another case, document, record or source URL. Original PDF
content remains subject to the existing independent content authority checks.
Intake documents add separate nullable PDF preparation metadata; normalization
and preparation success never assert semantic extraction or clearance.

Retain historical requests, interpretations, reservations and source artifacts.
Disabling new extraction preserves inspection. Populated downgrade is refused;
use explicit forward repair. This local contract candidate is not live-provider
acceptance, an evaluation claim, or permission to increase batch capacity.

This candidate explicitly declares mandatory version and record query parameters
for quote fragments, matching their guarded runtime behavior. It supersedes the
local 17.0.0 candidate without modifying that immutable snapshot.
