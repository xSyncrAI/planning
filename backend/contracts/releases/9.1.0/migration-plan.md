# HTTP candidate 9.1.0: combined owner invitations and business outcomes

This additive candidate combines the upstream 8.3.0 owner upload-request API
with the 9.0.0 integrated business pipeline API and its independent consumers.
Both historical releases remain immutable. Deploy backend, workflow and browser
consumers pinned to 9.1.0 together. Business v1 remains retained and unpromoted;
see [the business migration plan](migration-050.md).

The upstream owner-invitation migration remains app_0016. The rebased 050
rejection-authority and outcome migrations are app_0017 and app_0018. Upgrade
explicitly through app_0018 and wf_0003; startup never migrates or provisions
policy. A database initialized from the unpublished pre-rebase local 050 chain
has a different app_0016/app_0017 catalog and must not be silently stamped or
rewritten. Preserve it and use an explicit, separately reviewed migration repair,
or recreate only a disposable development target. This rebase does not access or
reset any retained database.
