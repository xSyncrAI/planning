"""Additive wire bounds and identity isolation; no service or paid provider calls."""

import copy
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import BusinessCapabilityV3, MatchingLimits
from src.contracts.business_v4 import ExtractionLimits
from src.contracts.large_csv import (
    BatchCapability,
    BatchResult,
    BatchSnapshot,
    MatchingReceipt,
    MatchingTask,
)


def snapshot(count=100, extra_lines=0):
    documents, registry, evidence = [], [], []
    for kind, rows in (
        ("invoice", count + extra_lines),
        ("supplier", 10),
        ("po", 100),
        ("receipt", 100),
    ):
        doc, occurrence, normalization = (str(uuid4()) for _ in range(3))
        records, source_rows = [], []
        for i in range(rows):
            record = str(uuid4())
            if kind == "invoice" and i >= count:
                record = records[0]["id"]
            else:
                records.append(dict(id=record, document_id=doc, record_kind=kind))
            source_rows.append(dict(id=str(uuid4()), source_record_id=record))
            if kind == "invoice" and i < count:
                registry.append(
                    dict(
                        case_id=str(uuid4()),
                        revision_id=str(uuid4()),
                        input_revision="1",
                        source_record_id=record,
                        lines=[dict(line_id=str(uuid4()))],
                    )
                )
        content = "synthetic\n" + kind + "\n"
        content_hash = hashlib.sha256(content.encode()).hexdigest()
        documents.append(
            dict(
                document_id=doc,
                occurrence_id=occurrence,
                normalization_id=normalization,
                content_hash=content_hash,
                profile="csv",
                content=content,
                source_records=records,
                source_rows=source_rows,
                normalization_references=[],
            )
        )
        evidence.append(
            dict(
                document_id=doc,
                occurrence_id=occurrence,
                normalization_id=normalization,
                content_hash=content_hash,
            )
        )
    config = dict(
        business_pack_id="procure_to_pay",
        pack_version="fixture-v0.1",
        rule_set_id=str(uuid4()),
        schema_version="application-analysis-v1",
        evaluator_version="fixture-v0.1-zero-v1",
        definition_fingerprint=fingerprint({}),
    )
    value = dict(
        snapshot_id=str(uuid4()),
        organization_id=str(uuid4()),
        batch_id=str(uuid4()),
        context_generation="1",
        configuration=config,
        documents=documents,
        context=dict(
            schema_version="application-analysis-v1",
            context_generation="1",
            registry=registry,
            reference_records=[],
            receipts=[],
            links=[],
            findings=[],
            provenance=[],
            completeness=dict(
                evidence=evidence,
                included_document_ids=[d["document_id"] for d in documents],
            ),
        ),
        corrections=[],
        line_sources=[],
    )

    value["requests"] = [
        dict(
            schema_version="application-analysis-v1",
            request_id=str(uuid4()),
            organization_id=value["organization_id"],
            case_id=member["case_id"],
            batch_id=value["batch_id"],
            case_revision_id=member["revision_id"],
            input_revision=member["input_revision"],
            expected_case_version="1",
            snapshot_id=value["snapshot_id"],
            snapshot_analysis_id=str(uuid4()),
            context_generation="1",
            configuration=config,
            rule_definition={},
            case_input=member,
            context_fingerprint=fingerprint(value["context"]),
        )
        for member in registry
    ]
    return value


def parse(value):
    return BatchSnapshot.model_validate_json(json.dumps(value))


def task(parent, cases=None):
    return MatchingTask.model_validate_json(
        json.dumps(
            dict(
                task_id=str(uuid4()),
                organization_id=str(parent.organization_id),
                batch_id=str(parent.batch_id),
                snapshot_id=str(parent.snapshot_id),
                snapshot_fingerprint=fingerprint(parent),
                case_ids=cases or [m["case_id"] for m in parent.context.registry[:3]],
            )
        )
    )


def test_hundred_case_parent_and_three_case_task_keep_complete_registry():
    parent = parse(snapshot())
    child = task(parent)
    child.verify_snapshot(parent)
    assert len(parent.context.registry) == 100
    assert len(child.case_ids) == 3
    assert BatchCapability().available is False
    assert MatchingLimits().registry_cases == 3
    assert BusinessCapabilityV3.model_fields["max_registry_cases"].default == 3
    assert ExtractionLimits.model_fields["pdf_documents"].default == 3


@pytest.mark.parametrize("count", [101, 1000])
def test_over_capacity_registry_is_rejected(count):
    with pytest.raises(ValidationError):
        parse(snapshot(count))


