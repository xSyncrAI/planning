---
name: xsyncrai-apply
description: Implement an approved xSyncrAI OpenSpec change and record service verification and consistent task/backlog progress.
---

# xSyncrAI apply

Use this wrapper for xSyncrAI-specific apply work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-apply-change** from the current skill catalog or the checkout's `.agents/skills/openspec-apply-change/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Map the selected change to its story record and inspect actual source/tests. Use the underlying apply skill, including its apply instructions, blockers, authoritative task paths, and refreshed progress. Implement only the approved change. Record task/index/backlog progress by exact story ID; do not count proposal completion as implementation.

Run checks appropriate to the service and changed behavior using its README. Record executed commands/results and material limitations in the task; leave detailed checkboxes in the OpenSpec artifact. If acceptance and implementation disagree, surface the discrepancy rather than dropping a requirement or inventing evidence. On completion summarize delivery and review readiness with a status justified by evidence. Do not archive, commit, or push as a side effect of apply.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
