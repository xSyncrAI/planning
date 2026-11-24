"""Mixed frozen registry, durable replay and truthful PDF failures."""

import asyncio
import copy
from uuid import UUID

import pytest

from src.contracts.business_transport import canonical
from src.contracts.business_v4 import validate_business_identity
from src.extraction_proxy import ExtractionProxy
from src.workflows.business_budget import ProcessingFailure
from src.workflows.pdf_pipeline import PdfPipeline, RecordedExtractor
from tests.extraction.broker_fixtures import setup


def test_complete_mixed_pipeline_replay_has_no_provider_access():
    async def run():
        envelope, source, store, client, broker = setup()
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(
            envelope
        )
        assert validate_business_identity(result, envelope) == result
        assert result.provider_attempts == 1 and len(result.case_findings) == 3
        assert {str(e.document_id) for e in result.extractions} == {
            str(source.document_id)
        }
        assert all(e.state == "completed" for e in result.extractions)
        client.responses.create.side_effect = AssertionError(
            "unexpected provider invocation"
        )
        assert (
            await PdfPipeline(
                RecordedExtractor(result.extractions, result.provider_attempts)
            ).run(envelope)
            == result
        )
        assert client.responses.create.await_count == 1
        return result

    asyncio.run(run())


def test_terminal_failure_keeps_registry_and_blockers():
    async def run():
        envelope, source, store, client, broker = setup()
        client.responses.create.side_effect = ValueError("synthetic provider outage")
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(
            envelope
        )
        pdf_case = next(
            m["case_id"]
            for m in envelope.context.registry
            if m["source_record_id"] == source.source_records[0]["id"]
        )
        assert (
            len(result.case_findings) == 3
            and result.extractions[0].state == "permanent_failed"
        )
        assert "extraction_permanent_failed" in result.blockers[UUID(pdf_case)]
        assert (
            await PdfPipeline(RecordedExtractor(result.extractions, 1)).run(envelope)
            == result
        )

    asyncio.run(run())


@pytest.mark.parametrize("change", ["omitted", "value", "span", "profile", "document"])
def test_replay_rejects_changed_durable_records(change):
    async def run():
        envelope, _, _, _, broker = setup()
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(
            envelope
        )
        records = copy.deepcopy(result.extractions)
        if change == "omitted":
            records = []
        else:
            data = records[0].model_dump(mode="json")
            if change == "value":
                present = next(f for f in data["fields"] if f["raw"])
                present["raw"] = "forged with real citation"
            elif change == "span":
                present = next(f for f in data["fields"] if f["spans"])
                present["spans"][0]["region"] = "r9999"
            elif change == "profile":
                data["configuration_fingerprint"] = "0" * 64
            else:
                data["document_id"] = "00000000-0000-0000-0000-000000000001"
            # Feed serialized untrusted records to the closed model at the boundary.
            records = [type(records[0]).model_validate_json(canonical(data))]
        with pytest.raises(ProcessingFailure):
            await PdfPipeline(RecordedExtractor(records)).run(envelope)

    asyncio.run(run())


def mixed_envelope(invoice_number="INV-1", quantity_limit="3"):
    from src.contracts.business_transport import fingerprint
    from src.contracts.business_v4 import BusinessSubmissionV4
    from tests.extraction.broker_fixtures import fixture
    from tests.extraction.helpers import HEADER, LINE
    from tests.integration.helpers import envelope
    from tests.matching.helpers import PO, RECEIPT

    original, pdf = fixture()
    data = envelope(
        invoice=[
            {**HEADER, **LINE, "item_code": "IT1", "invoice_number": invoice_number}
        ],
        pos=[{**PO, "item_code": "IT1", "ordered_quantity": quantity_limit}],
        receipts=[{**RECEIPT, "item_code": "IT1", "received_quantity": quantity_limit}],
    ).model_dump(mode="json")
    pdf_member = next(
        m
        for m in original.context.registry
        if m["source_record_id"] == pdf.source_records[0]["id"]
    )
    data["documents"].append(pdf.model_dump(mode="json"))
    data["context"]["registry"].append(copy.deepcopy(pdf_member))
    data["context"]["completeness"]["included_document_ids"].append(
        str(pdf.document_id)
    )
    data["context"]["completeness"]["evidence"].append(
        dict(
            document_id=str(pdf.document_id),
            occurrence_id=str(pdf.occurrence_id),
            content_hash=pdf.content_hash,
            normalization_id=str(pdf.normalization_id),
        )
    )
    data["line_sources"].extend(
        copy.deepcopy(
            [b for b in original.line_sources if b["case_id"] == pdf_member["case_id"]]
        )
    )
    data.update(
        transport_version="durable-business-v4",
        mapping_version="application-source-v4",
        graph_version="business-pipeline-v3",
    )
    data["request"]["configuration"]["extraction"] = (
        original.request.configuration.extraction.model_dump(mode="json")
    )
    data["request"]["extraction_generation"] = str(
        original.request.extraction_generation
    )
    data["request"]["context_fingerprint"] = fingerprint(data["context"])
    data["request_fingerprint"] = fingerprint(data["request"])
    return BusinessSubmissionV4.model_validate_json(canonical(data))


