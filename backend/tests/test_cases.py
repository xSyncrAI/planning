from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams

from src.apis import create_app
from src.authorization import AccessDenied
from src.case_inspection import (
    BASE,
    FIELDS,
    OUTCOME,
    REQUESTED,
    cursor,
    encode,
    project,
    query,
    state,
)
from src.config import Settings


def request(value=""):
    return SimpleNamespace(query_params=QueryParams(value))


@pytest.mark.parametrize(
    "value",
    [
        "limit=0",
        "limit=101",
        "limit=+1",
        "limit=1&limit=2",
        "extra=x",
        "q=" + ("a" * 201),
        "cursor=",
        "type=unknown",
        "status=clear",
        "cohort=unknown",
        "cohort=review_required&status=awaiting_review",
        "cohort=review_required&cohort=review_required",
        "batch_id=bad",
        "offset=2",
    ],
)
def test_invalid_query(value):
    with pytest.raises(AccessDenied) as e:
        query(request(value), filters=True)
    assert e.value.status == 422


def test_cursor_binding_and_revision():
    binding = ["org", "case", "lines"]
    token = encode([1, binding, ["revision", 1], ["id"]])
    assert cursor(token, binding, ["revision", 1]) == ["id"]
    with pytest.raises(AccessDenied) as e:
        cursor(token, ["other"], ["revision", 1])
    assert e.value.status == 422
    with pytest.raises(AccessDenied) as e:
        cursor(token, binding, ["revision", 2])
    assert e.value.status == 409


@pytest.mark.parametrize(
    "accepted,stale,rejected,processing,expected",
    [
        (None, False, False, "not_started", "pending"),
        ("auto_cleared", False, False, "failed", "auto_cleared"),
        ("auto_cleared", True, False, "completed", None),
        ("auto_cleared", True, True, "completed", "rejected"),
    ],
)
def test_shared_state(accepted, stale, rejected, processing, expected):
    value = state(
        dict(
            id=uuid4(),
            version=2,
            input_revision=3,
            accepted_result_id=uuid4() if accepted else None,
            last_accepted_outcome=accepted,
            accepted_is_stale=stale,
            rejected_at=rejected,
            processing=processing,
        )
    )
    assert value["current_outcome"] == expected
    assert value["can_close"] == (expected == "auto_cleared")


@pytest.mark.parametrize(
    "accepted,stale,rejected,requested,decision,expected",
    [
        # A request that still applies to the current accepted revision waits.
        ("awaiting_review", False, False, True, "request_more", "awaiting_information"),
        # A request from an earlier input revision stays history only: the
        # latest decision kind alone no longer determines the live status.
        ("awaiting_review", False, False, False, "request_more", "awaiting_review"),
        ("auto_cleared", False, False, True, "request_more", "auto_cleared"),
        ("human_resolved", False, False, False, "request_more", "human_resolved"),
        # Freshness and rejection keep their precedence over a waiting request.
        ("awaiting_review", True, False, True, "request_more", "stale"),
        ("awaiting_review", False, True, True, "request_more", "rejected"),
        ("awaiting_review", False, False, False, "resolve", "awaiting_review"),
    ],
)
def test_information_request_status(
    accepted, stale, rejected, requested, decision, expected
):
    row = dict(
        id=uuid4(),
        version=4,
        input_revision=2,
        accepted_result_id=uuid4(),
        last_accepted_outcome=accepted,
        accepted_is_stale=stale,
        rejected_at="2026-11-27T00:00:00Z" if rejected else None,
        processing="completed",
        last_decision=decision,
        information_requested=requested,
    )
    assert project(row)["status"] == expected


def test_information_request_status_uses_revision_marker():
    # Queue filters/cohort/summary (SQL) and rows (Python) share one projection.
    assert "(" + OUTCOME + ")='awaiting_information' AS information_requested" in FIELDS
    assert "d.kind='request_more' THEN" not in OUTCOME
    # The lateral only selects the latest decision; it computes no predicate.
    lateral = BASE[BASE.index("LEFT JOIN LATERAL (SELECT\nd.kind") :]
    lateral = lateral[: lateral.index(") d ON true") + 11]
    assert "case_correction_commands" not in lateral
    # Rejected, pending and stale precede the request predicate, which is
    # reached only for a current awaiting-review outcome.
    assert (
        OUTCOME.index("'rejected'")
        < OUTCOME.index("'pending'")
        < OUTCOME.index("'stale'")
        < OUTCOME.index(
            "WHEN c.last_accepted_outcome='awaiting_review' THEN CASE WHEN ("
        )
        < OUTCOME.index(REQUESTED)
    )
    # Revision: the decision's committed case version against the version
    # produced by the correction that created the current input revision.
    assert "d.expected_version>=coalesce(" in REQUESTED
    assert "cc.revision_id=r.id AND cc.changed" in REQUESTED
    # Same-revision targeted applicability is deferred: the queue never runs
    # the whole-case resolution evaluator or reads targets per row.
    for deferred in (
        "current_run_resolutions",
        "run_resolution_state",
        "decision_evaluation",
        "decision_request_targets",
        "decision_resolution_bases",
    ):
        assert deferred not in BASE and deferred not in OUTCOME, deferred
    assert "sentence" not in REQUESTED and "reason_code" not in REQUESTED


