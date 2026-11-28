# 077 baseline review

Run from repository root with the existing Node 24/Python environments and Docker:

```sh
PATH=/opt/homebrew/opt/node@24/bin:$PATH PYTHONPATH=.:backend backend/.venv/bin/python -m scripts.verify_review_parity_baseline
```

This harness owns a fresh random Compose project, real sessions/API/PostgreSQL and
persisted synthetic 075 price cases. It captures the pinned native mock and current
app at 1440x1100 and 390x1100, device scale 1, zoom 100%, reduced motion, scroll top.
The mock toast and automatic case/source/check reads must settle before captures.
Business fingerprints are compared before/after browsing. Cleanup targets only the
created project. No paid provider or retained environment is used.

Reference content hashes, source revision, browser, fonts and scenario identity are
in [manifest](baseline/manifest.json); served image IDs are in [runtime](baseline/runtime.txt).

## Observed differences

- G01: same nominal sidebar width, but organization card, brand/account grouping,
  navigation spacing and content type/spacing differ. Real long organization identity
  wraps; the mock's short fixed Acme identity cannot be copied as a fix.
- G02: current generic Review queue h1 displaces the mock exception heading to copy.
- G03: current cards are much taller, purple outlined, icon-free, with scope/coverage
  prose in the primary reading area. At 390px they form four full-width cards; the
  mock uses two compact columns. Exact mixed-currency data must still fit.
- G04: large search/type controls and permanently exposed UUID fields dominate the
  queue. The mock uses one compact filter row; advanced filters must remain reachable.
- G05/G06: supplier and invoice/PO are separate columns; initials and authoritative
  result column are absent. Source inspection confirms the missing data projection.
- G07: current 118px rows and repeated processing/freshness text are markedly taller
  than the reference; badges, primary identity and secondary detail need recomposition.
- G08/G09: desktop sidebar and batch strip are absent. At narrow width the mock stacks
  its insight and batch cards; implementation needs real scoped data and the pending
  batch-scope decision rather than sample claims.
- G10: case identity is inside a large summary after a generic heading; mock uses
  invoice/supplier heading and compact metadata before comparison.
- G11: seeded legacy cases have empty comparison values; the mock has full price
  comparison. This data difference cannot validate a new comparison presentation;
  current pipeline multi-line/shared/duplicate scenarios remain required for acceptance.
- G12/G13: app correction, relationships, source/history/run/decision sections are
  large independent vertically stacked panels; mock groups source/history beside
  explanation/check/decision content. Preserve these working controls while composing.
- G14: baseline captures establish structural differences only. Full state/control,
  keyboard/contrast/reduced-motion/foreground recovery and independent final direct
  mock comparison remain open in the [interaction matrix](interaction-matrix.md).

All visual gaps remain OPEN; no approved disposition or visual acceptance is claimed.
Earlier exploratory captures were replaced because a toast or loading reads appeared.
Final baseline evidence must come from the settling-aware harness run.

## Scope decision still needed

The proposal requires an explicit choice for multi-batch queues: show the suggested
candidate's batch (labeled), or use an organization summary unless batch-filtered.
Neither the apply invocation nor elapsed time selects an option. No dependent batch
projection/UI is implemented until that choice arrives.
