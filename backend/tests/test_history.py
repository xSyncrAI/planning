"""History isolation, bounded paging and exact value contracts."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams

from src import case_history as history
from src.apis import create_app
from src.authorization import AccessDenied
from src.case_inspection import encode
from src.config import Settings


def request(query="", path="/history"):
    return SimpleNamespace(
        query_params=QueryParams(query), url=SimpleNamespace(path=path)
    )


@pytest.mark.parametrize("boundary", [[True], [-1], [2], ["0"], [0, 1]])
def test_paging_rejects_forged_offsets(boundary):
    token = encode([1, ["org"], ["version"], boundary])
    with pytest.raises(AccessDenied) as exc:
        history.page(
            request(urlencode({"cursor": token})), {}, [1], ["org"], ["version"]
        )
    assert exc.value.code == "invalid_case_query"


def test_page_scope_and_version_cannot_be_rebound():
    token = encode([1, ["case", "run"], ["result", "version"], [0]])
    for scope, identity, code in (
        (["other"], ["result", "version"], "invalid_case_query"),
        (["case", "run"], ["other"], "version_conflict"),
    ):
        with pytest.raises(AccessDenied) as exc:
            history.page(
                request(urlencode({"cursor": token})), {}, [1], scope, identity
            )
        assert exc.value.code == code


def test_bounded_continuation_preserves_exact_items():
    first = history.page(
        request("limit=1"), {}, ["first", "second"], ["case"], ["version"]
    )
    assert first["items"] == ["first"]
    second = history.page(
        request(first["next_url"].split("?")[1]),
        {},
        ["first", "second"],
        ["case"],
        ["version"],
    )
    assert second["items"] == ["second"] and second["next_cursor"] is None


@pytest.mark.parametrize(
    "suffix",
    [
        "/revisions",
        "/runs",
        "/runs/" + str(uuid4()),
        "/runs/" + str(uuid4()) + "/checks",
    ],
)
def test_history_rechecks_auth_and_dependency(suffix):
    app = create_app(Settings(_env_file=None, account_local_http=True))
    with TestClient(app) as client:
        url = f"/api/v1/organizations/{uuid4()}/cases/{uuid4()}" + suffix
        assert client.get(url).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        r = client.get(url)
        assert r.status_code == 503 and r.headers["cache-control"] == "no-store"


def test_unknown_run_is_not_current_result_fallback():
    with patch("src.case_history.rows", return_value=[]):
        with pytest.raises(AccessDenied) as exc:
            history.load_run(
                Mock(),
                SimpleNamespace(organization_id=uuid4()),
                {"id": uuid4()},
                uuid4(),
            )
        assert exc.value.status == 404


def test_original_inputs_and_links_are_run_pinned():
    run, case = uuid4(), uuid4()
    p = SimpleNamespace(organization_id=uuid4())
    data = {
        "input": {
            "case_input": {
                "header": {
                    "po_number": "PO-OLD",
                    "invoice_total": None,
                    "storage_key": "private",
                },
                "lines": [
                    {
                        "line_id": str(uuid4()),
                        "quantity": "123456.789",
                        "private_path": "never",
                    }
                ],
            }
        },
        "snapshot_context": {
            "links": [
                {
                    "case_id": str(case),
                    "id": str(uuid4()),
                    "state": "confirmed",
                    "po_version_id": str(uuid4()),
                    "storage_key": "never",
                },
                {"case_id": str(uuid4()), "state": "confirmed"},
            ]
        },
    }
    entry = {"id": str(run), "availability": "not_produced"}
    values = history.records(None, p, {"id": case}, entry, data, "inputs", [])
    assert values[0][2]["header"] == {"po_number": "PO-OLD", "invoice_total": None}
    links = history.records(None, p, {"id": case}, entry, data, "evidence", [])
    assert len(links) == 1 and "storage_key" not in links[0][2]
    lines = history.records(None, p, {"id": case}, entry, data, "lines", [])
    assert lines[0][2]["quantity"] == "123456.789"


def test_pending_run_never_fabricates_findings():
    assert (
        history.records(
            None,
            None,
            {"id": uuid4()},
            {"id": str(uuid4()), "availability": "not_produced"},
            {},
            "checks",
            [],
        )
        == []
    )


def test_legacy_decisions_do_not_acquire_invented_acceptance_proof():
    decision, issue, observation = uuid4(), uuid4(), uuid4()
    current = dict(
        decision_id=decision,
        issue_id=issue,
        observation_id=observation,
        applicable=True,
        reason="applicable",
    )
    with patch("src.case_history.rows", side_effect=[[], [current]]):
        result = history.records(
            None,
            SimpleNamespace(organization_id=uuid4()),
            {"id": uuid4()},
            {"id": str(uuid4())},
            {},
            "decisions",
            [],
        )
    assert result[0][2]["at_acceptance"] is None
    assert result[0][2]["currently_applicable"] is True


def test_exact_fragment_is_json_not_float_conversion():
    value = {"amount": "999999999999.99", "unknown": None, "text": "α" * 5000}
    assert json.loads(history.serialized(value)) == value


def test_history_openapi_bounded_and_read_only():
    schema = create_app(Settings(_env_file=None)).openapi()
    routes = {k: v for k, v in schema["paths"].items() if "/runs" in k}
    assert len(routes) == 11
    assert all(set(v) == {"get"} for v in routes.values())
    assert (
        schema["components"]["schemas"]["HistoryItem"]["additionalProperties"] is False
    )
    assert (
        schema["components"]["schemas"]["HistoryFragment"]["properties"]["text"][
            "maxLength"
        ]
        == 4096
    )


@pytest.mark.parametrize(
    "fixture",
    [
        "application",
        "matching-exact",
        "matching-alias",
        "pdf",
        "pdf-clean",
        "pdf-persisted",
    ],
)
def test_supported_v2_v3_v4_history_maps_recorded_results_offline(fixture):
    from pathlib import Path

    from src.sync_mapping import hydrate

    root = Path(__file__).parent / "integration"
    envelope = json.loads((root / (fixture + "-envelope.json")).read_text())
    payload = json.loads((root / (fixture + "-result.json")).read_text())
    env = hydrate({"envelope": envelope}, None)
    data = {
        "envelope": envelope,
        "payload": payload,
        "input": envelope["request"],
        "snapshot_context": envelope["context"],
    }
    p = SimpleNamespace(organization_id=env.request.organization_id)
    row = {"id": env.request.case_id}
    entry = {"id": str(env.request.request_id), "availability": "available"}
    for kind in (
        "inputs",
        "lines",
        "checks",
        "explanation",
        "citations",
        "participations",
        "versions",
    ):
        values = history.records(None, p, row, entry, data, kind, [])
        assert values, kind
        if kind == "versions":
            assert values[0][2]["graph_version"] == payload["graph_version"]
            assert all(
                set(v)
                <= {
                    "mode",
                    "model",
                    "parser_version",
                    "prompt_version",
                    "tool_version",
                    "schema_version",
                }
                for v in values[0][2]["provider_configuration"].values()
            )
        for _identity, _label, value in values:
            assert json.loads(history.serialized(value)) == value
    if env.transport_version == "durable-business-v4":
        pdfcase = next(
            m
            for m in env.context.registry
            if any(
                d.profile == "pdf"
                and d.source_records[0]["id"] == m["source_record_id"]
                for d in env.documents
            )
        )
        data["input"] = {**data["input"], "case_input": pdfcase}
        values = history.records(
            None, p, {"id": pdfcase["case_id"]}, entry, data, "inputs", []
        )
        assert any(v.get("layer") == "run_effective" for _, _, v in values)
        assert any(label == "Original retained extraction" for _, label, _ in values)


def test_new_reads_fail_safely_for_corrupt_required_projection():
    p = SimpleNamespace(organization_id=uuid4())
    with patch("src.case_history.selected", side_effect=KeyError("private-internal")):
        with pytest.raises(AccessDenied) as exc:
            history.collection(request(), None, p, uuid4(), uuid4(), "inputs")
        assert exc.value.status == 503 and exc.value.code == "dependency_unavailable"


def test_source_authority_drift_invalidates_fragment_identity():
    row = {
        "version": 2,
        "accepted_result_id": uuid4(),
        "accepted_is_stale": False,
        "rejected_at": None,
    }
    entry = {
        "id": str(uuid4()),
        "result_id": str(row["accepted_result_id"]),
        "availability": "available",
    }
    data = {
        "input_fingerprint": "a" * 64,
        "result_fingerprint": "b" * 64,
        "stored_fingerprint": "b" * 64,
    }
    before = history.content_identity(row, entry, data)
    row["accepted_is_stale"] = True
    assert history.content_identity(row, entry, data) != before


@pytest.fixture
def stored_unpromoted():
    from datetime import datetime, timezone
    from pathlib import Path

    from src.contracts.business_transport import fingerprint

    root = Path(__file__).parent / "integration"
    envelope = json.loads((root / "application-envelope.json").read_text())
    result = json.loads((root / "application-result.json").read_text())
    inp = envelope["request"]
    source = dict(
        id=UUID(inp["request_id"]),
        case_revision_id=UUID(inp["case_revision_id"]),
        snapshot_analysis_id=uuid4(),
        expected_case_version=inp["expected_case_version"],
        created_at=datetime.now(timezone.utc),
        input_fingerprint=fingerprint(inp),
        input=inp,
        submission_id=uuid4(),
        processing="completed",
        last_error=None,
        disposition="stored_unpromoted",
        result_id=None,
        result_disposition=None,
        result_fingerprint=None,
        result=None,
        stored_result=result,
        stored_fingerprint=fingerprint(result),
        envelope=envelope,
        envelope_fingerprint=fingerprint(envelope),
        envelope_request=inp["request_id"],
        stored_request=inp["request_id"],
        active_request_id=UUID(inp["request_id"]),
        snapshot_context=envelope["context"],
    )
    row = dict(
        id=UUID(inp["case_id"]),
        accepted_result_id=None,
        accepted_is_stale=False,
        rejected_at=None,
    )
    p = SimpleNamespace(organization_id=UUID(inp["organization_id"]))
    return source, row, p


def test_supported_stored_unpromoted_reads_do_not_need_normalized_rows(
    stored_unpromoted,
):
    source, row, p = stored_unpromoted
    with patch("src.case_history.rows", return_value=[source]):
        entry, data = history.load_run(None, p, row, source["id"])
    assert entry["result_id"] is None and not entry["accepted"]
    assert entry["availability"] == "available"
    assert history.records(None, p, row, entry, data, "checks", [])


@pytest.mark.parametrize("state", ["not_produced", "unsupported", "invalid", "corrupt"])
def test_stored_availability_never_falls_back_to_current(stored_unpromoted, state):
    from src.contracts.business_transport import fingerprint

    source, row, p = stored_unpromoted
    if state == "not_produced":
        source.update(stored_result=None, stored_request=None)
    elif state == "unsupported":
        source["stored_result"] = {"transport_version": "legacy"}
        source["stored_fingerprint"] = fingerprint(source["stored_result"])
    elif state == "invalid":
        source["disposition"] = "invalid"
    else:
        source["stored_fingerprint"] = "0" * 64
    with patch("src.case_history.rows", return_value=[source]):
        if state == "corrupt":
            with pytest.raises(AccessDenied) as exc:
                history.load_run(None, p, row, source["id"])
            assert exc.value.status == 503
        else:
            entry, _ = history.load_run(None, p, row, source["id"])
            assert entry["availability"] == state


def test_exact_multifragment_json_and_cross_resource_denial():
    from urllib.parse import urlsplit

    org, case, run, value_id = uuid4(), uuid4(), uuid4(), uuid4()
    p = SimpleNamespace(organization_id=org)
    row = dict(
        id=case,
        version=4,
        accepted_result_id=None,
        accepted_is_stale=False,
        rejected_at=None,
    )
    entry = dict(
        id=str(run),
        result_id=None,
        availability="not_produced",
        accepted=False,
        detail_url=f"/api/v1/organizations/{org}/cases/{case}/runs/{run}",
    )
    data = dict(
        input_fingerprint="a" * 64, result_fingerprint=None, stored_fingerprint=None
    )
    value = {"raw": "α" * 9500, "amount": "99999999999.99", "unknown": None}
    selected = (row, entry, data, {}, [])
    with (
        patch("src.case_history.selected", return_value=selected),
        patch(
            "src.case_history.records", return_value=[(value_id, "Exact value", value)]
        ),
    ):
        first = history.collection(request(), None, p, case, run, "inputs")
        url = first["items"][0]["value_url"]
        fragments = []
        while url:
            parsed = urlsplit(url)
            fragment = history.collection(
                request(parsed.query, parsed.path),
                None,
                p,
                case,
                run,
                "inputs",
                fragment=value_id,
            )
            assert len(fragment["text"]) <= 4096
            fragments.append(fragment["text"])
            url = fragment["next_url"]
        assert len(fragments) == 3
        assert json.loads("".join(fragments)) == value
        with pytest.raises(AccessDenied) as exc:
            history.collection(
                request(urlsplit(first["items"][0]["value_url"]).query),
                None,
                p,
                case,
                run,
                "inputs",
                fragment=uuid4(),
            )
        assert exc.value.status == 422