@pytest.mark.parametrize(
    "suffix",
    [
        "",
        "/" + str(uuid4()),
        "/" + str(uuid4()) + "/lines",
        "/" + str(uuid4()) + "/values/checks/" + str(uuid4()),
    ],
)
def test_http_denial_and_unavailability(suffix):
    app = create_app(Settings(_env_file=None, account_local_http=True))
    url = f"/api/v1/organizations/{uuid4()}/cases" + suffix
    with TestClient(app) as client:
        assert client.get(url).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        r = client.get(url)
        assert r.status_code == 503 and r.headers["cache-control"] == "no-store"
        assert "persistence" not in r.text


def test_openapi_case_contract():
    schema = create_app(Settings(_env_file=None)).openapi()
    paths = schema["paths"]
    base = "/api/v1/organizations/{organization_id}/cases"
    case_paths = {
        p.removeprefix(base)
        for p in paths
        if p.startswith(base)
        and "/corrections" not in p
        and "/revisions" not in p
        and "/runs" not in p
        and "/analysis" not in p
        and "/decision" not in p
    }
    assert case_paths == {
        "",
        "/review-context",
        "/{case_id}",
        "/{case_id}/checks",
        "/{case_id}/check-outcomes",
        "/{case_id}/citations",
        "/{case_id}/correction-sources",
        "/{case_id}/evidence",
        "/{case_id}/explanation",
        "/{case_id}/extraction",
        "/{case_id}/extraction/fields/{field_path}",
        "/{case_id}/history",
        "/{case_id}/lines",
        "/{case_id}/link-targets",
        "/{case_id}/link-targets/{relation}/{target_id}/citations",
        "/{case_id}/matching-assistance",
        "/{case_id}/participations",
        "/{case_id}/values/{kind}/{value_id}",
    }
    source_path = paths[base + "/{case_id}/correction-sources"]
    assert set(source_path) == {"get"}
    assert source_path["get"]["security"] == [{"OwnerCookie": []}]
    assert paths[base]["get"]["security"] == [{"OwnerCookie": []}]
    assert (
        schema["components"]["schemas"]["CaseCollection"]["properties"]["items"][
            "maxItems"
        ]
        == 100
    )

    assert base + "/{case_id}/explanation" in paths
    assert base + "/{case_id}/matching-assistance" in paths
    assert (
        schema["components"]["schemas"]["MatchingAssistancePage"]["properties"][
            "items"
        ]["maxItems"]
        == 25
    )


@pytest.mark.parametrize("key", [[[], []], [None, None], [{}, {}], ["bad", "bad"]])
def test_adversarial_list_cursor(key):
    from src.case_inspection import list_cases

    org = uuid4()
    token = encode([1, [str(org), "cases", {}], None, key])
    with pytest.raises(AccessDenied) as error:
        list_cases(
            request("cursor=" + token), None, SimpleNamespace(organization_id=org)
        )
    assert error.value.status == 422


def test_serialized_page_guard():
    from src.apis.cases import response
    from src.case_models import CaseRow, Page

    row = dict(
        id=uuid4(),
        organization_id=uuid4(),
        batch_id=uuid4(),
        source_record_id=uuid4(),
        document_id=uuid4(),
        created_at="2026-11-12T00:00:00Z",
        business_pack_id="procure_to_pay",
        pack_version="1",
        input_revision="1",
        version="1",
        state=dict(
            processing="not_started",
            analysis_freshness=None,
            current_outcome="pending",
            last_accepted_outcome=None,
            can_close=False,
        ),
        status="pending",
        invoice_number="INV-1",
        supplier_id="SUP-1",
        supplier_name="語" * 4096,
        po_number="PO-1",
        invoice_total="4200.01",
        currency="USD",
    )
    with pytest.raises(AccessDenied) as error:
        response(
            Page[CaseRow], dict(items=[row] * 100, next_cursor=None, next_url=None)
        )
    assert error.value.status == 503
    result = response(Page[CaseRow], dict(items=[row], next_cursor=None, next_url=None))
    assert result.status_code == 200 and len(result.body) < 1024 * 1024


def test_matching_assistance_is_authenticated_and_fails_closed_without_database():
    app = create_app(Settings(_env_file=None, account_local_http=True))
    path = f"/api/v1/organizations/{uuid4()}/cases/{uuid4()}/matching-assistance"
    with TestClient(app) as client:
        assert client.get(path).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        response = client.get(path)
        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"


def test_review_cohort_query_and_cursor_binding():
    _, filters = query(request("cohort=review_required&type=price"), filters=True)
    assert filters == {"cohort": "review_required", "type": "price"}
    binding = ["org", "cases", filters]
    token = encode([1, binding, None, ["2026-11-25T00:00:00Z", str(uuid4())]])
    assert cursor(token, binding)
    with pytest.raises(AccessDenied):
        cursor(token, ["org", "cases", {"status": "awaiting_review", "type": "price"}])


@pytest.mark.parametrize("value", ["0", "42", "9007199254740993"])
def test_collection_count_examples(value):
    from src.case_models import CaseCollection

    example = dict(total_count=value, items=[], next_cursor=None, next_url=None)
    assert CaseCollection.model_validate(example).model_dump()["total_count"] == value


@pytest.mark.parametrize("value", [None, -1, "-1", "01", "1.5", ""])
def test_collection_count_rejects_invalid(value):
    from pydantic import ValidationError

    from src.case_models import CaseCollection

    with pytest.raises(ValidationError):
        CaseCollection.model_validate(
            dict(total_count=value, items=[], next_cursor=None, next_url=None)
        )
