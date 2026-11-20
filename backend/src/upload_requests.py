"""Owner-created invitation metadata. No email, exchange or upload authority."""

import secrets
from datetime import datetime
from uuid import UUID, uuid4

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from src.accounts import digest
from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, identifier


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    batch_id: UUID
    client_name: str = Field(strict=True, min_length=1, max_length=200)
    destination_email: str = Field(strict=True, min_length=1, max_length=254)

    @field_validator("client_name")
    @classmethod
    def name(cls, value):
        if not value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("invalid_client_name")
        return value.strip()

    @field_validator("destination_email")
    @classmethod
    def email(cls, value):
        try:
            return validate_email(
                value, check_deliverability=False, test_environment=True
            ).normalized
        except EmailNotValidError:
            raise ValueError("invalid_destination_email") from None


class Invitation(BaseModel):
    id: UUID
    organization_id: UUID
    batch_id: UUID
    client_id: UUID
    created_by: UUID
    client_name: str
    destination_email: str
    created_at: datetime
    expires_at: datetime
    status: str = Field(pattern="^(active|expired|revoked|submitted)$")


class Created(Invitation):
    invitation_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)


class Page(BaseModel):
    items: list[Invitation] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)


def require_owner(p):
    # The general business guard also admits reviewers/viewers for other routes.
    if p.role != "owner":
        raise AccessDenied(403, "forbidden")


PROJECTION = """SELECT r.id,r.organization_id,r.batch_id,r.client_id,r.created_by,
cl.name AS client_name,r.destination_email,r.created_at,r.expires_at,
CASE WHEN r.submitted_at IS NOT NULL THEN 'submitted'
 WHEN r.revoked_at IS NOT NULL THEN 'revoked'
 WHEN r.expires_at<=statement_timestamp() THEN 'expired' ELSE 'active' END AS status
FROM app.upload_requests r JOIN app.clients cl
 ON cl.organization_id=r.organization_id AND cl.id=r.client_id
WHERE r.organization_id=:org AND r.created_by=:uid"""


def inspect(c, p, request_id):
    require_owner(p)
    row = (
        c.execute(
            text(PROJECTION + " AND r.id=:rid"),
            dict(org=p.organization_id, uid=p.user_id, rid=identifier(request_id)),
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AccessDenied(404, "not_found")
    return Invitation.model_validate(dict(row)).model_dump(mode="json")


def create(c, p, command, correlation_id):
    require_owner(p)
    token, request_id = secrets.token_urlsafe(32), uuid4()
    value = c.scalar(
        text(
            "SELECT app.create_owner_upload_request("
            ":rid,:cid,:bid,:name,:email,:digest,:correlation)"
        ),
        dict(
            rid=request_id,
            cid=uuid4(),
            bid=command.batch_id,
            name=command.client_name,
            email=command.destination_email,
            digest=digest(token),
            correlation=correlation_id,
        ),
    )
    if value and value.get("error"):
        code = value["error"]
        raise AccessDenied(
            {"forbidden": 403, "not_found": 404, "batch_closed": 409}.get(code, 422),
            code,
        )
    result = inspect(c, p, request_id)
    return Created.model_validate({**result, "invitation_token": token}).model_dump(
        mode="json"
    )


def boundary(request, p):
    q = dict(request.query_params)
    try:
        if len(request.query_params.multi_items()) != len(q):
            raise ValueError()
        if set(q) - {"limit", "cursor", "batch_id"}:
            raise ValueError()
        raw = q.get("limit", "25")
        if not raw.isascii() or not raw.isdecimal() or not 1 <= int(raw) <= 100:
            raise ValueError()
        bid = str(UUID(q["batch_id"])) if "batch_id" in q else None
        binding = ["upload-requests-v1", str(p.organization_id), str(p.user_id), bid]
        token = q.get("cursor")
        if token is not None and (not token or len(token) > 4096):
            raise ValueError()
        last = cursor(token, binding)
        if last is not None:
            if len(last) != 2 or any(not isinstance(value, str) for value in last):
                raise ValueError()
            at, rid = datetime.fromisoformat(last[0]), UUID(last[1])
            if at.tzinfo is None:
                raise ValueError()
            last = at, rid
        return int(raw), bid, binding, last
    except (ValueError, TypeError, KeyError, AttributeError, AccessDenied):
        raise AccessDenied(422, "invalid_intake") from None


def collect(c, p, request):
    require_owner(p)
    limit, bid, binding, last = boundary(request, p)
    params = dict(org=p.organization_id, uid=p.user_id, limit=limit + 1)
    sql = PROJECTION
    if bid:
        sql += " AND r.batch_id=:bid"
        params["bid"] = UUID(bid)
    if last:
        sql += " AND (r.created_at,r.id)<(:at,:rid)"
        params.update(at=last[0], rid=last[1])
    rows = [
        dict(r)
        for r in c.execute(
            text(sql + " ORDER BY r.created_at DESC,r.id DESC LIMIT :limit"), params
        ).mappings()
    ]
    more = len(rows) > limit
    rows = rows[:limit]
    token = (
        encode(
            [
                1,
                binding,
                None,
                [rows[-1]["created_at"].isoformat(), str(rows[-1]["id"])],
            ]
        )
        if more
        else None
    )
    return Page(items=rows, next_cursor=token).model_dump(mode="json")
