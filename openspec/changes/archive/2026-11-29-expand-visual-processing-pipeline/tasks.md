# Tasks

Production implementation and verification for the user-authorized apply of xSyncrAI-078. The approved mock and its prior DOM checks are reference evidence; checked items require production implementation or executed acceptance evidence.

## 1. Reference and telemetry regression baseline

- [x] 1.1 Pin the approved mock hash and prepare a scene/state comparison matrix for the nine scenarios in design.md; verify all scene, workload, badge, freshness, activity, completion and navigation elements have an owning acceptance check.
- [x] 1.2 Reproduce missing-stage/available-execution behavior in sanitized backend fixtures (running without payload, partial telemetry, workflow timeout and legacy jobs); verify recorded totals survive and report the reproducible cause or tested missing-observation behavior in task evidence.
- [x] 1.3 Correct any demonstrated telemetry propagation regression within its existing fenced observation path; verify duplicate/out-of-order frames and replacement leases cannot regress counters, or record why no worker change is needed.

- [x] 1.4 Preserve blocked prerequisite participants separately from queued stage work in an additive `/progress/v2` contract; verify all-blocked and mixed active/queued/blocked cohorts, total accounting, completed earlier stages and unchanged v1 consumers, with legacy-client fallback documented.

## 2. Authoritative outcome and activity reads

- [x] 2.1 Implement the closed versioned selected-submission `/progress/outcomes` projection from immutable `app.run_acceptances` joined to selected-submission result identities; verify Auto-cleared/Review required/Human-resolved category and coverage accounting, foreign/revoked access, unsupported legacy coverage and two submissions sharing one batch.
- [x] 2.2 Verify a superseded-but-originally-accepted request retains its recorded category, never-accepted historical/invalid results cannot establish clearance, and current human-review state cannot rewrite run categories; add backend regression coverage and confirm summary read failure does not fabricate zero categories.
- [x] 2.3 Integrate and verify bounded request activity from existing request and stage reads, including absent payloads, cursor binding and safe reasons; confirm no evidence bodies or unbounded detail loads are returned.
- [x] 2.4 Update owning backend progress documentation and HTTP contract snapshots/checks for the additive read; verify released progress/execution consumers remain compatible and the documented endpoint matches live OpenAPI.

## 3. Frontend live state and visual components

- [x] 3.1 Separate immutable live progress from the carousel presentation cursor; verify existing dwell/fast-stage tests plus immediate live terminal status during recap and no result-access delay.
- [x] 3.2 Implement all five CSS/DOM stage illustrations and stage-state motion gating with existing theme/icons; verify observed running is the only animated work state and queued/completed/failed/blocked/stalled/unavailable scenes remain static.
- [x] 3.3 Implement concurrent stage badges, four request counters, strip and bounded tiles/large-cohort aggregation; verify fifteen requests/four files, threshold transitions, unknown/zero totals and overlapping stage counts without percentage or ETA output.
- [x] 3.4 Implement compact batch activity and expanded real request activity with on-demand pagination/cancellation; verify disclosure state, missing observations, late responses, and organization/submission/session changes cannot leak or duplicate activity.

## 4. Freshness, completion and nonblocking navigation

- [x] 4.1 Track separate execution/stage/outcome/activity availability and last successful read metadata with preserved execution fallback; verify stage-only gaps, all-read loss, stalls, recovery and processing failures display distinct truthful states and stale counts are labeled.
- [x] 4.2 Connect accepted/awaiting outcome totals and recorded accepted-run completion categories with coverage/as-of metadata; verify mixed 6/9 fixture, independent summary outage, in-flight coverage disagreement, Human-resolved and superseded-but-accepted accounting.
- [x] 4.3 Preserve early/final batch-filtered View cases, background processing, banner counters, multi-submission selection and reload discovery; verify closing/reopening or browsing does not submit or restart work and current case results stay separate from recorded-run categories.
- [x] 4.4 Document production translations and design-only exclusions in frontend/progress documentation; verify no mock scenario/autoplay/replay/feature controls, sample-case creation, hardcoded counts or paid provider calls enter production.

- [x] 4.5 Recover transient outcome-summary failure after terminal execution through the shared bounded scheduler without reopening; verify timeout/backoff, hidden-page pause/resume, successful/unsupported-coverage stop conditions and scope/authorization cancellation without job restart.

## 5. Accessibility and responsive presentation

- [x] 5.1 Implement system reduced motion and pause-motion preference without affecting polling or execution; verify no slide/float/scene animation under either preference while counters and result links continue updating.
- [x] 5.2 Preserve dialog opening/closing focus, keyboard controls, expanded detail state and stable meaningful-state announcements; verify unchanged polls do not move focus or repeat announcements and labels do not depend on color alone.
- [x] 5.3 Match desktop two-column and 390px stacked composition, readable labels, internal scrolling and usable actions; verify rendered geometry/contrast for normal, outage, failure, recap and completion and record comparable app/mock captures.

## 6. Integrated acceptance and review evidence

- [x] 6.1 Run the integrated nine-scenario matrix plus all-failed, blocked-versus-queued mixed cohorts, legacy, unknown/zero, stale/out-of-order, Human-resolved acceptance, superseded accepted runs, terminal-summary recovery and scope-recovery cases using offline synthetic fixtures; verify thousand-request inspection remains bounded without claiming new processing capacity.
- [x] 6.2 Run affected backend tests/contracts and frontend typecheck, scoped tests and production build; verify existing 074 behavior and relevant owner-application acceptance remain green, recording actual commands/results and build identity.
- [x] 6.3 Complete matched 1440px/390px app-versus-pinned-mock visual review for every scene and primary state with reduced-motion/expanded-detail coverage; verify every comparison-matrix item has evidence or a user-approved scope disposition before completion.
- [x] 6.4 Record final implementation/verification links and remaining review limits in task 078, synchronize task/index/backlog status and validate OpenSpec/backlog/local links; verify no other story's status is changed by inference.

## Workflow follow-up

- The user reviewed the plan through explore/update/propose and requested apply on November 29, 2026. Final delivery review remains separate from automated verification.
- Sync/archive, commits and pushes require a subsequent user request; preserve completed story 074 and its archived evidence.
