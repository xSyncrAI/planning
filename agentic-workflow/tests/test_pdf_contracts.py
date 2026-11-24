"""Service-local PDF candidate validation without a parser or provider import."""

import base64
import copy
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from src.contracts.business_transport import BusinessSubmission, canonical, fingerprint
from src.contracts.business_v2 import BusinessSubmissionV2
from src.contracts.business_v3 import BusinessSubmissionV3, MatchingConfiguration
from src.contracts.business_v4 import (
    BusinessSubmissionV4,
    DocumentExtraction,
    ExtractionConfiguration,
    PdfDocument,
)
from src.contracts.pdf_candidate import check, export

CANDIDATE = Path(__file__).resolve().parents[1] / "contracts/candidates/pdf-v4-2"


def wire():
    return json.loads((CANDIDATE / "submission.json").read_text())


def rehash(data):
    data["request"]["context_fingerprint"] = fingerprint(data["context"])
    data["request_fingerprint"] = fingerprint(data["request"])
    return data


def validate(data):
    return BusinessSubmissionV4.model_validate_json(canonical(data))


def test_candidate_digests_schema_and_semantic_roundtrip():
    check()
    data = wire()
    model = validate(data)
    assert model.documents[-1].profile == "pdf"
    assert canonical(model) == canonical(data)
    Draft202012Validator(
        export()["schemas"]["BusinessSubmissionV4"], format_checker=FormatChecker()
    ).validate(data)
    with pytest.raises(ValidationError):
        model.request.extraction_generation = uuid4()


@pytest.mark.parametrize("version", [1, 2, 3])
def test_historical_csv_variants_remain_independent(version):
    data = wire()
    pdf = data["documents"].pop()
    record = pdf["source_records"][0]["id"]
    removed = next(
        m for m in data["context"]["registry"] if m["source_record_id"] == record
    )
    data["context"]["registry"].remove(removed)
    data["line_sources"] = [
        s for s in data["line_sources"] if s["case_id"] != removed["case_id"]
    ]
    completeness = data["context"]["completeness"]
    completeness["included_document_ids"].remove(pdf["document_id"])
    completeness["evidence"] = [
        e for e in completeness["evidence"] if e["document_id"] != pdf["document_id"]
    ]
    del data["request"]["configuration"]["extraction"]
    del data["request"]["extraction_generation"]
    data.update(
        transport_version=f"durable-business-v{version}",
        mapping_version=f"application-source-v{version}",
        graph_version="business-pipeline-v2"
        if version == 3
        else "business-pipeline-v1",
    )
    if version == 3:
        data["request"]["configuration"]["matching"] = (
            MatchingConfiguration().model_dump(mode="json")
        )
    rehash(data)
    model = [BusinessSubmission, BusinessSubmissionV2, BusinessSubmissionV3][
        version - 1
    ]
    assert canonical(model.model_validate_json(canonical(data))) == canonical(data)
    with pytest.raises(ValidationError):
        validate(data)


@pytest.mark.parametrize("key", ["secret", "credentials", "expected_outcome", "labels"])
def test_private_fields_rejected_at_wire_and_nested_sources(key):
    data = wire()
    data[key] = "private-canary"
    with pytest.raises(ValidationError):
        validate(data)
    data = wire()
    data["documents"][-1]["source_records"][0][key] = "private-canary"
    with pytest.raises(ValidationError, match="reserved_runtime_field"):
        validate(data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("input_tokens", True),
        ("input_tokens", 12001),
        ("output_tokens", 8193),
        ("pdf_documents", 4),
        ("execution_requests", 7),
        ("execution_seconds", 181),
        ("document_requests", 3),
    ],
)
def test_frozen_limits_reject_coercion_and_overflow(field, value):
    data = wire()["request"]["configuration"]["extraction"]
    data["limits"][field] = value
    with pytest.raises(ValidationError):
        ExtractionConfiguration.model_validate_json(canonical(data))


