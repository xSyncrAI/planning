---
name: xsyncrai-update
description: Revise an existing xSyncrAI OpenSpec plan and its linked task notes while preserving project scope and story mapping.
---

# xSyncrAI update

Use this wrapper for xSyncrAI-specific update work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-update-change** from the current skill catalog or the checkout's `.agents/skills/openspec-update-change/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Resolve the linked active change and use the underlying update skill's reconciliation and confirmation process. This operation edits planning artifacts, not implementation. Reconcile the requested revision across existing artifacts and affected source documentation only within authorized scope. Do not create a new intent, expand backlog acceptance, or advance missing artifacts by assumption.

Update the task's short decision/open-question notes and links after accepted revisions. If existing implementation no longer satisfies the revised contract, document the gap and the need for apply/review; do not silently retain an unqualified completion claim or reopen unrelated stories. Keep backlog JSON and task/index status consistent when an authorized scope/status revision requires them.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
