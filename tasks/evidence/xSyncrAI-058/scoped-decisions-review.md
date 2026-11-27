# Scoped case decisions — 058

Change: [record-case-decisions-in-workspace](../../../openspec/changes/archive/2026-11-27-record-case-decisions-in-workspace/proposal.md). Story: [xSyncrAI-058](../../xSyncrAI-058.md). Author implementation on November 26, 2026; full story remains In Progress, Hao Huynh.

## Delivered behavior

Owner-only fresh decision eligibility, bounded issue pages, explicit issue/observation selection, rationale and authority basis, review dialog, one frozen command per confirmation, fresh-CSRF exact retries and immutable receipt inspection. Local information requests do not message anyone. Rejection retains evidence and invalidates peer analysis; input/uncertainty gates cannot be overridden into closure. Current state is fetched independently of recorded commit state. Old case views are hidden while post-save state is unavailable.

Save & next restarts server discovery with the initiating filters/page size, skips the saved/waiting/nonactionable cases, confirms candidate detail and pauses after ten pages with explicit continuation. Errors do not mean exhaustion and read retry never repeats a decision. Direct links use default context. Legacy decision rationale uses explicit bounded Unicode-aware fragments. Full 041 revision/run viewers and evidence-link editing remain later slices.

## Executed checks

Using Node 24 from `/opt/homebrew/opt/node@24/bin`:

- `npm --prefix frontend run typecheck`: passed.
- `npm --prefix frontend run lint`: no errors; eight inherited React ref warnings remain in CaseHistory, CaseSources, CaseCorrection and Workspace. New decision components introduce no lint warnings.
- `npm --prefix frontend run test -- --maxWorkers=2`: **546 tests, 32 files passed**. Includes 32 new decision adapter/component/navigation tests, with auth loss, version drift, cross-page scope, missing/unsupported refusal, exact retry, malformed receipts, historical/current separation, legacy fragments, dialog/pagination focus, search pause/error and filter preservation.
- `npm --prefix frontend run contracts:check`: passed wire/manifest checks and four contract checker tests. No contract changes.
- `npm --prefix frontend run build`: passed; existing large-chunk advisory remains (main lazy render bundle about 1.37 MB before gzip).
- `backend/.venv/bin/ruff check scripts/verify_decision_workspace.py`: passed; formatter applied.
- `openspec validate record-case-decisions-in-workspace --strict`, `python3 scripts/render_backlog.py --check`, and `git diff --check`: passed.

The unrestricted `npm run check` passed an earlier 540-test state, but a later unrestricted repeat during Docker builds overloaded concurrent workers and timed out across unrelated suites; it was stopped. The bounded full run above is the final suite result. A subsequent 544/545 run exposed a test-wrapper error: replacing StrictMode on rerender remounted the entire component instead of testing drift. Keeping StrictMode on both renders fixes the setup; the final 546-test run passes. No production behavior was weakened to accommodate a test timeout.

## Actual-service browser acceptance

Command: `PATH=/opt/homebrew/opt/node@24/bin:$PATH PYTHONPATH=.:backend backend/.venv/bin/python -m scripts.verify_decision_workspace`.

The harness accepts no retained target and owns a unique Compose project, loopback ports, secret profiles and synthetic intake. It starts actual scanner, normalization, API, PostgreSQL, deterministic workflow and sync workers. It explicitly configures the immutable fixture policy, uploads synthetic CSV/EML, finalizes intake and waits for accepted results. It makes no paid provider requests.

The first completed actual-service run passed partial price resolution with outstanding quantity and peer issues, complete human resolution, local information requests, missing-PO refusal, a real commit with browser-injected response loss and identical retry, current duplicate rejection, separate stale rejection, stale request-more, explicit single-case rerun and separate retained-invoice resolution. Save & next returned to the exhausted duplicate-batch review cohort with batch/cohort/page-size filters retained. Receipts persisted across browser navigation. Cleanup removed only harness-owned resources.

Initial setup attempts failed safely on sandbox port binding and then a secret-profile filename rule; no acceptance was claimed from them. The filename was corrected to the existing `.env.database-*` convention. Initial screenshots caught modal transitions and are not final visual evidence. The frozen-source rerun passed all scenarios, keyboard Save → Decision recorded focus, unchanged run entries and Mailpit message count for request-more, plus cleanup. Frontend source SHA256: `6defc797f9f56de2f1a82664bde4caf4cac8c7fe5e3647c2552427720272825e`. The harness asserts that source files are unchanged through acceptance. The evidence-only recapture corrected desktop receipt framing and passed all scenarios again without production-code changes.

## Independent review

Initial independent code/test review found a Medium legacy-rationale defect: a raw JSON link exposed only the first fragment without product continuation. It is corrected by bounded inline fragments and re-reviewed as closed. Review also identified the StrictMode test defect, now corrected. No confirmed authority or exact-retry defect was found. A nonblocking usability limitation remains: the published eligibility API supplies check type and exact issue/observation IDs, without a business line/subject join; multiple same-type findings therefore use IDs to distinguish scopes. No join or authority is inferred in the browser.

Final independent review of the frozen source found no remaining blocking implementation defect. The reviewer independently ran all 31 focused tests and inspected the real-service harness, successful logs, stable desktop/390px dialogs and mobile receipts. The Medium legacy-rationale issue and StrictMode setup defect are closed. The desktop receipt framing was corrected by explicit scroll-to-start and the full real-service harness passed again with unchanged runtime source and cleanup. Desktop/390px receipt bodies and stable review dialogs were inspected; final screenshots are in [decisions/](decisions/). Native OS focus/screen readers are not exercised. The separate rerun change's independent browser gate is not marked complete by this author flow. Nothing is committed, pushed, merged, deployed to retained targets or archived by this operation.

## Final verification supplement

After frozen browser acceptance, a test-only extension covers explicit uncertain-command abandonment: declining confirmation retains the exact retry; confirming warns that commit may have occurred; inspecting receipts does not resubmit. No production file changed. Runtime-only SHA256 (frontend/src excluding test/support files) remains `5dff092f9216f1b70373695b5cf1b23006dab2858c0246c116d073b052880db6`. The supplementary full suite passed **546/546 tests across 32 files**; typecheck/lint and strict/backlog/whitespace checks passed again. Independent review also ran the abandonment test successfully, verified the unchanged runtime hash, and closed the corrected desktop receipt screenshot. No blocking findings remain.
