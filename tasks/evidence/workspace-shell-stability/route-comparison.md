# Route and history probe: before and after

Headed installed Chrome (Playwright) against the local demo stack, signed-in synthetic owner
(Alder Demo Supply), viewport 1440x900. Non-GET API requests were blocked. "Before" is the
c21b3a5 frontend image; "After" is this branch rebased on 745afcc. The first table uses
normal responses; the second delays `/auth/me` by 400 ms.

Columns: minimum sidebar labels visible during the transition · page heading during the
check · distinct destination heading positions · visible footer moves (y range) · held
duration · ✓ = the sidebar click navigated.

S10-S11 after: the 839→870 footer move is the Batches list loading past the fold (the
demo org gained a third batch between the runs), not a shell change.

## Normal responses

| Step | Before: sidebar labels (min) · heading · destination heading positions · visible footer moves (range) · held | After |
| --- | --- | --- |
| S1 open overview | 0/6 · gone · 2 · 0 (523–523) · 0ms | 0/6 · gone · 2 · 0 (839–839) · 0ms |
| S2 sidebar Batches | 0/6 · gone · 2 · 3 (411–522) · 65ms · ✓ | 6/6 · kept · 2 · 0 (839–839) · 51ms · ✓ |
| S3 open batch detail | 0/6 · gone · 3 · 2 (295–522) · 58ms | 6/6 · kept · 3 · 0 (839–839) · 25ms |
| S4 sidebar Review queue | 0/6 · gone · 1 · 0 (522–522) · 82ms · ✓ | 6/6 · kept · 1 · 0 (839–839) · 65ms · ✓ |
| S5 open case | 0/6 · gone · 2 · 1 (494–522) · 21ms | 6/6 · kept · 2 · 0 (839–839) · 35ms |
| S6 back | 0/6 · gone · 2 · 0 (522–522) · 27ms | 6/6 · kept · 2 · 0 (839–839) · 26ms |
| S7 back | 0/6 · gone · 1 · 2 (404–522) · 29ms | 6/6 · kept · 1 · 0 (839–839) · 28ms |
| S8 forward | 0/6 · gone · 2 · 0 (522–522) · 23ms | 6/6 · kept · 2 · 0 (839–839) · 34ms |
| S9 sidebar Overview after tab return | 0/6 · gone · 2 · 1 (522–660) · 76ms · ✓ | 6/6 · kept · 2 · 0 (839–839) · 35ms · ✓ |
| S10 sidebar Batches after app switch | 0/6 · gone · 2 · 3 (522–652) · 72ms · ✓ | 6/6 · kept · 2 · 1 (839–870) · 32ms · ✓ |
| S11 keyboard Review queue | 0/6 · gone · 2 · 2 (522–871) · 50ms | 6/6 · kept · 2 · 2 (839–871) · 43ms |
| S12 scrolled, switch tab | 6/6 · kept · 1 · 0 (871–871) · 0ms | 6/6 · kept · 1 · 0 (871–871) · 0ms |
| S12 return | 6/6 · kept · 1 · 0 (871–871) · 0ms | 6/6 · kept · 1 · 0 (871–871) · 0ms |

## /auth/me delayed by 400 ms

| Step | Before: sidebar labels (min) · heading · destination heading positions · visible footer moves (range) · held | After |
| --- | --- | --- |
| S1 open overview | 0/6 · gone · 2 · 0 (523–523) · 0ms | 0/6 · gone · 2 · 0 (839–839) · 0ms |
| S2 sidebar Batches | 0/6 · gone · 2 · 3 (411–522) · 428ms · ✓ | 6/6 · kept · 2 · 0 (839–839) · 420ms · ✓ |
| S3 open batch detail | 0/6 · gone · 3 · 3 (267–522) · 416ms | 6/6 · kept · 3 · 0 (839–839) · 423ms |
| S4 sidebar Review queue | 0/6 · gone · 1 · 0 (522–522) · 455ms · ✓ | 6/6 · kept · 1 · 0 (839–839) · 439ms · ✓ |
| S5 open case | 0/6 · gone · 2 · 1 (494–522) · 422ms | 6/6 · kept · 2 · 0 (839–839) · 417ms |
| S6 back | 0/6 · gone · 2 · 0 (522–522) · 423ms | 6/6 · kept · 2 · 0 (839–839) · 428ms |
| S7 back | 0/6 · gone · 1 · 2 (404–522) · 418ms | 6/6 · kept · 1 · 0 (839–839) · 414ms |
| S8 forward | 0/6 · gone · 3 · 0 (522–522) · 426ms | 6/6 · kept · 2 · 0 (839–839) · 420ms |
| S9 sidebar Overview after tab return | 0/6 · gone · 2 · 1 (522–660) · 416ms · ✓ | 6/6 · kept · 2 · 0 (839–839) · 420ms · ✓ |
| S10 sidebar Batches after app switch | 0/6 · gone · 2 · 3 (522–652) · 424ms · ✓ | 6/6 · kept · 2 · 1 (839–870) · 417ms · ✓ |
| S11 keyboard Review queue | 0/6 · gone · 2 · 2 (522–871) · 437ms | 6/6 · kept · 2 · 2 (839–871) · 424ms |
| S12 scrolled, switch tab | 6/6 · kept · 1 · 0 (871–871) · 0ms | 6/6 · kept · 1 · 0 (871–871) · 0ms |
| S12 return | 6/6 · kept · 1 · 0 (871–871) · 0ms | 6/6 · kept · 1 · 0 (871–871) · 0ms |
