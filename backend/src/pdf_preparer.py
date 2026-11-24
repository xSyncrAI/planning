"""Recoverable, credential-free PDF preparation alongside CSV/EML normalization."""

import asyncio
import errno
import sys

from src.contracts.business_transport import canonical
from src.evidence_normalization import SIGNATURE, Normalizer
from src.intake_storage import admitted_reader, validation_snapshot, verify_bytes
from src.pdf_preparation import CHILD, prepare
from src.structured_evidence import AdapterFailure


class PdfPreparer(Normalizer):
    claim_function = "app.claim_pdf_preparation"
    renew_function = "app.renew_pdf_preparation"
    fail_function = "app.fail_pdf_preparation"

    def dependencies(self):
        try:
            if sys.platform != "linux" or not CHILD.is_file():
                return "dependency_unavailable"
            found = self.call(
                "SELECT to_regprocedure('app.claim_pdf_preparation()') IS NOT NULL"
            )
            return "ready" if found else "dependency_unavailable"
        except Exception:
            return "dependency_unavailable"

    async def start(self):
        # Independent queue: deferred normalization is never relabeled success.
        self.tasks = [asyncio.create_task(self.slot())]

    def work(self, params):
        descriptor = self.call(
            "SELECT app.pdf_preparation_descriptor(" + SIGNATURE + ")", **params
        )
        if descriptor is None:
            return None
        try:
            with admitted_reader(
                self.settings.intake_quarantine_root,
                descriptor["storage_key"],
                descriptor["byte_count"],
                descriptor["content_hash"],
            ) as stream:
                with validation_snapshot(
                    stream, descriptor["byte_count"], descriptor["content_hash"]
                ) as sealed:
                    value, digest = prepare(sealed)
                    verify_bytes(
                        stream, descriptor["byte_count"], descriptor["content_hash"]
                    )
                    if not self.stopping.is_set():
                        self.call(
                            "SELECT app.publish_pdf_preparation("
                            + SIGNATURE
                            + ",CAST(:payload AS jsonb),:fingerprint)",
                            **params,
                            payload=canonical(value),
                            fingerprint=digest,
                        )
            return None
        except AdapterFailure as exc:
            return exc.reason
        except (FileNotFoundError, ValueError):
            return "storage_integrity"
        except OSError as exc:
            return (
                "storage_integrity"
                if exc.errno in {errno.ELOOP, errno.ENOTDIR, errno.EINVAL}
                else "dependency_unavailable"
            )
