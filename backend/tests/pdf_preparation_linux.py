"""Run in the built application image with synthetic read-only fixture mounts."""

import hashlib
import json
import tempfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from src.contracts.business_transport import canonical, fingerprint
from src.intake_storage import AttemptFiles
from src.pdf_preparation import CHILD, prepare
from src.pdf_preparer import PdfPreparer
from src.structured_evidence import AdapterFailure


def main():
    assert str(CHILD) == "/opt/syncrai-pdf/src/extraction_child.py"
    expected = json.loads(Path("/fixtures/preparations.json").read_text())
    for name in ("classic", "variant", "five-missing-tax"):
        with Path(f"/fixtures/{name}.pdf").open("rb") as source:
            value, digest = prepare(source)
        assert canonical(value) == canonical(expected[name])
        assert digest == fingerprint(expected[name])
    for name in ("image-only", "unsupported"):
        path = Path(f"/fixtures/{name}.pdf")
        if path.exists():
            with path.open("rb") as source:
                try:
                    prepare(source)
                except AdapterFailure as exc:
                    assert exc.reason == "unsupported_layout"
                else:
                    raise AssertionError("unsupported layout was accepted")
    with tempfile.TemporaryDirectory() as root:
        data = Path("/fixtures/classic.pdf").read_bytes()
        attempt = str(uuid4())
        with closing(AttemptFiles(root, attempt)) as files:
            files.start("invoice.pdf", "application/pdf")
            files.write(data)
            files.end()
            item = files.files[0]
        descriptor = dict(
            storage_key=f"owner-intake/v1/{attempt}/{item['id']}",
            byte_count=len(data),
            content_hash=hashlib.sha256(data).hexdigest(),
            profile="pdf",
        )
        worker = PdfPreparer(None, SimpleNamespace(intake_quarantine_root=root))
        published = []

        def call(sql, **values):
            if "descriptor" in sql:
                return descriptor
            assert "publish_pdf_preparation" in sql
            published.append(values)
            return True

        worker.call = call
        assert worker.work({}) is None
        assert len(published) == 1
        assert json.loads(published[0]["payload"]) == expected["classic"]
        assert published[0]["fingerprint"] == fingerprint(expected["classic"])
    print("PASS application Linux preparation matches all three workflow fixtures")
    print(
        "PASS recoverable service reads sealed admitted bytes "
        "and publishes exact structure"
    )


if __name__ == "__main__":
    main()