@pytest.mark.parametrize(
    "mutation",
    [
        "context_revision",
        "source_hash",
        "missing_invoice",
        "duplicate_case",
        "unknown_kind",
        "labels",
        "pdf",
        "foreign_evidence",
        "extra_document",
        "duplicate_document",
        "extra_supplier",
        "extra_po",
        "extra_receipt",
        "too_many_lines",
    ],
)
def test_invalid_snapshot_is_rejected(mutation):
    value = snapshot()
    if mutation == "context_revision":
        value["context_generation"] = "2"
    elif mutation == "source_hash":
        value["documents"][0]["content"] += "changed"
    elif mutation == "missing_invoice":
        value["context"]["registry"].pop()
    elif mutation == "duplicate_case":
        value["context"]["registry"][1]["case_id"] = value["context"]["registry"][0][
            "case_id"
        ]
    elif mutation == "unknown_kind":
        value["documents"][1]["source_records"][0]["record_kind"] = "unclassified"
    elif mutation == "labels":
        value["context"]["registry"][0]["labels"] = {}
    elif mutation == "pdf":
        value["documents"][0]["profile"] = "pdf"
    elif mutation == "foreign_evidence":
        value["context"]["completeness"]["evidence"][0]["normalization_id"] = str(
            uuid4()
        )
    elif mutation == "extra_document":
        value["documents"].append(value["documents"][0])
    elif mutation == "duplicate_document":
        value["documents"][1] = value["documents"][0]
    elif mutation.startswith("extra_"):
        index = {"extra_supplier": 1, "extra_po": 2, "extra_receipt": 3}[mutation]
        row = copy.deepcopy(value["documents"][index]["source_rows"][0])
        row["id"] = str(uuid4())
        value["documents"][index]["source_rows"].append(row)
    elif mutation == "too_many_lines":
        value = snapshot(extra_lines=901)
    with pytest.raises((ValidationError, ValueError)):
        parse(value)


def test_input_bytes_are_bounded_independently_of_character_count():
    value = snapshot()
    value["context"]["completeness"]["padding"] = "é" * (9 * 1024 * 1024)
    with pytest.raises(ValidationError, match="large_csv_input_capacity"):
        parse(value)


def test_child_task_cannot_drop_identity_or_change_snapshot():
    parent = parse(snapshot())
    for field in ("organization_id", "batch_id", "snapshot_id", "snapshot_fingerprint"):
        value = json.loads(task(parent).model_dump_json())
        value[field] = "f" * 64 if field.endswith("fingerprint") else str(uuid4())
        with pytest.raises(ValueError, match="task_snapshot_mismatch"):
            MatchingTask.model_validate_json(json.dumps(value)).verify_snapshot(parent)
    with pytest.raises(ValueError, match="task_snapshot_mismatch"):
        task(parent, [str(uuid4())]).verify_snapshot(parent)
    for cases in (
        [m["case_id"] for m in parent.context.registry[:4]],
        [parent.context.registry[0]["case_id"]] * 2,
    ):
        with pytest.raises(ValidationError):
            task(parent, cases)


def test_terminal_receipt_requires_exact_task_membership():
    child = task(parse(snapshot()))
    rows = [
        dict(
            case_id=str(c),
            state="failed",
            request_json=None,
            result_json=None,
            error_code="provider_budget_exhausted",
        )
        for c in child.case_ids
    ]
    value = dict(task=json.loads(child.model_dump_json()), observations=rows)
    receipt = MatchingReceipt.model_validate_json(json.dumps(value))
    assert len(receipt.observations) == 3
    for invalid in (rows[:-1], [rows[0]] * 3, rows + [rows[0]]):
        with pytest.raises(ValidationError):
            MatchingReceipt.model_validate_json(
                json.dumps(dict(value, observations=invalid))
            )
    value["observations"][0]["request_json"] = "{}"
    with pytest.raises(ValidationError, match="failed_observation_has_result"):
        MatchingReceipt.model_validate_json(json.dumps(value))


def test_result_does_not_accept_duplicate_cases_or_receipts():
    parent = parse(snapshot())
    child = task(parent)
    row = dict(
        case_id=str(child.case_ids[0]),
        state="failed",
        request_json=None,
        result_json=None,
        error_code="deadline_exhausted",
    )
    value = dict(
        organization_id=str(parent.organization_id),
        batch_id=str(parent.batch_id),
        snapshot_id=str(parent.snapshot_id),
        snapshot_fingerprint=fingerprint(parent),
        receipt_fingerprints=["b" * 64],
        case_results=[row],
    )
    BatchResult.model_validate_json(json.dumps(value))
    for update in (
        dict(case_results=[row, row]),
        dict(receipt_fingerprints=["b" * 64] * 2),
        dict(production_eligible=True),
    ):
        with pytest.raises(ValidationError):
            BatchResult.model_validate_json(json.dumps(dict(value, **update)))


