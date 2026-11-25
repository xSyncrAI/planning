"""Progress is a closed, bounded observational contract."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.contracts.progress import Observation, Stage, StageFrame


def frame(**kw):
    return dict(
        sequence=1, stage="matching", state="running", completed=0, total=2, **kw
    )


def test_progress_contract_closed_and_bounded():
    assert StageFrame(**frame()).sequence == 1
    for change in [
        dict(sequence=True),
        dict(total=True),
        dict(completed=3),
        dict(total=1001),
        dict(stage="payment"),
        dict(secret="no"),
        dict(state="completed"),
    ]:
        with pytest.raises(ValidationError):
            StageFrame(**(frame() | change))
    with pytest.raises(ValidationError):
        Stage(stage="matching", state="running", unit="requests", total=3, running=1)


def test_observation_identity_inventory_and_version():
    value = dict(
        request_id=uuid4(),
        job_id=uuid4(),
        organization_id=uuid4(),
        case_id=uuid4(),
        envelope_fingerprint="0" * 64,
        attempt_generation=1,
        sequence=1,
        last_progress_at=datetime.now(timezone.utc),
        stages=[
            dict(
                stage="matching",
                state="running",
                unit="member_work",
                total=2,
                running=1,
                queued=1,
            )
        ],
    )
    assert Observation(**value).stages[0].total == 2
    for change in [
        dict(progress_version="v0"),
        dict(attempt_generation=0),
        dict(stages=value["stages"] * 2),
        dict(envelope_fingerprint="private"),
    ]:
        with pytest.raises(ValidationError):
            Observation(**(value | change))
