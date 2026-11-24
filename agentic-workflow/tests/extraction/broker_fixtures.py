"""Synthetic durable broker fixtures with a mock Responses client."""

import copy
import json
import time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from uuid import uuid4

from src.contracts.business_transport import canonical
from src.contracts.business_v4 import BusinessSubmissionV4
from src.extraction_broker import ExtractionBroker

ROOT = Path(__file__).resolve().parents[2]


class Store:
    def __init__(self):
        self.id = str(uuid4())
        self.calls = []
        self.result = None
        self.lost = False
        self.reservations = 0
        self.events = []

    def extraction(self, function, job, **params):
        self.events.append(function)
        if self.lost:
            return {"error": "lost_lease"} if function == "pdf_claim" else False
        if function == "pdf_claim":
            return (
                {"record": self.result}
                if self.result
                else dict(
                    extraction_id=self.id,
                    generation=job["generation"],
                    phase="running",
                    calls=copy.deepcopy(self.calls),
                )
            )
        if function == "pdf_reserve":
            self.reservations += 1
            self.calls.append(
                dict(
                    ordinal=params["ordinal"],
                    reserved_usd=params["cost"],
                    record=None,
                    fields=None,
                )
            )
            return True
        if function == "pdf_record":
            call = self.calls[params["ordinal"] - 1]
            call.update(
                record=json.loads(params["record"]),
                fields=json.loads(params["fields"]) if params["fields"] else None,
            )
            return True
        if function == "pdf_complete":
            self.result = json.loads(params["result"])
            return True
        raise AssertionError(function)


def fixture():
    envelope = BusinessSubmissionV4.model_validate_json(
        (ROOT / "contracts/candidates/pdf-v4-2/submission.json").read_text()
    )
    source = next(d for d in envelope.documents if d.profile == "pdf")
    return envelope, source


def response(source):
    regions = source.preparation.regions
    fields = [
        dict(
            field_path=p,
            raw=" ".join(r.text for r in regions if r.field_path == p) or None,
            uncertain=False,
            spans=[
                dict(region=r.region, start=0, end=len(r.text))
                for r in regions
                if r.field_path == p
            ],
        )
        for p in source.preparation.field_paths
    ]
    return NS(
        usage=NS(input_tokens=100, output_tokens=100),
        model="gpt-6-luna",
        status="completed",
        output=[],
        output_text=canonical(dict(fields=fields)),
    )


def setup(side_effect=None):
    envelope, source = fixture()
    store = Store()
    client = NS(
        responses=NS(
            create=AsyncMock(return_value=response(source), side_effect=side_effect)
        )
    )
    parser = AsyncMock(return_value=source.preparation.model_dump(mode="json"))
    broker = ExtractionBroker(
        envelope,
        store,
        dict(generation=str(envelope.request.extraction_generation)),
        deadline=time.monotonic() + 180,
        api_key="synthetic-test-key",
        allowed_models=["gpt-6-luna"],
        client=client,
        parser=parser,
    )
    return envelope, source, store, client, broker
