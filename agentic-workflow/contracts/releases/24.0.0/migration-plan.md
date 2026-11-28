# Evaluation publication consumer migration

The existing batch evaluation response now permits a measured published-report alternative. Unavailable responses retain the 042 shape. Before deploying measured publications, update clients to discriminate `availability` and validate the versioned `evaluation-v1` report. Newly versioned organization discovery/detail routes are read-only and require current organization membership. Runtime label access and operational summaries remain unchanged.

Deploy explicit publisher bootstrap and app_0031 migration, then backend and updated frontend, then use privileged tooling to publish eligible aggregates. Roll back consumers/backend to unavailable-only behavior before disabling publication; retain real report history through forward repair. Full real held-out acceptance is owned jointly with 064's later execution, not the labeled development fixture.
