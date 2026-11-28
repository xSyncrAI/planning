# 22.0.0 review presentation projections

The schema comparator treats the expanded CaseRow/Detail/Evidence response schemas
and their references as breaking, so this candidate uses a major version. Existing
business field meanings, filters, cursors, roles and command protocols are unchanged.
The new nullable result projection and nullable evidence record-kind field are additive
for tolerant readers; the new review-context endpoint is a bounded authorized read.

Deploy application backend and synchronized contracts before the 077 frontend.
Older APIs make result/context presentation explicitly unavailable and cannot satisfy
077 acceptance. Older clients can ignore the added fields. No database migration,
provider execution or business-data rewrite is introduced. Roll back frontend first;
leave persisted decisions/history/evidence intact. The API can then be rolled back
without migrating business records. Publish is a candidate, not acceptance or release.
