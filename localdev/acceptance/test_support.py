"""Acceptance tooling checks independent of Docker/browser prerequisites."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from localdev.acceptance.app import factory
from src.apis import create_app


def test_probes_only_in_acceptance_composition():
    normal = create_app().openapi()["paths"]
    acceptance = factory().openapi()["paths"]
    assert not any(path.startswith("/api/acceptance") for path in normal)
    path = "/api/acceptance/{organization_id}/records/{id}"
    assert set(acceptance[path]) == {"get", "post"}
