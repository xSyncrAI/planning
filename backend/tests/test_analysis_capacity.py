"""Capacity readiness uses the exact limits passed to transactional submission."""

import json
from types import SimpleNamespace
from uuid import uuid4

from src.analysis_capacity import apply_readiness, limits
from src.analysis_requests import readiness, submit
from src.config import Settings


def live_settings(registry=3):
    return Settings(
        _env_file=None,
        matching_configuration=dict(
            mode="openai",
            model="offline-test",
            authorized_run_id=str(uuid4()),
            run_requests=48,
            run_spend_usd="2",
            batch_spend_usd="2",
            input_usd_per_million="0.25",
            output_usd_per_million="1",
            limits=dict(registry_cases=registry),
        ),
    )


def value(count, reasons=None):
    return dict(
        allowed=not reasons,
        owner_eligible=True,
        invoice_count=count,
        reason_codes=reasons or [],
        expected_context_generation="1",
        configuration={},
        submission=None,
    )


def test_readiness_applies_frozen_live_limit_without_changing_authorization():
    settings = live_settings()
    caps = limits(settings)
    before = settings.matching_configuration.model_dump_json()
    assert apply_readiness(value(3), caps)["allowed"] is True
    result = apply_readiness(value(100), caps)
    assert result["allowed"] is False
    assert result["invoice_limit"] == 3
    assert result["reason_codes"] == ["analysis_capacity_exceeded"]
    assert settings.matching_configuration.model_dump_json() == before
    assert caps["matching"]["run_requests"] == 48
    assert caps["matching"]["run_spend_usd"] == "2"


def test_frozen_csv_admission_is_blocked_when_feature_is_disabled():
    settings = live_settings()
    p = SimpleNamespace(organization_id=uuid4(), role="owner")
    c = Connection(uuid4(), 2)
    c.lane = "csv"
    result = readiness(c, p, c.batch, settings=settings)
    assert not result["allowed"]
    assert result["reason_codes"] == ["csv_worker_unavailable"]


def test_existing_legacy_batch_keeps_its_original_capacity_when_csv_is_enabled():
    settings = live_settings()
    settings.large_csv_enabled = True
    p = SimpleNamespace(organization_id=uuid4(), role="owner")
    c = Connection(uuid4(), 4)
    c.lane = "legacy"
    result = readiness(c, p, c.batch, settings=settings)
    assert not result["allowed"] and result["invoice_limit"] == 3


def test_blockers_are_preserved_and_capacity_reason_is_idempotent():
    original = value(100, ["unsupported_origin"])
    result = apply_readiness(original, limits(live_settings()))
    assert original["reason_codes"] == ["unsupported_origin"]
    assert result["reason_codes"] == [
        "unsupported_origin",
        "analysis_capacity_exceeded",
    ]
    assert apply_readiness(result, limits(live_settings())) == result
    assert (
        apply_readiness(value(2, ["unsupported_origin"]), limits(live_settings()))[
            "allowed"
        ]
        is False
    )


def test_operator_lower_capacity_and_deterministic_defaults_remain_bounded():
    settings = live_settings(2)
    settings.analysis_max_cases = 1
    assert limits(settings)["cases"] == 1
    assert apply_readiness(value(2), limits(settings))["allowed"] is False
    default = Settings(_env_file=None)
    assert limits(default)["cases"] == default.analysis_max_cases
    assert "matching" not in limits(default)


class Connection:
    def __init__(self, batch, count):
        self.batch = batch
        self.count = count
        self.calls = []

    def scalar(self, query, params):
        self.calls.append((str(query), params))
        if "app.csv_batch_lane" in str(query):
            return getattr(self, "lane", None)
        if str(query).startswith("SELECT id FROM app.batches"):
            return self.batch
        if "app.analysis_readiness" in str(query):
            return value(self.count)
        if "app.submit_owner_analysis" in str(query):
            return {"id": str(uuid4())}
        raise AssertionError(str(query))

    def exec_driver_sql(self, query):
        pass


def test_api_readiness_and_submission_pass_same_settings_and_recheck_capacity():
    settings = live_settings()
    principal = SimpleNamespace(organization_id=uuid4(), role="owner")
    batch = uuid4()
    connection = Connection(batch, 100)
    result = readiness(connection, principal, batch, settings=settings)
    assert result["allowed"] is False and result["invoice_limit"] == 3
    # Submission still calls its transactional authority (idempotent retry may
    # already have committed); its cap is rechecked under the database lock.
    command = SimpleNamespace(
        expected_case_version=None, model_dump_json=lambda **kw: "{}"
    )
    submit(
        connection, principal, batch, None, "same-idempotency-key", command, settings
    )
    sql, args = connection.calls[-1]
    assert "app.submit_owner_analysis" in sql
    assert json.loads(args["caps"])["cases"] == result["invoice_limit"]
    assert "run_spend_usd" in json.loads(args["caps"])["matching"]


def test_large_lane_preserves_shared_budget_and_child_limit():
    settings = live_settings()
    before = settings.matching_configuration.model_dump_json()
    settings.large_csv_enabled = True
    caps = limits(settings)
    assert caps["cases"] == 100 and caps["lines"] == 1000
    assert caps["matching"]["limits"]["registry_cases"] == 3
    assert settings.matching_configuration.model_dump_json() == before
    assert not apply_readiness(value(101), caps)["allowed"]
    assert not apply_readiness(value(1000), caps)["allowed"]
    settings.analysis_max_cases = 40
    assert limits(settings)["cases"] == 40


def test_large_feature_keeps_other_small_batch_layouts_on_the_legacy_lane():
    class LayoutConnection(Connection):
        supported = False

        def scalar(self, query, params):
            sql = str(query)
            if sql.startswith("SELECT count(*)=4"):
                return self.supported
            if "app.csv_analysis_readiness" in sql:
                self.calls.append((sql, params))
                return value(self.count)
            if "app.submit_owner_csv_analysis" in sql:
                self.calls.append((sql, params))
                return {"id": str(uuid4())}
            return super().scalar(query, params)

    settings = live_settings()
    settings.large_csv_enabled = True
    p = SimpleNamespace(organization_id=uuid4(), role="owner")
    batch = uuid4()
    c = LayoutConnection(batch, 100)
    # CSV/EML and other existing layouts keep their original matching boundary.
    old = readiness(c, p, batch, settings=settings)
    assert not old["allowed"] and old["invoice_limit"] == 3
    c.supported = True
    new = readiness(c, p, batch, settings=settings)
    assert new["allowed"] and new["invoice_limit"] == 100
    command = SimpleNamespace(
        expected_case_version=None, model_dump_json=lambda **kw: "{}"
    )
    submit(c, p, batch, None, "large", command, settings)
    sql, args = c.calls[-1]
    assert "app.submit_owner_csv_analysis" in sql
    caps = json.loads(args["caps"])
    assert caps["cases"] == 100
    assert caps["matching"]["limits"]["registry_cases"] == 3
    assert caps["matching"]["run_spend_usd"] == "2"
