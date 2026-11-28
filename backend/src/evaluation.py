"""Authorized immutable aggregate reads; no evaluator storage imports."""

import base64
import json
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import identifier
from src.evaluation_models import MAX_BYTES, Report, Strict, canonical


class Published(Strict):
    availability: str = Field(default="available", pattern="^available$")
    published_at: datetime
    report: Report


class Run(Strict):
    run_id: UUID
    dataset_version: str
    cohort: Literal["independent_heldout", "development", "compromised"]
    executed_at: datetime
    published_at: datetime


class Runs(Strict):
    organization_id: UUID
    items: list[Run] = Field(max_length=100)
    next_cursor: str | None
    default_run_id: UUID | None


def bounded(value):
    raw = value.model_dump_json().encode()
    if len(raw) > MAX_BYTES:
        raise AccessDenied(503, "dependency_unavailable")
    return value.model_dump(mode="json")


def prepare(c):
    c.exec_driver_sql("SET LOCAL statement_timeout='10s'")


def query(request, allowed):
    q = request.query_params
    if len(q.multi_items()) != len(q) or set(q) - allowed:
        raise AccessDenied(422, "invalid_summary_query")
    return q


def list_runs(request, c, p):
    q = query(request, {"limit", "cursor"})
    limit = q.get("limit", "25")
    if not limit.isascii() or not limit.isdecimal() or not 1 <= int(limit) <= 100:
        raise AccessDenied(422, "invalid_summary_query")
    args = dict(org=p.organization_id, limit=int(limit) + 1)
    cursor_clause = ""
    if "cursor" in q:
        try:
            token = q["cursor"]
            if not token or len(token) > 512:
                raise ValueError()
            cursor = json.loads(
                base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
            )
            if set(cursor) != {"org", "published", "run"} or cursor["org"] != str(
                p.organization_id
            ):
                raise ValueError()
            stamp = datetime.fromisoformat(cursor["published"])
            if stamp.tzinfo is None:
                raise ValueError()
            args.update(stamp=stamp, run=UUID(cursor["run"]))
            cursor_clause = " AND (published_at,run_id)<(:stamp,:run)"
        except (ValueError, TypeError, KeyError, UnicodeError):
            raise AccessDenied(422, "invalid_summary_query") from None
    prepare(c)
    rows = (
        c.execute(
            text(
                "SELECT run_id,dataset_version,cohort,executed_at,published_at "
                "FROM app.evaluation_reports WHERE organization_id=:org"
                + cursor_clause
                + " ORDER BY published_at DESC,run_id DESC LIMIT :limit"
            ),
            args,
        )
        .mappings()
        .all()
    )
    items = [Run(**r) for r in rows[: int(limit)]]
    cursor = None
    if len(rows) > int(limit):
        last = items[-1]
        cursor = (
            base64.urlsafe_b64encode(
                json.dumps(
                    dict(
                        org=str(p.organization_id),
                        published=last.published_at.isoformat(),
                        run=str(last.run_id),
                    ),
                    separators=(",", ":"),
                ).encode()
            )
            .decode()
            .rstrip("=")
        )
    return bounded(
        Runs(
            organization_id=p.organization_id,
            items=items,
            next_cursor=cursor,
            default_run_id=c.scalar(
                text(
                    "SELECT run_id FROM app.evaluation_reports "
                    "WHERE organization_id=:org "
                    "AND cohort='independent_heldout' "
                    "ORDER BY published_at DESC,run_id DESC LIMIT 1"
                ),
                dict(org=p.organization_id),
            ),
        )
    )


def get_run(request, c, p):
    query(request, set())
    run = identifier(request.path_params["run_id"])
    prepare(c)
    row = (
        c.execute(
            text(
                "SELECT report,published_at FROM app.evaluation_reports "
                "WHERE organization_id=:org AND run_id=:run"
            ),
            dict(org=p.organization_id, run=run),
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AccessDenied(404, "not_found")
    report = Report.model_validate(row["report"])
    if report.organization_id != p.organization_id or report.run_id != run:
        raise AccessDenied(503, "dependency_unavailable")
    canonical(report)
    return bounded(Published(published_at=row["published_at"], report=report))


def batch_report(c, p, batch):
    row = (
        c.execute(
            text(
                "SELECT r.report,r.published_at FROM app.evaluation_reports r "
                "JOIN app.evaluation_batch_slices s USING(organization_id,run_id) "
                "WHERE r.organization_id=:org AND s.batch_id=:batch "
                "AND r.cohort='independent_heldout' "
                "ORDER BY r.published_at DESC,r.run_id DESC LIMIT 1"
            ),
            dict(org=p.organization_id, batch=batch),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    report = Report.model_validate(row["report"])
    selected = next((s for s in report.batch_slices if s.batch_id == batch), None)
    if selected is None or report.organization_id != p.organization_id:
        raise AccessDenied(503, "dependency_unavailable")
    # Return only the declared batch slice, never the cohort or other batch data.
    data = report.model_dump(mode="json")
    data.update(aggregate=selected.aggregate.model_dump(mode="json"), batch_slices=[])
    return Published(
        published_at=row["published_at"], report=Report.model_validate(data)
    )
