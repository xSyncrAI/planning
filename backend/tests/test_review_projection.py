"""077 contracts and authority are separate from synthetic browser presentation."""

import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from src.apis import create_app
from src.case_models import QueueResult, ReviewContext
from src.config import Settings


def test_published_projection_examples_are_bounded_and_honest():
    examples = json.loads(
        (
            Path(__file__).parents[1] / "contracts/examples/review-projection.json"
        ).read_text()
    )
    for e in examples:
        model = {"QueueResult": QueueResult, "ReviewContext": ReviewContext}[
            e["component"]
        ]
        model.model_validate(e["value"])
    mixed = examples[0]["value"]
    assert mixed["totals"]["passed"] == "2" and mixed["totals"]["human_resolved"] == "1"
    context = examples[1]["value"]
    assert context["batch"]["id"] == context["candidate"]["batch_id"]
    assert examples[2]["value"]["candidate"] is None


def test_context_route_is_static_read_only_and_requires_current_authority():
    app = create_app(Settings(_env_file=None, account_local_http=True))
    path = "/api/v1/organizations/{organization_id}/cases/review-context"
    operation = app.openapi()["paths"][path]
    assert set(operation) == {"get"}
    names = {p["name"] for p in operation["get"]["parameters"]}
    assert "case_id" not in names and not {"limit", "cursor"} & names
    assert {"q", "status", "cohort", "type", "supplier_id", "batch_id"} <= names
    with TestClient(app) as client:
        url = path.replace("{organization_id}", str(uuid4()))
        assert client.get(url).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        response = client.get(url)
        assert (
            response.status_code == 503
            and response.headers["cache-control"] == "no-store"
        )


def test_pdf_route_passes_one_model_and_one_value(monkeypatch):
    from types import SimpleNamespace

    from src import pdf_inspection
    from src.apis import cases

    expected = object()
    monkeypatch.setattr(pdf_inspection, "read", lambda *args: expected)

    def response(model, value, **kwargs):
        assert model.__name__ == "PdfExtractionPage" and value is expected
        return "validated"

    monkeypatch.setattr(cases, "response", response)
    request = SimpleNamespace(path_params={"case_id": str(uuid4())})
    assert cases.pdf_extraction(request, None, None) == "validated"
