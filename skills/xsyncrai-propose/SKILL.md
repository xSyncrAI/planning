---
name: xsyncrai-propose
description: Plan an xSyncrAI backlog story with OpenSpec artifacts and a linked project task record; no implementation.
---

# xSyncrAI propose

Use this wrapper for xSyncrAI-specific propose work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-propose** from the current skill catalog or the checkout's `.agents/skills/openspec-propose/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Resolve the exact backlog story and dependencies before proposing. Read existing task/change links to avoid creating a duplicate active change. Use the underlying propose skill to scaffold through the CLI and create schema-required artifacts from current instructions. Link the proposal to the story and owning project documents.

Create or update the concise `tasks/xSyncrAI-###.md` record and index as part of the requested proposal. Record the OpenSpec slug and artifact links, confirmed scope, open questions, and pending verification. Keep detailed acceptance scenarios and implementation checkboxes in OpenSpec. A completed proposal is not implemented work; preserve the applicable planning status. Validate the proposal, then report the apply handoff without starting it.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
