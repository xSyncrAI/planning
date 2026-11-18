import asyncio
import io
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from src.extraction_evaluate import SpendingGuard, evaluate, score
from src.extraction_worker import read_request
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_scripted import ScriptedExtractor
from tests.extraction.helpers import request
from tests.extraction.test_pdf import EXAMPLES, local_parser


def test_cost_reservations_and_unknown_usage():
    g = SpendingGuard(".15")
    assert g.per_document == Decimal("0.011192")
    for _ in range(3):
        g.reserve()
    assert g.reserved == Decimal("0.033576")
    tiny = SpendingGuard(".01")
    with pytest.raises(ValueError, match="budget_exhausted"):
        tiny.reserve()
    assert tiny.reserved == 0
    for n in ["0", "-1", "NaN", "Infinity"]:
        with pytest.raises(ValueError):
            SpendingGuard(n)


def test_evaluation_labels_are_scored_after_execution():
    requests = []

    class Provider(ScriptedExtractor):
        def __init__(self, settings):
            self.records = []

        async def close(self):
            pass

    def runner(provider):
        class Checked(ExtractionRunner):
            async def run(self, req):
                raw = req.model_dump_json()
                assert "expected" not in raw and "quality_pass" not in raw
                requests.append(req)
                return await super().run(req)

        return Checked(provider, parser=local_parser)

    settings = SimpleNamespace(
        model="gpt-6-luna", input_tokens=12000, output_tokens=8192
    )
    r = asyncio.run(evaluate(EXAMPLES, settings, ".15", Provider, runner))
    assert r["quality_pass"] and len(requests) == 3
    assert sum(c["metrics"]["field_denominator"] for c in r["cases"]) == 82
    assert r["unknown_usage_attempts"] == 0  # scripted records explicitly absent
    assert r["cases"][2]["metrics"]["correct_blocking"]
    with pytest.raises(ValueError):
        asyncio.run(evaluate(EXAMPLES, settings, ".001", Provider, runner))
    assert len(requests) == 3


def test_bounded_stdin_and_closed_metadata():
    req = request()
    assert read_request(io.BytesIO(req.model_dump_json().encode())) == req
    with pytest.raises(ValueError):
        read_request(io.BytesIO(b"x" * (16 * 1024 * 1024 + 1)))
    data = req.model_dump(mode="json")
    data["expected_values"] = {}
    with pytest.raises(ValueError):
        read_request(io.BytesIO(json.dumps(data).encode()))


def test_required_blocker_and_hallucination_scoring():
    result = ExtractionRunner()(request())
    field = result.fields[0]
    wrong = score(result, {field.field_path: None}, None)
    assert wrong["missing_value_hallucinations"] == 1 and not wrong["quality_pass"]


def test_unknown_provider_usage_keeps_full_reservation():
    from src.contracts.extraction import ProviderRecord

    class Unknown(ScriptedExtractor):
        def __init__(self, settings):
            self.records = []

        async def extract(self, doc, parsed, timeout):
            self.records.append(
                ProviderRecord(
                    requested_model="gpt-6-luna",
                    returned_model=None,
                    prompt_version="mock",
                    input_tokens=None,
                    output_tokens=None,
                    status="completed",
                    latency_seconds=0.0,
                )
            )
            return await super().extract(doc, parsed, timeout)

        async def close(self):
            pass

    settings = SimpleNamespace(
        model="gpt-6-luna", input_tokens=12000, output_tokens=8192
    )
    r = asyncio.run(
        evaluate(
            EXAMPLES,
            settings,
            ".15",
            Unknown,
            lambda p: ExtractionRunner(p, parser=local_parser),
        )
    )
    assert r["unknown_usage_attempts"] == 3
    assert r["maximum_reserved_usd"] == "0.033576"
    assert Decimal(r["reported_usage_estimate_usd"]) == 0
