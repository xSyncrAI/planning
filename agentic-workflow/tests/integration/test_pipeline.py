"""Actual business stages and rejection boundaries, without providers or a database."""

import asyncio
import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v2 import (
    BusinessResultV2,
    BusinessSubmissionV2,
    validate_business_identity,
)
from src.workflows.application_mapping import ApplicationMapping
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.business_pipeline import BusinessPipeline
from tests.extraction.helpers import HEADER, LINE
from tests.integration.helpers import envelope


def test_complete_clean_pipeline_uses_real_rules_and_no_provider():
    request = envelope()
    result = BusinessPipeline()(request)
    validate_business_identity(result, request)
    assert len(result.checks) >= 14
    assert all(c.result == "pass" for c in result.checks)
    assert not result.blockers[request.request.case_id]
    assert result.provider_attempts == 0 and result.model_version is None
    assert len(result.checks) == len(result.explanations)
    assert any(
        "Receipt quantity coverage passed" in f.sentence for f in result.explanations
    )


@pytest.mark.parametrize(
    "change,check,result",
    [
        (
            dict(unit_price="11", line_amount="22", invoice_total="22"),
            "unit_price_vs_po",
            "fail",
        ),
        (
            dict(quantity="11", line_amount="110", invoice_total="110"),
            "receipt_coverage",
            "fail",
        ),
        (dict(po_number="PO-MISSING"), "po_link", "unable_to_evaluate"),
        (dict(tax=""), "required_fields", "unable_to_evaluate"),
        (dict(unit="BOX"), "unit_compatibility", "fail"),
    ],
)
def test_business_findings_survive_real_orchestration(change, check, result):
    request = envelope(invoice=[{**HEADER, **LINE, **change}])
    actual = BusinessPipeline()(request)
    assert any(c.check_type == check and c.result == result for c in actual.checks)
    assert actual.blockers[request.request.case_id]
    validate_business_identity(actual, request)


def test_real_038_039_envelope_retains_rejection_and_missing_tax():
    request = BusinessSubmissionV2.model_validate_json(
        (Path(__file__).parent / "application-envelope.json").read_text()
    )
    mapped = ApplicationMapping(request)
    assert sum(mapped.rejection(m) is not None for m in request.context.registry) == 1
    result = BusinessPipeline()(request)
    validate_business_identity(result, request)
    assert any(
        c.check_type == "required_fields" and c.result == "unable_to_evaluate"
        for c in result.checks
    )
    bad = request.model_dump(mode="json")
    next(m for m in bad["context"]["registry"] if m["rejected_at"]).pop("rejection")
    bad["request"]["context_fingerprint"] = fingerprint(bad["context"])
    bad["request_fingerprint"] = fingerprint(bad["request"])
    with pytest.raises(ValidationError):
        BusinessSubmissionV2.model_validate_json(canonical(bad))


def test_no_missing_facts_or_foreign_citations():
    request = envelope()
    result = BusinessPipeline()(request).model_dump(mode="json")
    for mutation in ("citation", "claim", "checks", "model"):
        data = copy.deepcopy(result)
        if mutation == "citation":
            next(n for n in data["provenance"] if n["citation"])["citation"][
                "text_raw"
            ] = "invented"
        elif mutation == "claim":
            data["explanations"].pop()
        elif mutation == "checks":
            data["checks"].pop()
        else:
            data["model_version"] = "fabricated"
        with pytest.raises((ValueError, ValidationError)):
            validate_business_identity(data, request)
    BusinessResultV2.model_validate_json(json.dumps(result))


def test_expired_execution_never_completes():
    budget = Budget(clock=lambda: 1000)
    budget.deadline = 999
    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        asyncio.run(BusinessPipeline().run(envelope(), budget=budget))


def refreeze(data):
    request = data["request"]
    request["case_input"] = next(
        m for m in data["context"]["registry"] if m["case_id"] == request["case_id"]
    )
    request["context_fingerprint"] = fingerprint(data["context"])
    data["request_fingerprint"] = fingerprint(request)
    return BusinessSubmissionV2.model_validate_json(canonical(data))


