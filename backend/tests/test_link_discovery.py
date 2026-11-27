"""Owner discovery query/authority boundaries and shared correction policy."""

from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams

from src import link_discovery as service
from src.apis import create_app
from src.apis.link_discovery import LinkCitation, LinkContext, LinkPage, LinkTarget
from src.authorization import AccessDenied
from src.case_inspection import encode
from src.config import Settings


def request(q=""):
    return SimpleNamespace(
        query_params=QueryParams(q), url=SimpleNamespace(path="/targets")
    )


@pytest.mark.parametrize(
    "q",
    [
        "",
        "relation=unknown",
        "relation=po&line_id=bad",
        "relation=po_line",
        "relation=receipt&line_id=bad",
        "relation=po&limit=101",
        "relation=po&limit=0",
        "relation=po&q=",
        "relation=po&q=" + "x" * 201,
        "relation=po&relation=po",
        "relation=po&extra=1",
        "relation=po&cursor=",
    ],
)
def test_rejects_invalid_parameters(q):
    with pytest.raises(AccessDenied) as exc:
        service.parameters(request(q))
    assert exc.value.status == 422


def test_line_scope_and_literal_query():
    line = uuid4()
    _, relation, selected, search, limit = service.parameters(
        request(
            urlencode(
                dict(relation="receipt", line_id=str(line), q="%_literal", limit=1)
            )
        )
    )
    assert (relation, selected, search, limit) == ("receipt", line, "%_literal", 1)
    with pytest.raises(AccessDenied):
        service.parameters(request("q=forbidden"), "supplier")


def test_cursor_cannot_change_scope_or_version():
    token = encode([1, ["case", "po", 25], ["1"], [str(uuid4())]])
    assert service.boundary(token, ["case", "po", 25], ["1"])
    for binding, identity, code in [
        (["foreign"], ["1"], "invalid_case_query"),
        (["case", "po", 25], ["2"], "version_conflict"),
    ]:
        with pytest.raises(AccessDenied) as exc:
            service.boundary(token, binding, identity)
        assert exc.value.code == code
    for value in [[True], [], ["not-a-uuid"], [str(uuid4()), str(uuid4())]]:
        with pytest.raises(AccessDenied):
            service.boundary(encode([1, [], [], value]), [], [])


def test_owner_only_before_any_projection():
    with pytest.raises(AccessDenied) as exc:
        service.discover(
            request("relation=po"), Mock(), SimpleNamespace(role="viewer"), uuid4()
        )
    assert exc.value.status == 403


@pytest.mark.parametrize("relation", list(service.policy.RELATIONS))
def test_confirmation_uses_existing_ambiguity_and_compatibility_policy(relation):
    p = service.policy
    with (
        patch.object(p, "unambiguous", return_value=False) as ambiguity,
        patch.object(p, "compatible", return_value=True),
    ):
        assert service.confirmation(
            None, "org", "batch", relation, {"classifications": {}}, {}, {}, None
        ) == (False, "ambiguous_reference")
        ambiguity.assert_called_once()
    with (
        patch.object(p, "unambiguous", return_value=True),
        patch.object(p, "compatible", return_value=False) as compatibility,
    ):
        assert service.confirmation(
            None, "org", "batch", relation, {"classifications": {}}, {}, {}, None
        ) == (False, "incompatible_reference")
        compatibility.assert_called_once()
    assert service.confirmation(
        None,
        "org",
        "batch",
        relation,
        {"classifications": {"x": "conflict"}},
        {},
        {},
        None,
    ) == (False, "invalid_interpretation")


def test_page_is_bounded_and_contextual():
    ids = [uuid4(), uuid4()]
    first = service.page(
        request("relation=po&limit=1"),
        {"relation": "po", "limit": "1"},
        {},
        [{"id": x} for x in ids],
        1,
        ["case"],
        ["version"],
    )
    assert first["items"] == [{"id": ids[0]}]
    assert service.boundary(first["next_cursor"], ["case"], ["version"]) == ids[0]
    assert "relation=po" in first["next_url"]


def test_new_routes_recheck_auth_and_have_closed_bounded_wire_models():
    app = create_app(Settings(_env_file=None, account_local_http=True))
    with TestClient(app) as client:
        for suffix in [
            "/link-targets?relation=po",
            f"/link-targets/po/{uuid4()}/citations",
        ]:
            path = f"/api/v1/organizations/{uuid4()}/cases/{uuid4()}" + suffix
            assert client.get(path).status_code == 401
            client.cookies.set("xs_owner_local", "a" * 43)
            assert client.get(path).status_code == 503
            client.cookies.clear()
    schema = app.openapi()
    paths = [p for p in schema["paths"] if "link-targets" in p]
    assert len(paths) == 2 and all(set(schema["paths"][p]) == {"get"} for p in paths)
    for path in paths:
        params = {p["name"]: p for p in schema["paths"][path]["get"]["parameters"]}
        assert params["limit"]["schema"]["default"] == 25
        assert params["cursor"]["schema"]["maxLength"] == 4096
    for model in [LinkTarget, LinkCitation, LinkContext, LinkPage[LinkTarget]]:
        assert model.model_json_schema()["additionalProperties"] is False


@pytest.mark.parametrize("bad", [None, [], 1, "invalid"])
def test_corrupt_target_classification_is_safe_unavailability(bad):
    with pytest.raises(AccessDenied) as exc:
        service.confirmation(
            None, "org", "batch", "po_line", {"classifications": bad}, {}, {}, None
        )
    assert exc.value.status == 503


def test_multiple_legacy_confirmed_po_links_supply_no_arbitrary_parent():
    org, case, rev, batch = [uuid4() for _ in range(4)]
    row = dict(id=case, revision_id=rev, batch_id=batch, version=1, input_revision=1)
    links = [dict(po_version_id=uuid4(), state="confirmed") for _ in range(2)]
    with (
        patch.object(service, "get_case", return_value=row),
        patch.object(service.policy, "scalar", return_value=1),
        patch.object(service.policy, "rows", return_value=[{}]),
        patch.object(service.policy, "effective_links", return_value=links),
    ):
        result = service.scope(
            None,
            SimpleNamespace(role="owner", organization_id=org),
            case,
            "po_line",
            None,
        )
    assert result[4] is None
