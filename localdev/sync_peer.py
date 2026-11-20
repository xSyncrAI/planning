"""039 disposable contract peer. Never wired into ordinary/demo configuration."""

import hmac
import json
import time
from pathlib import Path
from uuid import UUID, uuid5

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from src.contracts.business_transport import Submission, canonical, fingerprint

app = FastAPI()
STATE = Path("/tmp/sync-peer-state.json")
SECRET = Path("/run/secrets/workflow_service")


def authorized(request):
    return hmac.compare_digest(
        request.headers.get("Authorization", ""), "Bearer " + SECRET.read_text().strip()
    )


def status(entry):
    envelope = entry["envelope"]
    req = envelope["request"]
    age = time.time() - entry["created"]
    invoice = req["case_input"]["header"]["invoice_number"]
    value = dict(
        transport_version="durable-business-v1",
        request_id=req["request_id"],
        job_id=str(uuid5(UUID(req["request_id"]), "039-contract-peer")),
        organization_id=req["organization_id"],
        case_id=req["case_id"],
        envelope_fingerprint=fingerprint(envelope),
        state="running",
        result=None,
        terminal_error=None,
    )
    if age < 25:
        return value
    if invoice == "INV-2":
        return {
            **value,
            "state": "failed",
            "terminal_error": "fixture_processing_failure",
        }
    result = {
        k: req[k]
        for k in (
            "request_id",
            "organization_id",
            "case_id",
            "batch_id",
            "case_revision_id",
            "input_revision",
            "expected_case_version",
            "snapshot_id",
            "context_generation",
            "configuration",
        )
    }
    result.update(
        transport_version="durable-business-v1",
        graph_version="business-pipeline-v1",
        request_fingerprint=envelope["request_fingerprint"],
        envelope_fingerprint=fingerprint(envelope),
        checks=[],
        provenance=[],
        explanations=[],
        model_version=None,
        prompt_version=None,
        production_eligible=False,
    )
    if invoice == "INV-3":
        result["case_id"] = "00000000-0000-4000-8000-000000000099"
    return {**value, "state": "completed", "result": result}


@app.get("/health/live")
async def health():
    return {"status": "ok", "fixture": True}


@app.post("/internal/v1/business-runs")
async def submit(request: Request):
    if not authorized(request):
        return JSONResponse(
            status_code=401, content={"error": {"code": "service_unauthorized"}}
        )
    envelope = Submission.model_validate_json(await request.body()).model_dump(
        mode="json"
    )
    key = envelope["request"]["request_id"]
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if key in state:
        if state[key]["envelope"] != envelope:
            return JSONResponse(
                status_code=409, content={"error": {"code": "idempotency_conflict"}}
            )
        return JSONResponse(status_code=202, content=status(state[key]))
    state[key] = {"created": time.time(), "envelope": envelope}
    tmp = STATE.with_suffix(".new")
    tmp.write_text(canonical(state))
    tmp.replace(STATE)
    # Acceptance persisted; make the first response uncertain to the application.
    return JSONResponse(
        status_code=503, content={"error": {"code": "fixture_lost_acceptance"}}
    )


@app.get("/internal/v1/business-runs/{request_id}")
async def get_status(request_id: str, request: Request):
    if not authorized(request):
        return JSONResponse(
            status_code=401, content={"error": {"code": "service_unauthorized"}}
        )
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if request_id not in state:
        return JSONResponse(
            status_code=404, content={"error": {"code": "run_not_found"}}
        )
    return status(state[request_id])