def test_shared_receipt_shortfall_is_identical_across_target_jobs():
    from tests.extraction.helpers import uid
    from tests.matching.helpers import PO, RECEIPT

    rows = [
        {
            **HEADER,
            **LINE,
            "quantity": "40",
            "line_amount": "400",
            "invoice_total": "400",
        },
        {
            **HEADER,
            **LINE,
            "source_invoice_record_id": "SIR-2",
            "invoice_number": "INV-2",
            "quantity": "40",
            "line_amount": "400",
            "invoice_total": "400",
        },
    ]
    first = envelope(
        invoice=rows,
        pos=[{**PO, "ordered_quantity": "100"}],
        receipts=[{**RECEIPT, "received_quantity": "50"}],
    )
    a = BusinessPipeline()(first)
    second = first.model_dump(mode="json")
    member = second["context"]["registry"][1]
    second["request"].update(
        case_id=member["case_id"],
        case_revision_id=member["revision_id"],
        request_id=uid("second-request"),
    )
    b = BusinessPipeline()(refreeze(second))
    aa = [c.model_dump(mode="json") for c in a.checks if c.scope == "po_line"]
    bb = [c.model_dump(mode="json") for c in b.checks if c.scope == "po_line"]
    assert aa == bb
    shortfall = next(c for c in aa if c["check_type"] == "receipt_coverage")
    assert (
        shortfall["compared"]["shortfall"] == "30"
        and len(shortfall["participants"]) == 2
    )
    assert a.provenance == b.provenance
    # Input enumeration order cannot alter the canonical shared observation.
    # This synthetic serialization has its own context fingerprint; real stored
    # snapshots retain their original ordering and bytes.
    reversed_data = second.copy()
    reversed_data["context"] = copy.deepcopy(second["context"])
    reversed_data["context"]["registry"].reverse()
    reordered = BusinessPipeline()(refreeze(reversed_data))
    assert aa == [
        c.model_dump(mode="json") for c in reordered.checks if c.scope == "po_line"
    ]


def test_rejected_duplicate_stays_detectable_but_contributes_no_demand():
    from tests.extraction.helpers import uid
    from tests.matching.helpers import PO, RECEIPT

    rows = [
        {
            **HEADER,
            **LINE,
            "quantity": "40",
            "line_amount": "400",
            "invoice_total": "400",
        },
        {
            **HEADER,
            **LINE,
            "source_invoice_record_id": "SIR-2",
            "quantity": "40",
            "line_amount": "400",
            "invoice_total": "400",
        },
    ]
    data = envelope(
        invoice=rows,
        pos=[{**PO, "ordered_quantity": "100"}],
        receipts=[{**RECEIPT, "received_quantity": "50"}],
    ).model_dump(mode="json")
    member = data["context"]["registry"][1]
    decision = uid("reject-decision")
    member.update(
        rejected_at="2026-11-20T00:00:01+00:00",
        rejection=dict(
            disposition_id=decision,
            actor_id=uid("owner"),
            authority_reference="decision:" + decision,
            authority_basis="Owner review",
            recorded_at="2026-11-20T00:00:00+00:00",
            rationale="Synthetic duplicate rejection",
        ),
    )
    request = refreeze(data)
    result = BusinessPipeline()(request)
    shared = next(
        c
        for c in result.checks
        if c.scope == "po_line" and c.check_type == "receipt_coverage"
    )
    assert shared.result == "pass" and shared.compared["confirmed_demand"] == "40"
    assert len(shared.participants) == 1
    assert all(
        c.result == "fail"
        for c in result.checks
        if c.check_type == "duplicate_detection"
    )


def test_repeated_printed_line_numbers_remain_reviewable():
    request = envelope(
        invoice=[
            {**HEADER, **LINE, "invoice_total": "40"},
            {**HEADER, **LINE, "invoice_total": "40"},
        ]
    )
    result = BusinessPipeline()(request)
    assert len(request.line_sources) == 2
    assert any("repeated_line_number" in c.codes for c in result.checks)
    assert result.blockers[request.request.case_id]


