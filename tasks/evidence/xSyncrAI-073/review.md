# xSyncrAI-073 theme verification — November 25, 2026

## Scope and reproducibility

Production frontend build, Chromium headless, 1440×1000 and 390×1000 viewports. API responses are explicitly synthetic in-memory fixtures. No real account, evidence store, database, provider or policy was changed. Processing and source component previews are isolated builds, absent from the product router. Correction/history/rerun controls in this checkout are inline rather than modal; the available creation dialog and isolated source dialog exercise shared portal defaults.

Run from frontend with Node 24.22.1:

```sh
npm run check
npm run build
./node_modules/.bin/vite build --config acceptance/theme-preview.config.mjs
npm run preview -- --port 5192 --strictPort
# In a second terminal:
node acceptance/theme-review.mjs
```

The second build creates only an ignored dist/theme-preview fixture; a normal product build does not include it. See [browser-results](browser-results.json) for route/state captures and computed browser colors, and [contrast](contrast.json) for measured foreground/background pairs.

## Verification results

- Frontend check passed: TypeScript, lint (existing React ref warnings), 463 tests in 26 files, consumer contract validation and four contract-tool tests. Account, session/frame-transition, overview/intake/AnalysisStart, queue, explanation/source, correction/history/rerun regressions remain covered.
- Production build passed. Existing large-chunk warning remains (approximately 1.32 MB render chunk); no dependency changes.
- 29 desktop/narrow fixture captures passed. Desktop and narrow browser checks assert no page-level horizontal overflow. Captures include login focus, missing-reset-token feedback, Overview, Evaluation placeholder, Evidence library, queue, batch upload/readiness, case, expanded long explanation, correction preparation, creation dialog, service failure, processing-palette preview and original CSV source component preview. Narrow navigation opens, focuses its close control and dismisses with Escape; creation dialog also dismisses with Escape.
- Reduced-motion contexts are used; no runtime animation was introduced. Screenshots disable transient animations and reset scroll so fixed navigation and focus are reviewable.
- Semantic chips now use darker amber/green/red/blue with white text: sampled ratios 5.05–5.82:1. Primary/hover text: 6.34/9.08:1; explanation: 6.58:1; focus on white/header/canvas: 4.28–4.96:1; light navigation focus on navy: 8.23:1. Neutral input boundaries: 3.45:1. Decorative button ripples are disabled so focus does not lighten filled action colors; indigo outlines remain. Disabled controls remain visually distinct and are exempt from enabled-control contrast requirements.

## Visual review

Inspected desktop Overview, desktop/narrow account, case explanation, creation dialog, processing component preview and source component preview. Cool canvas, white content, navy navigation and indigo actions are consistent; semantic cues remain distinct. Long explanation and evidence table content wrap/read clearly. The processing preview explicitly states no analysis is running and does not implement 074 telemetry. Evaluation remains an honest placeholder. The source preview renders the actual SourceQuickLook component over synthetic original CSV bytes, including a selected cited field.

## Limitations

This is presentation acceptance with synthetic API fixtures, not a fresh end-to-end service or paid-provider acceptance. Some deliberately unprovided fixture endpoints display honest unavailable states; those are useful error-state evidence, not runtime defects. Contrast measurements cover representative role pairs, not an exhaustive automated accessibility audit of every possible content combination. Existing ref lint and bundle warnings remain. No archive, main-spec sync, commit, push or demo deployment occurred.