def test_mixed_shared_quantity_duplicates_and_target_independence():
    from uuid import uuid4

    from src.contracts.business_transport import fingerprint
    from src.contracts.business_v4 import BusinessSubmissionV4

    async def run():
        env = await asyncio.to_thread(mixed_envelope)
        _, _, _, client, broker = setup()
        broker.envelope, broker.config = env, env.request.configuration.extraction
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(env)
        shared = [c for c in result.checks if c.scope == "po_line"]
        assert len(shared) == 2 and all(c.result == "fail" for c in shared)
        assert all(
            c.compared["confirmed_demand"] == "4" and len(c.participants) == 2
            for c in shared
        )
        duplicates = [c for c in result.checks if c.check_type == "duplicate_detection"]
        assert len(duplicates) == 2 and all(c.result == "fail" for c in duplicates)
        data = env.model_dump(mode="json")
        target = data["context"]["registry"][-1]
        data["request"].update(
            request_id=str(uuid4()),
            case_id=target["case_id"],
            case_revision_id=target["revision_id"],
            case_input=target,
            input_revision=target["input_revision"],
        )
        data["request_fingerprint"] = fingerprint(data["request"])
        sibling = BusinessSubmissionV4.model_validate_json(canonical(data))
        replay = await PdfPipeline(RecordedExtractor(result.extractions)).run(sibling)
        assert [c for c in replay.checks if c.scope == "po_line"] == shared
        assert client.responses.create.await_count == 1

    asyncio.run(run())


def test_rejection_removes_pdf_quantity_but_retains_duplicate_findings():
    from uuid import uuid4

    from src.contracts.business_transport import fingerprint
    from src.contracts.business_v4 import BusinessSubmissionV4

    async def run():
        env = await asyncio.to_thread(mixed_envelope)
        data = env.model_dump(mode="json")
        target = data["context"]["registry"][-1]
        decision = str(uuid4())
        target.update(
            rejected_at="2026-11-20T00:00:01+00:00",
            rejection=dict(
                disposition_id=decision,
                actor_id=str(uuid4()),
                authority_reference="decision:" + decision,
                authority_basis="Owner review",
                recorded_at="2026-11-20T00:00:00+00:00",
                rationale="Synthetic duplicate rejection",
            ),
        )
        data["request"]["context_fingerprint"] = fingerprint(data["context"])
        data["request_fingerprint"] = fingerprint(data["request"])
        env = BusinessSubmissionV4.model_validate_json(canonical(data))
        _, _, _, _, broker = setup()
        broker.envelope, broker.config = env, env.request.configuration.extraction
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(env)
        shared = [c for c in result.checks if c.scope == "po_line"]
        assert len(shared) == 2 and all(
            c.result == "pass" and c.compared["confirmed_demand"] == "2" for c in shared
        )
        assert all(
            c.result == "fail"
            for c in result.checks
            if c.check_type == "duplicate_detection"
        )

    asyncio.run(run())


def test_supervisor_replay_rejects_omitted_blocker_or_altered_comparison():
    import time

    from src.contracts.business_v4 import BusinessResultV4
    from src.durable_worker import Worker

    async def run():
        env, _, _, _, broker = setup()
        result = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(env)

        class Store:
            def extraction_heartbeat(self, *args, **kwargs):
                pass

            def fenced(self, *args, **kwargs):
                return True

        worker = Worker(Store(), business_enabled=True, extraction_enabled=True)
        for change in ("blocker", "comparison"):
            data = result.model_dump(mode="json")
            if change == "blocker":
                case = next(k for k, v in data["blockers"].items() if v)
                data["blockers"][case] = []
            else:
                data["checks"][0]["compared"]["forged"] = "999"
            altered = BusinessResultV4.model_validate_json(canonical(data))
            stop = asyncio.create_task(asyncio.Event().wait())
            try:
                with pytest.raises(ValueError, match="business_child_fact_mismatch"):
                    await worker.verify_business(
                        env, altered, {}, time.monotonic(), stop
                    )
            finally:
                stop.cancel()
                await asyncio.gather(stop, return_exceptions=True)

    asyncio.run(run())


def test_recovered_extraction_changes_checks_but_cached_replay_keeps_identity():
    async def run():
        envelope, source, store, client, broker = setup()
        original = await PdfPipeline(ExtractionProxy(exchange=broker.handle)).run(
            envelope
        )
        cached = await PdfPipeline(RecordedExtractor(original.extractions)).run(
            envelope
        )
        assert original.checks == cached.checks
        recovered_records = [
            e.model_copy(update={"id": UUID(int=e.id.int + 1)})
            for e in original.extractions
        ]
        recovered = await PdfPipeline(RecordedExtractor(recovered_records)).run(
            envelope
        )
        assert validate_business_identity(recovered, envelope) == recovered
        assert {c.id for c in original.checks}.isdisjoint(
            c.id for c in recovered.checks
        )
        assert [(c.check_type, c.compared, c.result) for c in original.checks] == [
            (c.check_type, c.compared, c.result) for c in recovered.checks
        ]

    asyncio.run(run())