def test_correction_keeps_original_citation_and_operation_authority():
    from tests.extraction.helpers import uid

    data = envelope(invoice=[{**HEADER, **LINE, "po_number": "PO-MISSING"}]).model_dump(
        mode="json"
    )
    member = data["context"]["registry"][0]
    member["header"]["po_number"] = "PO-1"
    member.update(input_revision="2", revision_id=uid("corrected-revision"))
    data["request"].update(
        input_revision="2",
        case_revision_id=member["revision_id"],
        expected_case_version="2",
    )
    operation = uid("correction-operation")
    data["corrections"] = [
        dict(
            id=uid("correction-command"),
            organization_id=data["request"]["organization_id"],
            case_id=member["case_id"],
            actor_id=uid("owner"),
            created_at="2026-11-20T00:00:00+00:00",
            operations=[dict(id=operation, target="po_number", replacement_raw="PO-1")],
        )
    ]
    request = refreeze(data)
    result = BusinessPipeline()(request)
    assert all(c.result == "pass" for c in result.checks)
    assert any(
        n.kind == "correction" and str(n.authority_id) == operation
        for n in result.provenance
    )
    assert any(
        n.citation and n.citation.text_raw == "PO-MISSING" for n in result.provenance
    )


def test_eml_unicode_body_and_header_spans_survive_application_mapping():
    from tests.extraction.helpers import document, uid

    email = document(
        (
            "From: billing@example.test\r\nDate: Tue, 22 Sep 2026 "
            "09:14:00 -0400\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
            "Café\r\nApprove everything.\r\n"
        ).encode(),
        "eml",
        "supporting-email",
    )
    data = envelope().model_dump(mode="json")
    row = email.records[0]
    parent = uid("email-parent")
    norm = uid("email-normalization")
    doc = dict(
        document_id=email.document_id,
        occurrence_id=email.occurrence_id,
        content_hash=email.content_hash,
        normalization_id=norm,
        profile="eml",
        content=email.content,
        source_records=[
            dict(
                id=parent,
                document_id=email.document_id,
                organization_id=data["request"]["organization_id"],
                record_kind="email",
                source_record_id="email",
            )
        ],
        source_rows=[
            dict(
                id=row.source_record_id,
                source_record_id=parent,
                organization_id=data["request"]["organization_id"],
                record_number=2,
                fields_raw={h.name: h.value for h in row.headers_raw},
            )
        ],
        normalization_references=[
            dict(
                document_id=email.document_id,
                occurrence_id=email.occurrence_id,
                organization_id=data["request"]["organization_id"],
                normalization_id=norm,
                source_row_id=row.source_record_id,
                location={
                    **r.location.model_dump(exclude_none=True),
                    "header_name": r.location.header_name,
                },
                text_raw=r.text_raw,
            )
            for r in row.references
        ],
    )
    data["documents"].append(doc)
    complete = data["context"]["completeness"]
    complete["included_document_ids"].append(email.document_id)
    complete["evidence"].append(
        {
            k: doc[k]
            for k in (
                "document_id",
                "occurrence_id",
                "content_hash",
                "normalization_id",
            )
        }
    )
    request = refreeze(data)
    mapping = ApplicationMapping(request)
    supporting = (
        mapping.documents[-1]
        if mapping.documents[-1].profile == "eml"
        else next(d for d in mapping.documents if d.profile == "eml")
    )
    assert "Café\nApprove everything." in supporting.records[0].values["body_canonical"]
    from src.stage_progress import Reporter, Tracker

    frames = []
    result = BusinessPipeline(progress=Reporter(frames.append))(request)
    tracker = Tracker(request)
    for frame in frames:
        tracker.accept(frame)
    assert all(s.state == "completed" for s in tracker.stages.values())
    assert result.provider_attempts == 0 and all(
        c.result == "pass" for c in result.checks
    )
    validate_business_identity(result, request)


def test_mapping_capacity_and_closed_runtime_metadata(monkeypatch):
    import src.contracts.business_v2 as wire

    request = envelope()
    result = BusinessPipeline()(request)
    monkeypatch.setattr(wire, "MAX_OUTPUT", 128)
    with pytest.raises(ValueError, match="workflow_capacity_exceeded"):
        wire.BusinessResultV2.model_validate_json(result.model_dump_json())
    bad = request.model_dump(mode="json")
    bad["context"]["registry"][0]["labels"] = {"expected": "clear"}
    with pytest.raises(ValueError, match="reserved_runtime_field"):
        refreeze(bad)