@pytest.mark.parametrize(
    "field,value",
    [
        ("run_requests", True),
        ("batch_spend_usd", "2"),
        ("input_usd_per_million", "0"),
        ("model", "secret\ntext"),
        ("api_key", "not-allowed"),
    ],
)
def test_server_configuration_requires_valid_accounting(field, value):
    data = wire()["request"]["configuration"]["extraction"]
    data[field] = value
    with pytest.raises(ValidationError):
        ExtractionConfiguration.model_validate_json(canonical(data))


@pytest.mark.parametrize(
    "change",
    [
        "hash",
        "encoding",
        "extra_padding",
        "preparation",
        "missing_registry",
        "missing_line",
        "duplicate_region",
        "wrong_line_ordinal",
    ],
)
def test_pdf_integrity_and_complete_context(change):
    data = wire()
    doc = data["documents"][-1]
    if change == "hash":
        doc["content_hash"] = "0" * 64
    elif change == "encoding":
        doc["content"] += "\n"
    elif change == "extra_padding":
        doc["content"] += "===="
    elif change == "preparation":
        doc["preparation"]["regions"][0]["text"] = "changed"
    elif change == "missing_registry":
        data["context"]["registry"] = [
            m
            for m in data["context"]["registry"]
            if m["source_record_id"] != doc["source_records"][0]["id"]
        ]
        rehash(data)
    elif change == "missing_line":
        data["line_sources"] = [
            s
            for s in data["line_sources"]
            if s["source_row_id"] != doc["source_rows"][0]["id"]
        ]
    elif change == "duplicate_region":
        doc["preparation"]["regions"].append(
            copy.deepcopy(doc["preparation"]["regions"][0])
        )
        doc["preparation_fingerprint"] = fingerprint(doc["preparation"])
    else:
        doc["source_rows"][0]["technical_ordinal"] = 5
    with pytest.raises(ValidationError):
        validate(data)


def test_decoded_pdf_limit_is_independent_of_encoded_input():
    doc = wire()["documents"][-1]
    raw = b"x" * 10_000_001
    doc.update(
        content=base64.b64encode(raw).decode(),
        content_hash=hashlib.sha256(raw).hexdigest(),
    )
    with pytest.raises(ValidationError):
        PdfDocument.model_validate_json(canonical(doc))


def extraction_record():
    data = wire()
    doc = data["documents"][-1]
    return dict(
        schema_version="durable-extraction-v1",
        id=str(uuid4()),
        organization_id=data["request"]["organization_id"],
        document_id=doc["document_id"],
        occurrence_id=doc["occurrence_id"],
        content_hash=doc["content_hash"],
        preparation_fingerprint=doc["preparation_fingerprint"],
        configuration_fingerprint=fingerprint(
            data["request"]["configuration"]["extraction"]
        ),
        generation=data["request"]["extraction_generation"],
        state="transient_failed",
        failure_code="provider_unavailable",
        fields=[],
        calls=[
            dict(
                ordinal=1,
                outcome="server",
                requested_model="gpt-6-luna",
                returned_model=None,
                input_tokens=None,
                output_tokens=None,
                reserved_usd="0.05",
            )
        ],
    )


def test_retry_generation_is_explicit_and_failures_do_not_claim_fields():
    data = extraction_record()
    first = DocumentExtraction.model_validate_json(canonical(data))
    data["generation"] = str(uuid4())
    second = DocumentExtraction.model_validate_json(canonical(data))
    assert first.generation != second.generation
    assert first.calls == second.calls
    data["state"] = "indeterminate"
    with pytest.raises(ValidationError, match="missing_indeterminate_dispatch"):
        DocumentExtraction.model_validate_json(canonical(data))
    data["calls"][0]["outcome"] = "indeterminate"
    assert (
        DocumentExtraction.model_validate_json(canonical(data)).state == "indeterminate"
    )


@pytest.mark.parametrize(
    "key,value",
    [
        ("input_tokens", True),
        ("input_tokens", -1),
        ("output_tokens", "3"),
        ("reserved_usd", "0"),
        ("ordinal", 2),
    ],
)
def test_extraction_record_rejects_forged_accounting(key, value):
    data = extraction_record()
    data["calls"][0][key] = value
    with pytest.raises(ValidationError):
        DocumentExtraction.model_validate_json(canonical(data))
