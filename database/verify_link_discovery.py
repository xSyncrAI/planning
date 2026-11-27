"""058 link discovery on the existing exclusively owned 037 database fixtures."""

# SQL clauses remain intact for review.
# ruff: noqa: E501
from urllib.parse import urlencode
from uuid import uuid4

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_cases import fixtures
from database.verify_corrections import run
from database.verify_validation import seed


def exercise(cluster, client, base, f, targets, states, fingerprint):
    before = (states(), fingerprint())
    token = None
    for relation, expected in targets.items():
        params = dict(relation=relation, limit=1)
        if relation in {"po_line", "receipt"}:
            params["line_id"] = str(f["line"])
        response = client.get(base + "/link-targets", params=params)
        assert response.status_code == 200, response.text
        page = response.json()
        if relation == "supplier":
            token = page["next_url"]
            assert token, page
        items = list(page["items"])
        while page["next_url"]:
            response = client.get(page["next_url"])
            assert response.status_code == 200, response.text
            page = response.json()
            items.extend(page["items"])
        assert str(expected) in {x["id"] for x in items}, (relation, items)
        assert len({x["id"] for x in items}) == len(items)
        selected = next(x for x in items if x["id"] == str(expected))
        if relation == "supplier":
            assert (
                not selected["can_confirm"]
                and selected["blocked_reason"] == "ambiguous_reference"
            ), selected
        elif relation in {"po_line", "receipt"}:
            assert (
                not selected["can_confirm"]
                and selected["blocked_reason"] == "incompatible_reference"
            ), selected
        elif relation in {"po", "email"}:
            assert selected["can_confirm"], selected
        if relation == "po_line":
            assert all(not x["can_confirm"] for x in items), items
        for target in items:
            citation_params = dict(limit=1)
            if "line_id" in params:
                citation_params["line_id"] = params["line_id"]
            r = client.get(
                base + f"/link-targets/{relation}/{target['id']}/citations",
                params=citation_params,
            )
            assert r.status_code == 200, r.text
            citations = r.json()
            assert citations["items"]
            assert all(
                x["document_id"] == target["document_id"] for x in citations["items"]
            )
            if citations["next_url"]:
                assert client.get(citations["next_url"]).status_code == 200
        literal = client.get(base + "/link-targets", params=params | {"q": "%_literal"})
        assert literal.status_code == 200 and literal.json()["items"] == []
    assert (states(), fingerprint()) == before, "Discovery performed a business write"
    assert (
        client.get(base + "/link-targets?relation=po&relation=supplier").status_code
        == 422
    )
    assert (
        client.get(
            base
            + "/link-targets?relation=po_line&"
            + urlencode({"line_id": str(uuid4())})
        ).status_code
        == 404
    )
    assert client.get(
        base + "/link-targets/po/" + str(uuid4()) + "/citations"
    ).status_code in (404, 422)
    assert (
        client.get(token.replace("relation=supplier", "relation=po")).status_code == 422
    )

    def finish():
        assert client.get(token).status_code == 409, "Old context cursor accepted"
        for relation in ("po", "po_line", "receipt", "email"):
            params = dict(relation=relation)
            if relation in {"po_line", "receipt"}:
                params["line_id"] = str(f["line"])
            r = client.get(base + "/link-targets", params=params)
            assert r.status_code == 200, r.text
            item = next(
                x for x in r.json()["items"] if x["id"] == str(targets[relation])
            )
            assert item["can_confirm"] and item["state"] == "confirmed", item
        with cluster.admin() as c:
            user = c.execute(
                "SELECT actor_id FROM app.case_correction_commands WHERE case_id=%s LIMIT 1",
                (f["case"],),
            ).fetchone()[0]
            org = c.execute(
                "SELECT organization_id FROM app.cases WHERE id=%s", (f["case"],)
            ).fetchone()[0]
            c.execute(
                "UPDATE app.memberships SET role='viewer' WHERE user_id=%s AND organization_id=%s",
                (user, org),
            )
        try:
            assert client.get(base + "/link-targets?relation=po").status_code == 403
            assert client.get(base).status_code == 200
        finally:
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role='owner' WHERE user_id=%s AND organization_id=%s",
                    (user, org),
                )
        print(
            "PASS 058 discovery: five typed relations, citations, bounded paging, literal search, policy parity, version/role fences and no GET effects",
            flush=True,
        )

    return finish


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        foreign_org, foreign_doc = seed(cluster)
        fixtures(cluster, foreign_org, foreign_doc, 1)
        run(cluster, discovery_probe=exercise)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
