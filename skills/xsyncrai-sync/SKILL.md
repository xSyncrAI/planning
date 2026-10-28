---
name: xsyncrai-sync
description: Sync an xSyncrAI change into maintained OpenSpec specs and record the result without archiving or asserting implementation completion.
---

# xSyncrAI sync

Use this wrapper for xSyncrAI-specific sync work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-sync-specs** from the current skill catalog or the checkout's `.agents/skills/openspec-sync-specs/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Resolve the story/change mapping and run the underlying sync skill. Use its CLI-resolved delta paths, current rule snapshot, semantic merge, purpose/scenario preservation, and validation. Do not use broad file copies or infer implementation completion from a successful spec merge.

Record a brief sync result with links to maintained capabilities in the existing task record, or create a minimal linked record if absent and authorized by this sync request. Leave the active change in place. Preserve story status unless separate evidence justifies an authorized status update. Report validation and remaining implementation/review work; do not archive.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
