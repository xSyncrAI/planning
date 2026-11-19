"""Offline Linux isolated-PDF replay through extraction, matching and reconciliation."""

import asyncio
import json
from pathlib import Path

from src.contracts.extraction import ExtractionRequest
from src.contracts.matching import Completeness, MatchingRequest
from src.contracts.reconciliation import Entry, ReconciliationRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_scripted import ScriptedExtractor
from src.workflows.matching import MatchingRunner
from src.workflows.reconciliation import ReconciliationRunner


async def main():
    observations = []
    for name in ("classic", "variant", "five-missing-tax"):
        req = ExtractionRequest.model_validate_json(
            Path("/app/examples/extraction/" + name + "-request.json").read_bytes()
        )
        extracted = await ExtractionRunner(ScriptedExtractor()).run(req)
        matching = MatchingRequest(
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
        matched = await MatchingRunner().run(matching)
        batch = ReconciliationRequest(
            organization_id=req.identity.organization_id,
            batch_id=req.identity.snapshot_id,
            snapshot_id=req.identity.snapshot_id,
            batch_context_version=req.identity.batch_context_version,
            registry_complete=True,
            entries=(Entry(matching_request=matching, matching_result=matched),),
        )
        result = await ReconciliationRunner().run(batch)
        assert not result.attempts and not result.production_eligible
        assert any(
            c.check_type == "line_arithmetic" and c.result == "pass"
            for c in result.checks
        )
        bad = matched.model_copy(update={"links": ()})
        try:
            await ReconciliationRunner().run(
                batch.model_copy(
                    update={
                        "entries": (
                            Entry(matching_request=matching, matching_result=bad),
                        )
                    }
                )
            )
        except ProcessingFailure:
            pass
        else:
            raise AssertionError("modified PDF matching accepted")
        observations.append(
            dict(
                document=name,
                checks=len(result.checks),
                provider_calls=0,
                tampering_rejected=True,
            )
        )
    print(json.dumps(dict(reconciliation_linux_probe=observations)))


if __name__ == "__main__":
    asyncio.run(main())
