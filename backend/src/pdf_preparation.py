"""Credential-free structural preparation using 046's canonical isolated child."""

import json
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v4 import PdfPreparation
from src.structured_evidence import AdapterFailure

PACKAGED_CHILD = Path("/opt/syncrai-pdf/src/extraction_child.py")
CHECKOUT_CHILD = (
    Path(__file__).resolve().parents[2] / "agentic-workflow/src/extraction_child.py"
)
CHILD = PACKAGED_CHILD if PACKAGED_CHILD.is_file() else CHECKOUT_CHILD
OUTPUT_LIMIT = 256 * 1024


def prepare(stream, timeout=15):
    """Return only a fully validated bounded structure, never business values.

    The caller owns validated-byte authorization and publication fencing. The
    child is the same source used by the workflow, copied explicitly at build
    time. It receives the stream on stdin and a scrubbed environment.
    """
    if sys.platform != "linux":
        raise AdapterFailure("pdf_preparation_unavailable")
    if not CHILD.is_file():
        raise AdapterFailure("pdf_preparation_unavailable")
    stream.seek(0)
    with tempfile.TemporaryFile() as output:
        child = subprocess.Popen(
            [sys.executable, "-I", str(CHILD)],
            stdin=stream,
            stdout=output,
            stderr=subprocess.DEVNULL,
            env={"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
            cwd="/",
            close_fds=True,
            start_new_session=True,
        )
        try:
            try:
                child.wait(timeout=max(0.001, min(15, timeout)))
            except subprocess.TimeoutExpired:
                raise AdapterFailure("pdf_preparation_resource_limit") from None
            output.seek(0)
            raw = output.read(OUTPUT_LIMIT + 1)
            if child.returncode or len(raw) > OUTPUT_LIMIT:
                raise AdapterFailure("pdf_preparation_resource_limit")
            try:
                value = json.loads(raw)
                if isinstance(value, dict) and "error" in value:
                    reason = (
                        "unsupported_layout"
                        if value["error"] == "unsupported_layout"
                        else "pdf_preparation_failed"
                    )
                    raise AdapterFailure(reason)
                model = PdfPreparation.model_validate_json(canonical(value))
            except (ValueError, TypeError):
                raise AdapterFailure("pdf_preparation_failed") from None
            return model.model_dump(mode="json"), fingerprint(model)
        finally:
            if child.poll() is None:
                import os

                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
