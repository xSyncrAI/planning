"""Held-out sealing tool for xSyncrAI-019.

Public code only: scenario-type templates, manifest parsing, checks and sealing. Concrete held-out
values, labels, seeds and the sealed-ID mapping exist only under a private root outside the
repository, produced by the story owner. Runtime services must never import this package.
"""

TOOL_VERSION = "0.1.0"