def test_service_copies_and_wire_schemas_are_identical():
    import subprocess

    root = Path(__file__).resolve().parents[2]
    assert (root / "backend/src/contracts/large_csv.py").read_bytes() == (
        root / "agentic-workflow/src/contracts/large_csv.py"
    ).read_bytes()
    names = [
        "BatchSnapshot",
        "MatchingTask",
        "MatchingReceipt",
        "BatchResult",
        "BatchCapability",
    ]
    program = (
        "import json;from src.contracts import large_csv as c;"
        "print(json.dumps({n:getattr(c,n).model_json_schema() for n in "
        + repr(names)
        + "},sort_keys=True))"
    )
    output = subprocess.check_output(
        [str(root / "agentic-workflow/.venv/bin/python"), "-c", program],
        cwd=root / "agentic-workflow",
        text=True,
    )
    from src.contracts import large_csv

    assert json.loads(output) == {
        n: getattr(large_csv, n).model_json_schema() for n in names
    }
    assert canonical(BatchCapability())


def test_final_result_requires_every_parent_case_and_every_child_receipt():
    parent = parse(snapshot(7))
    receipts = []
    for start in range(0, 7, 3):
        child = task(
            parent, [m["case_id"] for m in parent.context.registry[start : start + 3]]
        )
        rows = [
            dict(
                case_id=str(c),
                state="failed",
                request_json=None,
                result_json=None,
                error_code="deadline_exhausted",
            )
            for c in child.case_ids
        ]
        receipts.append(
            MatchingReceipt.model_validate_json(
                json.dumps(
                    dict(task=json.loads(child.model_dump_json()), observations=rows)
                )
            )
        )
    value = dict(
        organization_id=str(parent.organization_id),
        batch_id=str(parent.batch_id),
        snapshot_id=str(parent.snapshot_id),
        snapshot_fingerprint=fingerprint(parent),
        receipt_fingerprints=[fingerprint(r) for r in receipts],
        case_results=[
            json.loads(o.model_dump_json()) for r in receipts for o in r.observations
        ],
    )
    result = BatchResult.model_validate_json(json.dumps(value))
    result.verify_membership(parent, receipts)
    for field in ("case_results", "receipt_fingerprints"):
        changed = dict(value, **{field: value[field][:-1]})
        with pytest.raises(ValueError, match="batch_result_membership"):
            BatchResult.model_validate_json(json.dumps(changed)).verify_membership(
                parent, receipts
            )
    with pytest.raises(ValueError, match="batch_result_membership"):
        result.verify_membership(parent, receipts[:-1])


def test_supported_thousand_line_boundary_and_source_bytes_limit():
    parent = parse(snapshot(extra_lines=900))
    assert len(parent.documents[0].source_rows) == 1000
    value = snapshot()
    # Every individual document still fits its field bound; aggregate must fail.
    for d in value["documents"]:
        d["content"] = "x" * 2_500_001
        d["content_hash"] = hashlib.sha256(d["content"].encode()).hexdigest()
        for e in value["context"]["completeness"]["evidence"]:
            if e["document_id"] == d["document_id"]:
                e["content_hash"] = d["content_hash"]
    with pytest.raises(ValidationError, match="large_csv_source_capacity"):
        parse(value)


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "foreign_org",
        "wrong_policy",
        "changed_context",
        "wrong_revision",
    ],
)
def test_frozen_target_requests_cannot_change_authority(mutation):
    value = snapshot()
    if mutation == "missing":
        value["requests"].pop()
    elif mutation == "duplicate":
        value["requests"][1] = value["requests"][0]
    elif mutation == "foreign_org":
        value["requests"][0]["organization_id"] = str(uuid4())
    elif mutation == "wrong_policy":
        value["requests"][0]["rule_definition"] = {"amount_tolerance": "999"}
    elif mutation == "changed_context":
        value["requests"][0]["context_fingerprint"] = "f" * 64
    elif mutation == "wrong_revision":
        value["requests"][0]["case_revision_id"] = str(uuid4())
    with pytest.raises(ValidationError):
        parse(value)
