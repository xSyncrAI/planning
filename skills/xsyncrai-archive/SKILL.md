---
name: xsyncrai-archive
description: Archive a reviewed xSyncrAI OpenSpec change, sync eligible specs, and refresh project task and documentation links.
---

# xSyncrAI archive

Use this wrapper for xSyncrAI-specific archive work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-archive-change** from the current skill catalog or the checkout's `.agents/skills/openspec-archive-change/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Resolve the linked change and run the underlying archive skill, including artifact/task completion checks, delta assessment, required choices, inline sync when selected, post-sync verification, and collision-safe date naming. A project task marked Done is not a substitute for CLI task counts or review evidence. Recognize review/archival authorization already given; do not invent a new project approval gate.

After successful archival, update active change links in the affected task, service README, and other current callers to the actual archive path returned/resolved by the workflow. Record the review/archival event and specification validation briefly. Preserve verification evidence and archived artifacts. Update backlog status only when supported; report any warnings or incomplete work accurately. Verify links, active-change inventory, and backlog consistency. Archiving never implies committing or pushing.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
