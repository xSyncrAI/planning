"""Bounded owner-authorized original evidence, verified before HTTP delivery."""

import asyncio
import hashlib
import threading
import time
import unicodedata
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import text
from starlette.responses import Response

from src.account_config import load_database
from src.authorization import AccessDenied, BusinessStore
from src.evidence_validation import POLICY, validated_reader
from src.intake_storage import FILE_LIMIT
from src.normalization_database import make_normalization_engine

PREPARATION_SECONDS = 30
DELIVERY_SECONDS = 60
PROFILES = {
    "pdf": "application/pdf",
    "csv": "text/csv",
    "txt": "text/plain",
    "eml": "text/plain",
}


def check_deadline(deadline):
    if time.monotonic() >= deadline:
        raise AccessDenied(503, "dependency_unavailable")


def descriptor(connection, principal, document_id):
    row = (
        connection.execute(
            text(
                "SELECT d.id,d.filename,d.storage_key,d.byte_count,"
                "d.content_hash,d.state,v.state AS validation_state,"
                "v.validated_hash,v.policy_version,v.detected_profile,"
                "op.state AS admission_state FROM app.documents d "
                "LEFT JOIN app.document_validations v "
                "ON v.organization_id=d.organization_id AND v.document_id=d.id "
                "LEFT JOIN app.intake_operations op "
                "ON op.organization_id=d.organization_id "
                "AND op.occurrence_id=d.occurrence_id "
                "WHERE d.organization_id=:org AND d.id=:id"
            ),
            dict(org=principal.organization_id, id=document_id),
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AccessDenied(404, "not_found")
    if (
        row["state"] not in {"validated", "finalized"}
        or row["admission_state"] != "admitted"
        or row["validation_state"] != "succeeded"
        or row["policy_version"] != POLICY
        or row["validated_hash"] != row["content_hash"]
        or row["detected_profile"] not in PROFILES
    ):
        raise AccessDenied(409, "evidence_unavailable")
    return row


def prepare(connection, principal, root, document_id, deadline):
    check_deadline(deadline)
    row = descriptor(connection, principal, document_id)
    if not 0 <= row["byte_count"] <= FILE_LIMIT:
        raise ValueError("Invalid evidence size")
    with validated_reader(connection, principal, root, document_id) as stream:
        data = bytearray()
        while True:
            check_deadline(deadline)
            chunk = stream.read(min(65536, row["byte_count"] + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > row["byte_count"]:
                raise ValueError("Evidence size changed")
        body = bytes(data)
        if (
            len(body) != row["byte_count"]
            or hashlib.sha256(body).hexdigest() != row["validated_hash"]
        ):
            raise ValueError("Evidence snapshot changed")
    check_deadline(deadline)
    return body, row


def disposition(filename, profile, document_id):
    name = str(filename).replace("\\", "/").split("/")[-1]
    name = "".join(c for c in name if not unicodedata.category(c).startswith("C"))
    name = name.rsplit(".", 1)[0].strip(" .")[:100]
    if not name:
        name = "document-" + str(document_id)
    name += "." + profile
    fallback = "".join(
        c if c.isascii() and (c.isalnum() or c in " ._-") else "_" for c in name
    )
    kind = "attachment" if profile == "csv" else "inline"
    return f"{kind}; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"


def content_response(body, row):
    profile = row["detected_profile"]
    headers = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Disposition": disposition(row["filename"], profile, row["id"]),
    }
    if profile in {"txt", "eml"}:
        headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return Response(body, media_type=PROFILES[profile], headers=headers)


class ContentStore(BusinessStore):
    def __init__(self, path):
        self.settings = load_database(path, capability="app")
        self.engine = make_normalization_engine(self.settings)


class ContentRuntime:
    def __init__(self, settings):
        self.settings = settings
        self.slots = threading.BoundedSemaphore(2)
        self.lock = threading.Lock()
        self.store = None

    def get_store(self):
        with self.lock:
            if self.store is None:
                self.store = ContentStore(self.settings.business_database_file)
            return self.store

    def close(self):
        if self.store is not None:
            self.store.close()


class ContentLease:
    def __init__(self, request):
        self.runtime = request.app.state.content
        self.deadline = time.monotonic() + PREPARATION_SECONDS
        self.owned = False

    def acquire(self):
        if not self.runtime.slots.acquire(blocking=False):
            raise AccessDenied(503, "dependency_unavailable")
        self.owned = True

    def release(self):
        if self.owned:
            self.owned = False
            self.runtime.slots.release()

    def run(self, secret, org, permission, proof, callback):
        check_deadline(self.deadline)
        return self.runtime.get_store().run(
            secret, org, permission, proof, callback, deadline=self.deadline
        )

    def response(self, response):
        return LeasedResponse(response, self)


class LeasedResponse(Response):
    def __init__(self, response, lease):
        self.body = response.body
        self.status_code = response.status_code
        self.raw_headers = response.raw_headers
        self.background = None
        self.lease = lease

    async def __call__(self, scope, receive, send):
        async def deliver():
            await send(
                {
                    "type": "http.response.start",
                    "status": self.status_code,
                    "headers": self.raw_headers,
                }
            )
            await send({"type": "http.response.body", "body": self.body})

        async def disconnected():
            while (await receive())["type"] != "http.disconnect":
                pass

        delivery = asyncio.create_task(deliver())
        disconnect = asyncio.create_task(disconnected())
        try:
            async with asyncio.timeout(DELIVERY_SECONDS):
                done, _ = await asyncio.wait(
                    {delivery, disconnect}, return_when=asyncio.FIRST_COMPLETED
                )
                if delivery in done:
                    await delivery
        finally:
            delivery.cancel()
            disconnect.cancel()
            try:
                await asyncio.gather(delivery, disconnect, return_exceptions=True)
            finally:
                self.body = b""
                self.lease.release()


def document_uuid(value):
    try:
        return UUID(value)
    except ValueError:
        raise AccessDenied(404, "not_found") from None
