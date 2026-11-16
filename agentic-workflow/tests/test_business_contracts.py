import hashlib
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from src.contracts.business import BusinessRequest, Observation
from src.workflows.business_evidence import resolve

SERVICE = Path(__file__).resolve().parents[1]


@pytest.fixture
def payload():
    return json.loads((SERVICE / "examples/business-request.json").read_text())


def request(payload):
    return BusinessRequest.model_validate_json(json.dumps(payload))


def test_immutable_and_closed(payload):
    req = request(payload)
    assert req.metadata.input_revision != req.metadata.expected_case_version
    with pytest.raises(ValidationError):
        req.context.receipt_quantity = "999"
    assert isinstance(req.sources, tuple)
    for name in ("labels", "expected_outcome", "family", "split", "generator_seed"):
        with pytest.raises(ValidationError):
            request({**payload, name: "forbidden"})
    payload["context"]["corrections"] = ["correction"]
    with pytest.raises(ValidationError):
        request(payload)


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p["metadata"].update(schema_version="2.0"),
        lambda p: p["metadata"].update(input_revision="9223372036854775808"),
        lambda p: p.update(documents=p["documents"] * 17),
        lambda p: p.update(sources=p["sources"] * 101),
        lambda p: p["sources"][0].update(text_raw="x" * 4097),
        lambda p: p["documents"][0].update(profile="pdf"),
    ],
)
def test_bounds(payload, change):
    change(payload)
    with pytest.raises(ValidationError):
        request(payload)


def test_foundation_projections(payload):
    req = request(payload)
    foundation = json.loads(
        (
            SERVICE / "contracts/releases/7.2.0/business-foundation.openapi.json"
        ).read_text()
    )
    checks = [("AnalysisMetadata", req.metadata.model_dump())]
    checks += [("EvidenceReference", s.foundation()) for s in req.sources]
    check = Observation(
        check_id=req.metadata.request_id,
        execution_state="completed",
        result="pass",
        issue_category=None,
        failure_code=None,
        check_type="line_arithmetic",
        method="computed",
        case_id=req.metadata.case_id,
        line_id=req.context.line_id,
        participants=(req.metadata.case_id,),
        compared_values=("20", "20"),
        references=(),
    )
    checks.append(("CheckObservation", check.foundation()))
    for name, value in checks:
        Draft202012Validator(
            {
                "$ref": "#/components/schemas/" + name,
                "components": foundation["components"],
            },
            format_checker=FormatChecker(),
        ).validate(value)
    with pytest.raises(ValidationError):
        Observation.model_validate({**check.model_dump(), "execution_state": "not_run"})


def test_resolver(payload):
    resolve(request(payload))
    payload["sources"][0]["text_raw"] = "wrong"
    with pytest.raises(ValueError):
        resolve(request(payload))


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p["documents"][0].update(content_hash="0" * 64),
        lambda p: p["sources"][0].update(document_id=p["metadata"]["request_id"]),
        lambda p: p["sources"][0].update(occurrence_id=p["metadata"]["request_id"]),
        lambda p: p["sources"][0].update(source_record_id=p["metadata"]["request_id"]),
    ],
)
def test_resolver_rejects_tampering(payload, change):
    change(payload)
    with pytest.raises(ValueError):
        resolve(request(payload))


def test_csv_exact_quoted_multiline(payload):
    content = 'invoice_number\r\n"INV-044,\nquoted"\r\n'
    digest = hashlib.sha256(content.encode()).hexdigest()
    payload["documents"][0].update(content=content, content_hash=digest)
    payload["sources"] = [payload["sources"][0]]
    payload["sources"][0].update(text_raw="INV-044,\nquoted", content_hash=digest)
    resolve(request(payload))


def test_unsupported_source_shape_before_execution(payload):
    payload["sources"][0]["location"]["record"] = 3
    with pytest.raises(ValidationError):
        request(payload)
