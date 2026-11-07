# Owner lifecycle acceptance (015)

From the repository root, install the normal backend environment and frontend lockfile dependencies using their READMEs. Requirements: Python 3.13, supported Node 24, Docker, and the repository-pinned Chromium build. Install the browser explicitly:

```bash
cd frontend
npm ci
npx playwright install chromium
cd ..
backend/.venv/bin/python -m localdev.acceptance.run
```

The launcher builds the frontend and starts its own loopback API, preview, Mailpit and PostgreSQL. It provisions/migrates only a newly owned database, supplies separate restricted auth/app profiles, and removes its own containers/processes/private temporary credentials even after failed readiness or interruption. It never targets the developer or demo environment. Dynamic loopback ports must be available. Docker images match the maintained development versions. Chromium installation is never automatic.

The separate `npm run acceptance` command requires launcher-provided environment; `npm test` remains the fast mocked/unit suite. The browser uses actual SMTP/Mailpit messages, account APIs, hashing and PostgreSQL. The parent harness controls fixture seeding, state digests and targeted session expiry; these are not product HTTP routes. Runtime capability files contain no administrative access.

Scenario stages cover two organizations' register/verify/login, token landing/replay, recovery and revocation of two sessions, logout replay, session expiry, bidirectional organization/object denials, CSRF account/probe matrices with unchanged-state assertions, and desktop/390px keyboard/layout checks. Screenshots in ignored `output/account-acceptance/` contain empty passwords and scrubbed URLs. Compare them with the mock's account walkthrough before claiming visual review. The maintained password minimum is 15 Unicode characters; the mock's five-character preview rule is not used.

Probe routes are present only in `localdev.acceptance.app:factory`. They use the real shared guard and restricted database operations, proving the authorization foundation, not actual file/download/client/workflow endpoints. Story 013 retains its future endpoint obligations. Normal application OpenAPI must contain no `/api/acceptance` paths.

Diagnostics deliberately report fixed scenario/stage labels rather than raw browser assertion errors, HTTP bodies or process logs. Failure output is independently checked with `node --test frontend/acceptance/reporter.check.cjs`; production probe isolation with `backend/.venv/bin/python -m pytest localdev/acceptance/test_support.py -q`. Traces, videos, HAR and automatic failure screenshots are disabled because they can capture secrets. A nonzero exit indicates failed assertion, readiness, prerequisite or cleanup. Resolve the reported stage using the scenario source without publishing email links, cookies, passwords or private capability files.

To exercise cleanup without browser assertions, run the launcher with `--fault startup` or `--fault interrupt`. Each intentionally exits nonzero after creating only owned disposable resources; verify no containers with that run label remain. These controls belong only to the parent harness.

Known finding from initial browser runs: after reloading a scrubbed verification URL, navigating immediately to the original fragment URL in that same document displayed confirmation without submitting a request. The passing lifecycle reopens mail via a fresh document; same-document event handling needs separate investigation/approval for a product fix. This is not claimed as passing coverage.
