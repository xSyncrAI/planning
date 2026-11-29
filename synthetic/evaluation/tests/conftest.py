import pytest

from synthetic.heldout.tests.conftest import copy_of as copy_of
from synthetic.heldout.tests.conftest import dev as dev
from synthetic.heldout.tests.conftest import sealed as sealed


@pytest.fixture
def configuration():
    return dict(
        dataset_version="development-v0.1",
        cohort="development",
        organization_id="00000000-0000-4000-8000-000000000064",
        versions=dict(software="test", graph="test", policy="test", parser="test", prompt="test"),
        providers=[
            dict(
                stage=s,
                provider="stub",
                model="offline",
                input_tokens=100,
                output_tokens=100,
                max_attempts=2,
                reserve_per_attempt_usd="0",
            )
            for s in ("extraction", "matching", "explanation")
        ],
        timeout_seconds=60,
        spend_ceiling_usd="0",
        repetitions=1,
        scoring_version="evaluation-064-v1",
        independence_attested=False,
        rehearsal_digest=None,
    )
