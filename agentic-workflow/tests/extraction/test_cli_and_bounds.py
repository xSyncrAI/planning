import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_pdf import parse_pdf
from tests.extraction.helpers import request, uid

SERVICE = Path(__file__).resolve().parents[2]


def invoke(raw):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("OPENAI", "SYNCRAI", "LANGCHAIN", "LANGSMITH"))
    }
    return subprocess.run(
        [sys.executable, "-m", "src.extraction_worker"],
        input=raw,
        capture_output=True,
        cwd=SERVICE,
        env=env,
        check=False,
    )


def test_cli_valid_and_sanitized_failure():
    valid = invoke(request().model_dump_json().encode())
    assert valid.returncode == 0 and not valid.stderr
    assert json.loads(valid.stdout)["production_eligible"] is False
    bad = invoke(b'{"secret":"never-echo-this"}')
    assert bad.returncode == 2 and not bad.stdout
    assert b"never-echo" not in bad.stderr and b"Traceback" not in bad.stderr
    data = request().model_dump(mode="json")
    data["documents"][0]["content"] = "altered-evidence-secret"
    bad = invoke(json.dumps(data).encode())
    assert bad.returncode == 1 and not bad.stdout
    assert b"altered-evidence" not in bad.stderr and b"Traceback" not in bad.stderr


@pytest.mark.parametrize(
    "shape", ["multipage", "rotated", "image", "no-text", "unknown"]
)
def test_unsupported_shapes(shape):
    out = io.BytesIO()
    c = canvas.Canvas(out)
    if shape == "rotated":
        c.setPageRotation(90)
    if shape == "image":
        c.drawImage(ImageReader(Image.new("RGB", (2, 2), "white")), 50, 50)
    if shape != "no-text":
        c.drawString(50, 700, "Unknown invoice")
    c.showPage()
    if shape == "multipage":
        c.drawString(50, 700, "Second invoice")
        c.showPage()
    c.save()
    with pytest.raises(ValueError, match="unsupported_layout"):
        parse_pdf(out.getvalue())


def test_deadline_before_final_result_and_correlation_tampering():
    class Expired(Budget):
        def __init__(self):
            super().__init__()
            self.deadline = self.clock() - 1

    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        ExtractionRunner(budget_factory=Expired)(request())

    # Correlation cannot be replaced by a result returned from another run.
    class Corrupt(ExtractionRunner):
        async def validate_result(self, state):
            r = await super().validate_result(state)
            r["result"] = r["result"].model_copy(
                update={
                    "identity": r["result"].identity.model_copy(
                        update={"request_id": uid("wrong")}
                    )
                }
            )
            return r

    with pytest.raises(ProcessingFailure):
        Corrupt()(request())
