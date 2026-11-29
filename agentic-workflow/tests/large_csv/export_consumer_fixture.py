"""Finite source-replayed producer fixture for independent consumer tests."""

import json
import sys

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.large_csv import BatchOutcome
from src.matching_session import nonparticipating
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession, csv_tools, reconcile
from tests.large_csv.fixtures import evidence, parent_snapshot


def fixture(count=4, parent=None):
    source = evidence(count=count)
    definition = dict(
        rule_version="fixture-v0.1-zero-v1",
        currency="USD",
        units=["EA", "BOX"],
        quantity_tolerance="0",
        price_tolerance="0",
        amount_tolerance="0",
        money_rounding="ROUND_HALF_UP",
        missing_values="unknown",
        receipt_allocation="none",
    )
    source = source.model_copy(
        update={
            "rule_definition": definition,
            "configuration": source.configuration.model_copy(
                update={"definition_fingerprint": fingerprint(definition)}
            ),
        }
    )
    parent = parent or parent_snapshot(source)
    mapping, source = stage_evidence(parent)
    session = CsvStageSession(source)
    observations = []
    envelopes = {}
    for case in session.members:
        envelope = mapping.case_envelope(case)
        envelopes[case] = envelope
        request = session.request(case)
        record = nonparticipating(
            csv_tools(session, request, session.extract(request)), envelope
        )
        observations.append(session.observe(case, investigation=record))
    result = reconcile(
        session.reconciliation(observations, envelopes=envelopes), envelopes=envelopes
    )
    outcome = BatchOutcome(
        organization_id=parent.organization_id,
        batch_id=parent.batch_id,
        snapshot_id=parent.snapshot_id,
        snapshot_fingerprint=fingerprint(parent),
        receipt_fingerprints=["a" * 64],
        case_ids=[r.case_id for r in parent.requests],
        result_json=canonical(result),
        provider_attempts=0,
    )
    return dict(
        parent=parent.model_dump(mode="json"), outcome=outcome.model_dump(mode="json")
    )


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--parent":
        from pathlib import Path

        from src.contracts.large_csv import BatchSnapshot

        parent = BatchSnapshot.model_validate_json(Path(sys.argv[2]).read_bytes())
        print(json.dumps(fixture(parent=parent)))
    else:
        print(json.dumps(fixture(int(sys.argv[1]) if len(sys.argv) > 1 else 4)))
