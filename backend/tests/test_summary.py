from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from starlette.datastructures import QueryParams

from src.apis import create_app
from src.apis.summary import response
from src.authorization import AccessDenied
from src.config import Settings
from src.summary import METRICS, evaluation, selection, summary
from src.summary_models import (
    CurrencyAmount,
    Evaluation,
    Metric,
    Review,
    Summary,
)


def request(query="", batch=None):
    return SimpleNamespace(
        query_params=QueryParams(query),
        path_params={} if batch is None else {"batch_id": batch},
    )


@pytest.mark.parametrize(
    "query", ["batch_id=", "batch_id=no", "x=1", "batch_id=a&batch_id=b"]
)
def test_invalid_query(query):
    with pytest.raises(AccessDenied) as e:
        selection(request(query))
    assert (e.value.status, e.value.code) == (422, "invalid_summary_query")


def test_scopes():
    value = uuid4()
    assert selection(request()) is None
    assert selection(request("batch_id=" + str(value))) == value
    assert selection(request(batch=str(value))) == value
    with pytest.raises(AccessDenied) as e:
        selection(request("batch_id=" + str(value), str(value)))
    assert e.value.status == 422
    with pytest.raises(AccessDenied) as e:
        selection(request(batch="bad"))
    assert e.value.status == 404


@pytest.mark.parametrize("value", ["-1", "1.0", "01", "1e6", 1])
def test_invalid_counts(value):
    with pytest.raises(ValidationError):
        Review(count=value, denominator="1")


def test_exact_public_values():
    assert Review(
        count="9007199254740993", denominator="9007199254740993", secret="x"
    ).model_dump() == dict(count="9007199254740993", denominator="9007199254740993")
    value = CurrencyAmount(
        currency="USD", amount="-9007199254740993.123456", included_case_count="1"
    )
    assert value.model_dump()["amount"] == "-9007199254740993.123456"
    with pytest.raises(ValidationError):
        CurrencyAmount(currency="USD", amount="1e5", included_case_count="1")
    metric = Metric(id="latency", unit="milliseconds_per_execution")
    assert metric.value is None and metric.denominator is None
    with pytest.raises(ValidationError):
        Metric(id="latency", unit="milliseconds_per_execution", value="0")


@pytest.mark.parametrize(
    "suffix", ["/summary", "/batches/{batch}/summary", "/batches/{batch}/evaluation"]
)
def test_denial_and_unconfigured(suffix):
    app = create_app(Settings(_env_file=None, account_local_http=True))
    path = f"/api/v1/organizations/{uuid4()}" + suffix.format(batch=uuid4())
    with TestClient(app) as client:
        assert client.get(path).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.get(path)
        assert result.status_code == 503
        assert result.headers["cache-control"] == "no-store"
        assert "persistence" not in result.text


def test_contract_paths():
    schema = create_app(Settings(_env_file=None)).openapi()
    base = "/api/v1/organizations/{organization_id}"
    for suffix in (
        "/summary",
        "/batches/{batch_id}/summary",
        "/batches/{batch_id}/evaluation",
    ):
        route = schema["paths"][base + suffix]["get"]
        assert {"200", "401", "403", "404", "422", "503"} <= set(route["responses"])
        assert route["security"] == [{"OwnerCookie": []}]


class Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def one(self):
        return self.rows[0]

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class Connection:
    def __init__(self, currency_count=0, fail=False):
        self.currency_count, self.fail, self.queries = currency_count, fail, []

    def scalar(self, stmt):
        self.queries.append(str(stmt))
        return datetime(2026, 11, 20, tzinfo=UTC)

    def execute(self, stmt, params):
        from src.summary_models import Freshness, Outcomes, Processing

        sql = str(stmt)
        self.queries.append(sql)
        if self.fail:
            raise OperationalError("timeout", {}, Exception("timeout"))
        if "set_config" in sql:
            return Result([])
        if "sum(invoice_total)" in sql:
            return Result(
                [
                    dict(currency=str(n), amount="1.01", included_case_count=1)
                    for n in range(self.currency_count)
                ]
            )
        if "FROM app.batches" in sql or "FROM app.evaluation_reports" in sql:
            return Result([])
        row = dict(
            total=0,
            invalid=0,
            review=0,
            included=0,
            missing_amount=0,
            missing_currency=0,
        )
        for group, model in [
            ("processing", Processing),
            ("freshness", Freshness),
            ("outcome", Outcomes),
        ]:
            row.update(
                {group + "_" + k: 0 for k in model.model_fields if k != "denominator"}
            )
        row.update({"attention_" + k: 0 for k in METRIC_TYPES})
        return Result([row])


METRIC_TYPES = (
    "price",
    "quantity",
    "missing",
    "duplicate",
    "extraction",
    "unsupported",
    "processing",
)


def test_empty_complete_summary():
    conn = Connection()
    value = Summary.model_validate(
        summary(request(), conn, SimpleNamespace(organization_id=uuid4()))
    )
    assert value.cases.total == "0"
    assert value.batches.total == "0"
    assert value.amount_under_review.currencies == []
    assert value.attention.categories_overlap
    assert all(x.count == "0" for x in value.attention.items)


def test_overflow_and_failure_are_not_empty_success():
    with pytest.raises(AccessDenied) as e:
        summary(request(), Connection(101), SimpleNamespace(organization_id=uuid4()))
    assert e.value.status == 503
    with pytest.raises(OperationalError):
        summary(
            request(), Connection(fail=True), SimpleNamespace(organization_id=uuid4())
        )


def test_evaluation_has_no_label_queries(monkeypatch):
    monkeypatch.setattr("src.summary.batch", lambda *a, **kw: None)
    conn = Connection()
    value = evaluation(
        request(batch=str(uuid4())), conn, SimpleNamespace(organization_id=uuid4())
    )
    assert value["dataset_version"] is None
    assert {m["id"] for m in value["metrics"]} == set(METRICS)
    assert all(
        m["denominator"] is None and m["value"] is None for m in value["metrics"]
    )
    assert not any("evaluation." in sql for sql in conn.queries)
    response(Evaluation, value)
    monkeypatch.setattr("src.apis.summary.MAX_RESPONSE_BYTES", 1)
    with pytest.raises(AccessDenied) as e:
        response(Evaluation, value)
    assert e.value.status == 503


def test_http_timeout_is_safe():
    app = create_app(Settings(_env_file=None, account_local_http=True))

    class Store:
        def run(self, *args, **kwargs):
            raise OperationalError("private db timeout", {}, Exception("private"))

    app.state.business.get_store = lambda: Store()
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.get(f"/api/v1/organizations/{uuid4()}/summary")
        assert result.status_code == 503 and "private" not in result.text
        assert result.headers["cache-control"] == "no-store"
