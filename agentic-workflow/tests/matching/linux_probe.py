"""Offline isolated parser + matching replay probe; run in workflow Docker image."""

import asyncio
import json
from pathlib import Path

from src.contracts.extraction import ExtractionRequest
from src.contracts.matching import Completeness, MatchingRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_scripted import ScriptedExtractor
from src.workflows.matching import MatchingRunner


async def main():
    results = []
    for name in ("classic", "variant", "five-missing-tax"):
        req = ExtractionRequest.model_validate_json(
            Path(f"/app/examples/extraction/{name}-request.json").read_bytes()
        )
        extracted = await ExtractionRunner(ScriptedExtractor()).run(req)
        request = MatchingRequest(
            extraction_request=req,
            extraction_result=extracted,
            context=Completeness(
                identity=req.identity,
                batch_id=req.identity.snapshot_id,
                suppliers=False,
                purchase_orders=False,
                receipts=False,
            ),
            bindings=(),
        )
        result = await MatchingRunner().run(request)
        assert not result.attempts and not result.production_eligible
        assert not result.candidates[0].complete
        field = extracted.fields[0]
        bad = extracted.model_copy(
            update={
                "fields": (
                    field.model_copy(update={"value": "FAKE"}),
                    *extracted.fields[1:],
                )
            }
        )
        try:
            await MatchingRunner().run(
                request.model_copy(update={"extraction_result": bad})
            )
        except ProcessingFailure:
            pass
        else:
            raise AssertionError("tampered PDF result accepted")
        results.append(
            {
                "document": name,
                "fields": len(extracted.fields),
                "matching_calls": 0,
                "tampering_rejected": True,
            }
        )
    print(json.dumps({"matching_linux_probe": results}))


if __name__ == "__main__":
    asyncio.run(main())
