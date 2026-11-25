"""Organization-scoped owner decisions and version-bound inspection."""

from uuid import UUID

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_corrections import checked, owner
from src.case_inspection import cursor, encode, get_case, query


def after_id(after):
    try:
        if (
            len(after) != 1
            or not isinstance(after[0], str)
            or str(UUID(after[0])) != after[0]
        ):
            raise ValueError()
        return after[0]
    except (ValueError, TypeError, AttributeError):
        raise AccessDenied(422, "invalid_case_query") from None


def apply(c, p, case, command):
    owner(p)
    return checked(
        c.scalar(
            text(
                "SELECT app.publish_owner_decision(:org,:case,CAST(:cmd AS jsonb),:fp)"
            ),
            dict(
                org=p.organization_id,
                case=case,
                cmd=command.canonical(),
                fp=command.fingerprint(),
            ),
        )
    )


def context(request, c, p, case):
    owner(p)
    value = checked(
        c.scalar(
            text("SELECT app.owner_decision_context(:org,:case)"),
            dict(org=p.organization_id, case=case),
        )
    )
    limit, q = query(request)
    binding = [str(p.organization_id), str(case), "decision-context"]
    identity = [value["case_version"], str(value["accepted_result_id"])]
    after = cursor(q.get("cursor"), binding, identity)
    items = sorted(value["items"], key=lambda x: x["issue_id"])
    if after:
        boundary = after_id(after)
        items = [i for i in items if i["issue_id"] > boundary]
    value.pop("can_close")
    value["items"] = items[:limit]
    value["next_cursor"] = (
        encode([1, binding, identity, [items[limit - 1]["issue_id"]]])
        if len(items) > limit
        else None
    )
    return value


def receipts(request, c, p, case, decision=None):
    row = get_case(c, p, case)
    sql = (
        "SELECT d.id AS decision_id,d.actor_id,d.kind,d.created_at,"
        "d.expected_version,r.receipt "
        "FROM app.case_decisions d LEFT JOIN app.decision_receipts r "
        "ON r.organization_id=d.organization_id AND r.case_id=d.case_id "
        "AND r.decision_id=d.id "
        "WHERE d.organization_id=:org AND d.case_id=:case"
    )

    def record(value):
        return value["receipt"] or dict(
            decision_id=str(value["decision_id"]),
            case_id=str(case),
            actor_id=str(value["actor_id"]),
            kind=value["kind"],
            created_at=value["created_at"].isoformat(),
            expected_case_version=str(value["expected_version"]),
            receipt_available=False,
            rationale_url=f"/api/v1/organizations/{p.organization_id}/cases/{case}/values/decisions/{value['decision_id']}",
        )

    if decision:
        value = (
            c.execute(
                text(sql + " AND d.id=:decision"),
                dict(org=p.organization_id, case=case, decision=decision),
            )
            .mappings()
            .first()
        )
        if value is None:
            raise AccessDenied(404, "not_found")
        return record(value)
    limit, q = query(request)
    binding = [str(p.organization_id), str(case), "decision-receipts"]
    identity = [str(row["version"])]
    after = cursor(q.get("cursor"), binding, identity)
    params = dict(org=p.organization_id, case=case, limit=limit + 1)
    if after:
        sql += " AND d.id>CAST(:after AS uuid)"
        params["after"] = after_id(after)
    rows = list(c.execute(text(sql + " ORDER BY d.id LIMIT :limit"), params).mappings())
    return dict(
        items=[record(r) for r in rows[:limit]],
        next_cursor=encode(
            [1, binding, identity, [str(rows[limit - 1]["decision_id"])]]
        )
        if len(rows) > limit
        else None,
    )
