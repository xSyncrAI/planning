"""Public-only development data; no sealed inputs or labels."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from src.evaluation_models import MAX_BYTES, Report, canonical, parse_report

EXAMPLE = Path(__file__).parents[1] / "examples/evaluation/development-report.json"


def example():
    return json.loads(EXAMPLE.read_bytes())


def test_roundtrip_and_status_distinction():
    report = parse_report(EXAMPLE.read_bytes())
    assert parse_report(canonical(report)) == report
    metrics = report.aggregate.metrics
    assert metrics[0].value == "0" and metrics[0].status == "measured"
    assert metrics[2].value is None and metrics[2].status == "undefined"
    assert metrics[4].value is None and metrics[4].status == "unmeasured"
    assert report.aggregate.samples[1].extraction_failed == 2
    assert report.aggregate.cases == 2  # Paths and reruns are not new cases.


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(labels={"secret": "answer"}),
        lambda r: r["aggregate"]["metrics"][0].update(expected="answer"),
        lambda r: r["aggregate"]["metrics"][0].update(value="1"),
        lambda r: r["aggregate"]["metrics"][0].update(denominator=0),
        lambda r: r["aggregate"]["metrics"][0].update(numerator=True),
        lambda r: r["aggregate"]["metrics"][0].update(numerator=-1),
        lambda r: r["aggregate"]["metrics"][0].update(value="NaN"),
        lambda r: r["aggregate"]["metrics"][2].update(value="0"),
        lambda r: r["aggregate"]["metrics"][4].update(value="0"),
        lambda r: r["aggregate"]["samples"][0].update(completed=2),
        lambda r: r["aggregate"]["samples"][0].update(cases=3),
        lambda r: r.update(dataset_version="/private/heldout"),
        lambda r: r.update(cohort="independent_heldout"),
        lambda r: r["aggregate"]["metrics"][2].update(suite="recovery"),
        lambda r: r["aggregate"]["metrics"][0].update(path="paired"),
        lambda r: r["aggregate"]["metrics"].append(
            deepcopy(r["aggregate"]["metrics"][0])
        ),
    ],
)
def test_reject_invalid_report(change):
    raw = example()
    change(raw)
    with pytest.raises(ValueError):
        parse_report(json.dumps(raw).encode())


def test_end_to_end_failures_remain_in_denominator():
    raw = example()
    metric = next(
        m
        for m in raw["aggregate"]["metrics"]
        if m["id"] == "structured_output_validity" and m["path"] == "csv"
    )
    metric.update(
        status="measured",
        reason=None,
        id="structured_output_validity",
        unit="execution",
        value="1",
        numerator=1,
        denominator=1,
    )
    with pytest.raises(ValueError, match="execution_denominator_mismatch"):
        parse_report(json.dumps(raw).encode())
    metric.update(value="0.5", denominator=2)
    parse_report(json.dumps(raw).encode())


def test_bounded_json_and_duplicate_keys():
    with pytest.raises(ValueError):
        parse_report(b" " * (MAX_BYTES + 1))
    with pytest.raises(ValueError, match="duplicate_json_key"):
        parse_report(b'{"labels":0,"labels":1}')


def test_checked_in_schema_matches_model():
    schema = EXAMPLE.with_name("report.schema.json")
    assert json.loads(schema.read_text()) == Report.model_json_schema()
    frontend = Path(__file__).parents[2] / "frontend/src/evaluation/report.schema.json"
    assert json.loads(frontend.read_text()) == Report.model_json_schema()
