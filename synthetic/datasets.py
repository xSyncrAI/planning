"""Selectable development datasets (xSyncrAI-020 design D1, D2, D5).

`v0.1` stays the default everywhere. Standard library only, like the generator. There is no
held-out dataset here; held-out material is generated only by `synthetic.heldout`.
"""

import datetime
from pathlib import Path

from synthetic import DATASET_VERSION

PACKAGE = Path(__file__).resolve().parent
DEFAULT = DATASET_VERSION
CURRENT = "v0.2"

# Constant across v0.2 and non-semantic: lengths that v0.1 and held-out generation cannot produce.
V02_IDENTITY_FORM = {"extra_id_digits": 2, "key_length": 30, "message_id_length": 20}
# Before the v0.1 windows (from August 2026) and the held-out windows (from October 2026).
V02_WINDOWS = {
    "invoice": (datetime.date(2026, 6, 12), 18),
    "po": (datetime.date(2026, 4, 1), 20),
    "receipt": (datetime.date(2026, 5, 1), 25),
    "notice": (datetime.date(2026, 5, 4), 14),
    "message": (datetime.date(2026, 6, 12), 18),
}
NAMES = (DEFAULT, CURRENT)


def catalogue_root(version):
    return PACKAGE / "catalog" / version / "development"


def golden_path(version):
    return PACKAGE / "golden" / f"{version}-development.json"


def render_golden_path(version):
    return PACKAGE / "golden" / f"{version}-development-render.json"


def generator_kwargs(version):
    """Arguments that select a dataset; v0.1 needs none, so its code path is the unchanged default."""
    if version == DEFAULT:
        return {}
    if version == CURRENT:
        return {"dataset_version": CURRENT, "identity_form": V02_IDENTITY_FORM, "windows": V02_WINDOWS}
    raise ValueError(f"unknown dataset {version!r}")
