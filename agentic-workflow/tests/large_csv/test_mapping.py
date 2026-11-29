import json

import pytest

from src.contracts.business_transport import canonical
from src.contracts.large_csv import BatchSnapshot
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession
from tests.large_csv.fixtures import evidence, parent_snapshot


def test_complete_parent_normalization_maps_to_compact_stages():
    parent = parent_snapshot(evidence(count=100))
    mapping, stages = stage_evidence(parent)
    assert len(stages.members) == 100
    assert len(mapping.lines) == 100
    session = CsvStageSession(stages)
    observation = session.observe(stages.members[0].identity.case_id)
    assert len(observation.extraction.fields) == 19
    assert (
        mapping.case_envelope(stages.members[0].identity.case_id).request.snapshot_id
        == parent.snapshot_id
    )


@pytest.mark.parametrize("mutation", ["field", "row_authority", "citation", "lineage"])
def test_parent_metadata_cannot_override_original_csv_source(mutation):
    parent = parent_snapshot(evidence(count=1))
    value = json.loads(parent.model_dump_json())
    if mutation == "field":
        value["documents"][0]["source_rows"][0]["fields_raw"]["invoice_total"] = "999"
    elif mutation == "row_authority":
        value["documents"][0]["source_rows"][0]["organization_id"] = "foreign"
    elif mutation == "citation":
        value["documents"][0]["normalization_references"][0]["text_raw"] = "forged"
    elif mutation == "lineage":
        value["line_sources"] = []
    with pytest.raises(ValueError):
        stage_evidence(BatchSnapshot.model_validate_json(canonical(value)))


def test_operator_child_capacity_is_respected_without_changing_parent_membership():
    from src.contracts.business_transport import canonical
    from src.contracts.large_csv import BatchSnapshot
    from src.large_csv_store import plan
    from tests.large_csv.fixtures import evidence, parent_snapshot

    value = parent_snapshot(evidence(count=4)).model_dump(mode="json")
    value["configuration"]["matching"]["limits"]["registry_cases"] = 2
    for request in value["requests"]:
        request["configuration"] = value["configuration"]
    parent = BatchSnapshot.model_validate_json(canonical(value))
    _, _, tasks = plan(parent)
    assert len(tasks) == 2 and all(len(t.case_ids) == 2 for t in tasks)
    assert {c for t in tasks for c in t.case_ids} == {
        r.case_id for r in parent.requests
    }
