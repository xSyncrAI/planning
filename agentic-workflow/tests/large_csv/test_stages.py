import json
import time

import pytest
from pydantic import ValidationError

from src.contracts.business_transport import canonical
from src.contracts.csv_stages import (
    CsvEvidence,
    CsvObservation,
    CsvReconciliationRequest,
)
from src.contracts.extraction import Proposal
from src.workflows.csv_stages import CsvStageSession, reconcile
from src.workflows.extraction import normalized_proposal
from tests.large_csv.fixtures import evidence


def test_hundred_csv_invoices_are_reconciled_in_one_complete_context():
    started = time.monotonic()
    session = CsvStageSession(evidence())
    observations = tuple(session.observe(case) for case in session.members)
    request = session.reconciliation(observations)
    result = reconcile(request)
    assert len(result.case_ids) == 100
    assert len(observations) == 100
    price = [check for check in result.checks if "price_mismatch" in check.codes]
    assert len(price) == 10
    assert result.request_fingerprint
    assert time.monotonic() - started < 180
    raw = request.model_dump_json()
    # One shared evidence body, not one body per case.
    assert raw.count('"schema_version":"csv-evidence-v2"') == 1
    assert len(raw.encode()) < 32 * 1024 * 1024
    reconcile(request, supplied_result=result)


def test_thousand_line_invoice_retains_every_repeated_field():
    started = time.monotonic()
    source = evidence(lines=1000)
    session = CsvStageSession(source)
    case = next(iter(session.members))
    observation = session.observe(case)
    assert len(observation.extraction.fields) == 19000
    assert (
        len(
            [
                f
                for f in observation.extraction.fields
                if f.field_path.endswith(".line_number")
            ]
        )
        == 1000
    )
    assert not observation.extraction.blockers
    request = session.reconciliation((observation,))
    result = reconcile(request)
    assert len(result.case_ids) == 1
    assert any("unsupported_repeated_po_line_mapping" in c.codes for c in result.checks)
    assert len([c for c in result.checks if c.check_type == "line_arithmetic"]) == 1000
    assert time.monotonic() - started < 180
    invoice = next(d for d in source.documents if d.records[0].kind == "invoice")
    with pytest.raises(ValidationError):
        normalized_proposal(invoice, "SIR-1")
    assert Proposal.model_fields["fields"].metadata


def test_cross_group_duplicate_and_shared_quantity_are_global():
    session = CsvStageSession(evidence(count=4, duplicate=True))
    members = tuple(session.observe(case) for case in session.members)
    result = reconcile(session.reconciliation(members))
    assert len([c for c in result.checks if "possible_duplicate" in c.codes]) == 4
    session = CsvStageSession(evidence(count=2, shared=True))
    members = tuple(session.observe(case) for case in session.members)
    result = reconcile(session.reconciliation(members))
    shortages = [
        c for c in result.checks if c.scope == "po_line" and c.result == "fail"
    ]
    assert shortages
    assert all(len(c.participants) == 2 for c in shortages)
    assert any("30" in c.compared.values() for c in shortages)


def test_missing_member_and_forged_case_or_fields_are_rejected():
    session = CsvStageSession(evidence(count=3))
    members = tuple(session.observe(case) for case in session.members)
    with pytest.raises(ValidationError, match="csv_incomplete_registry"):
        session.reconciliation(members[:-1])
    changed = json.loads(members[0].model_dump_json())
    changed["extraction"]["fields"][0]["value"] = "forged"
    with pytest.raises(ValueError, match="csv_observation_replay_mismatch"):
        session.verify(CsvObservation.model_validate_json(json.dumps(changed)))
    request = session.reconciliation(members)
    result = reconcile(request)
    changed = json.loads(result.model_dump_json())
    changed["checks"][0]["compared"] = {"invented": "99"}
    with pytest.raises(ValueError, match="csv_reconciliation_replay_mismatch"):
        reconcile(request, supplied_result=changed)


def test_genuine_source_hash_does_not_bless_forged_normalized_values():
    source = evidence(count=1)
    changed = json.loads(source.model_dump_json())
    changed["documents"][0]["records"][0]["values"]["invoice_total"] = "999"
    with pytest.raises(ValueError, match="csv_normalization_mismatch"):
        CsvStageSession(CsvEvidence.model_validate_json(json.dumps(changed)))


def test_shared_reference_fingerprint_is_not_semantic_proof():
    session = CsvStageSession(evidence(count=1))
    observation = session.observe(next(iter(session.members)))
    request = session.reconciliation((observation,))
    changed = json.loads(request.model_dump_json())
    changed["references"]["references"][0]["values"]["supplier_name"] = "forged"
    from src.contracts.business_transport import fingerprint

    replacement = fingerprint(changed["references"])
    for member in changed["observations"]:
        member["matching"]["reference_fingerprint"] = replacement
    with pytest.raises(ValueError, match="csv_reference_replay_mismatch"):
        reconcile(CsvReconciliationRequest.model_validate_json(canonical(changed)))


def test_corrected_values_keep_original_citations_and_authority_lineage():
    from src.contracts.extraction import Correction
    from tests.extraction.helpers import uid

    source = evidence(count=1)
    member = source.members[0]
    invoice = next(d for d in source.documents if d.records[0].kind == "invoice")
    path = "records." + invoice.records[0].source_record_id + ".unit_price"
    correction = Correction(
        correction_id=uid("csv-correction"),
        organization_id=member.identity.organization_id,
        case_id=member.identity.case_id,
        input_revision="1",
        field_path=path,
        replacement_raw="12",
        actor_id=uid("owner"),
        authority_reference="correction:" + uid("csv-correction"),
        recorded_at="2026-11-29T12:00:00+00:00",
    )
    source = source.model_copy(
        update={"members": (member.model_copy(update={"corrections": (correction,)}),)}
    )
    session = CsvStageSession(source)
    observation = session.observe(member.identity.case_id)
    field = next(f for f in observation.extraction.fields if f.field_path == path)
    assert field.value == "12" and field.original.raw == "10"
    assert field.correction == correction and field.method == "correction"
    result = reconcile(session.reconciliation((observation,)))
    assert any(
        p.kind == "correction" and p.authority_id == correction.correction_id
        for p in result.provenance
    )
    forged = json.loads(observation.model_dump_json())
    forged["request"]["corrections"][0]["actor_id"] = uid("foreign-owner")
    with pytest.raises(ValueError):
        session.verify(CsvObservation.model_validate_json(json.dumps(forged)))


@pytest.mark.parametrize("count", [101, 1000])
def test_stage_member_capacity_remains_finite(count):
    with pytest.raises(ValidationError):
        evidence(count=count)


def test_bundled_evidence_preserves_all_source_dependencies():
    session = CsvStageSession(evidence(count=4, shared=True))
    result = reconcile(
        session.reconciliation(tuple(session.observe(case) for case in session.members))
    )
    nodes = {node.id: node for node in result.provenance}
    seen = set()

    def visit(key, active):
        assert key in nodes and key not in active
        if key in seen:
            return
        for parent in nodes[key].parents:
            visit(parent, active | {key})
        seen.add(key)

    for check in result.checks:
        for key in check.references:
            visit(key, set())
    assert any(nodes[key].kind == "source" for key in seen)
    assert all(
        node.parents
        for node in result.provenance
        if node.value == "csv-evidence-set-v2"
    )
