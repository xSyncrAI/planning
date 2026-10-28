---
name: xsyncrai-explore
description: Explore an xSyncrAI story using current project sources and OpenSpec, with concise task notes when capture is authorized.
---

# xSyncrAI explore

Use this wrapper for xSyncrAI-specific explore work.

1. Read the [shared project workflow conventions](../xsyncrai-project-context/references/spec-driven-development.md). If installed separately, locate that reference in the xSyncrAI checkout under `skills/xsyncrai-project-context/references/`.
2. Locate, read, and follow **openspec-explore** from the current skill catalog or the checkout's `.agents/skills/openspec-explore/SKILL.md`. Follow the shared conventions for story mapping, source selection, task records, and backlog consistency alongside that workflow.
3. Apply the operation-specific instructions below. State that you are using this wrapper and the underlying skill.

## This operation

Investigate the story, current code, dependencies, and relevant maintained specs using the underlying explore skill. Separate confirmed decisions, proposals, and unresolved questions. Do not implement or automatically create an OpenSpec change.

Plain exploration is read-only, including task files. If the user explicitly requests recording the exploration in `tasks/`, that authorizes concise task notes and its index entry for the named scope; it does not authorize a proposal or implementation. Otherwise follow the underlying skill's capture-confirmation requirements. Name the intended task/artifact files before a capture question, recognizing any already explicit authorization. Record links and decisions rather than a transcript; do not mark the story In Progress simply for discussing it.

## Handoff

Report the story ID, selected change, task-file path, outcome, relevant checks/limitations, and next appropriate workflow. Do not start that next workflow automatically.