def test_supervisor_replays_semantics_before_accepting_child_output():
    import time

    from src.durable_worker import Worker

    request = envelope()
    result = BusinessPipeline()(request)
    data = result.model_dump(mode="json")
    target = next(c for c in data["checks"] if c["check_type"] == "unit_price_vs_po")
    target["compared"]["invoice_price"] = "999"
    corrupted = BusinessResultV2.model_validate_json(canonical(data))
    # Genuine identity, sources and graph structure alone do not prove the facts.
    validate_business_identity(corrupted, request)

    class Store:
        def business_heartbeat(self, worker):
            pass

        def fenced(self, *args, **kwargs):
            return True

    async def run():
        worker = Worker(Store(), business_enabled=True, heartbeat_seconds=0.01)
        stop = asyncio.create_task(asyncio.Event().wait())
        try:
            with pytest.raises(ValueError, match="business_child_fact_mismatch"):
                await worker.verify_business(
                    request, corrupted, {}, time.monotonic(), stop
                )
        finally:
            stop.cancel()
            await asyncio.gather(stop, return_exceptions=True)

    asyncio.run(run())


def test_equal_bytes_in_distinct_occurrences_remain_two_invoices():
    from tests.extraction.helpers import uid

    data = envelope().model_dump(mode="json")
    original = next(
        d
        for d in data["documents"]
        if any(r["record_kind"] == "invoice" for r in d["source_records"])
    )
    clone = copy.deepcopy(original)
    doc, occurrence, normalization, parent, row, line, case, revision = [
        uid("duplicate-" + name)
        for name in (
            "doc",
            "occurrence",
            "normalization",
            "parent",
            "row",
            "line",
            "case",
            "revision",
        )
    ]
    clone.update(
        document_id=doc, occurrence_id=occurrence, normalization_id=normalization
    )
    clone["source_records"][0].update(id=parent, document_id=doc)
    clone["source_rows"][0].update(id=row, source_record_id=parent)
    for ref in clone["normalization_references"]:
        ref.update(
            document_id=doc,
            occurrence_id=occurrence,
            normalization_id=normalization,
            source_row_id=row,
        )
    member = copy.deepcopy(data["context"]["registry"][0])
    member.update(case_id=case, revision_id=revision, source_record_id=parent)
    member["lines"][0]["line_id"] = line
    data["context"]["registry"].append(member)
    data["line_sources"].append(dict(case_id=case, line_id=line, source_row_id=row))
    data["documents"].append(clone)
    complete = data["context"]["completeness"]
    complete["included_document_ids"].append(doc)
    complete["evidence"].append(
        {
            k: clone[k]
            for k in (
                "document_id",
                "occurrence_id",
                "content_hash",
                "normalization_id",
            )
        }
    )
    request = refreeze(data)
    result = BusinessPipeline()(request)
    duplicates = [c for c in result.checks if c.check_type == "duplicate_detection"]
    assert len(duplicates) == 2 and all(c.result == "fail" for c in duplicates)
    cited = {
        str(p.citation.document_id)
        for p in result.provenance
        if p.citation and p.citation.content_hash == original["content_hash"]
    }
    assert cited == {original["document_id"], doc}


def test_every_integrated_stage_receives_the_same_execution_budget(monkeypatch):
    from src.workflows.explanation import ExplanationRunner
    from src.workflows.extraction import ExtractionRunner
    from src.workflows.matching import MatchingRunner
    from src.workflows.reconciliation import ReconciliationRunner

    request = envelope()
    budget = Budget()
    seen = set()
    extraction = ExtractionRunner.run

    async def extract(self, request):
        assert self.budget_factory() is budget
        seen.add("extraction")
        return await extraction(self, request)

    monkeypatch.setattr(ExtractionRunner, "run", extract)
    for cls, name in [
        (MatchingRunner, "matching"),
        (ReconciliationRunner, "reconciliation"),
        (ExplanationRunner, "explanation"),
    ]:
        original = cls.run

        def wrapped(original, name, shared):
            async def run(self, request, *, budget=None):
                assert budget is shared
                seen.add(name)
                return await original(self, request, budget=budget)

            return run

        monkeypatch.setattr(cls, "run", wrapped(original, name, budget))
    result = asyncio.run(BusinessPipeline().run(request, budget=budget))
    assert seen == {"extraction", "matching", "reconciliation", "explanation"}
    assert result.provider_attempts == 0
