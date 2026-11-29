"""Restricted sync-capability adapter; every operation owns a short transaction."""

import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from src.account_config import load_database
from src.database import transaction
from src.normalization_database import make_normalization_engine
from src.sync_mapping import MappingFailure


class SyncStore:
    def __init__(self, path):
        self.settings = load_database(path, capability="sync")
        self.engine = make_normalization_engine(self.settings)

    def close(self):
        self.engine.dispose()

    def call(self, function, *, _csv=False, **params):
        # Fixed internal call sites; never accept a remote SQL identifier.
        allowed = {
            "sync_dispatch",
            "sync_observe",
            "sync_progress",
            "sync_claim",
            "sync_sources",
            "sync_freeze",
            "sync_renew",
            "sync_authorized",
            "sync_transition",
            "sync_import",
            "sync_heartbeat",
            "sync_ready",
            "pdf_capability_heartbeat",
            "csv_capability_heartbeat",
            "business_claim",
            "business_renew",
            "business_fail",
            "business_promote",
        }
        if function not in allowed:
            raise ValueError("Unsupported sync operation")
        arguments = ",".join(
            "CAST(:" + k + " AS jsonb)" if k == "payload" else ":" + k for k in params
        )
        if "payload" in params:
            params["payload"] = json.dumps(params["payload"], ensure_ascii=False)
        with transaction(self.engine, self.settings) as c:
            if _csv:
                c.connection.driver_connection.io_timeout = 30.0
            c.exec_driver_sql("SET LOCAL lock_timeout='5s'")
            c.exec_driver_sql(
                "SET LOCAL statement_timeout='25s'"
                if _csv
                else "SET LOCAL statement_timeout='10s'"
            )
            try:
                return c.scalar(
                    text("SELECT app." + function + "(" + arguments + ")"), params
                )
            except DBAPIError as exc:
                sqlstate = getattr(exc.orig, "sqlstate", None)
                if sqlstate == "54000":
                    raise MappingFailure("workflow_capacity_exceeded") from exc
                if sqlstate not in {"22023", "23505"}:
                    raise
                code = (
                    "evidence_unavailable"
                    if function in {"sync_sources", "sync_freeze", "sync_dispatch"}
                    else "workflow_integrity_conflict"
                )
                raise MappingFailure(code) from exc

    def claim(self):
        return self.call("sync_claim")

    def owned(self, function, job, **params):
        payload = params.get("payload") or {}
        csv = bool(job.get("_csv")) or (
            (job.get("envelope") or {}).get("transport_version")
            == "durable-csv-case-v1"
            or payload.get("transport_version") == "durable-csv-case-result-v1"
            or (payload.get("envelope") or {}).get("transport_version")
            == "durable-csv-case-v1"
        )
        return self.call(
            function,
            _csv=csv,
            request=job["request_id"],
            token=job["lease_token"],
            generation=job["generation"],
            **params,
        )


def secret(path):
    value = Path(path).read_text().strip()
    if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Invalid workflow service capability")
    return value
