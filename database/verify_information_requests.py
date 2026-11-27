"""Information-request status across correction and rerun, on disposable PostgreSQL.

Drives authenticated owner HTTP and the real deterministic 046–049 workflow
worker over synthetic CSV evidence: request information, rerun unchanged
input, correct the invoice, rerun, request again after a correction, and rerun
to clearance. Queue rows, status filters, the review cohort and batch summaries
must agree at every step, and every request stays readable in history.
"""

# Fixture SQL is kept intact for review.
# ruff: noqa: E501
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_analysis_requests import run
from database.verify_business_pipeline import probe
from database.verify_decisions import business_fixture, rerun

STATUSES = (
    "pending",
    "stale",
    "awaiting_review",
    "awaiting_information",
    "auto_cleared",
    "human_resolved",
    "rejected",
)
REVIEW = {"awaiting_review", "awaiting_information"}
PRICE_CHECKS = {"unit_price_vs_po", "price", "price_mismatch"}


def shape(count):
    """Each invoice has its own PO and full receipt; only the price differs.

    Invoices differ in number, quantity and amount so the peer cannot form a
    duplicate candidate or share cumulative PO-line demand with the subject.
    """
    invoices, pos, receipts = [], [], []
    for i in range(count):
        n, quantity = i + 1, i + 2
        invoices.append(
            dict(
                source_invoice_record_id=f"record-{n}",
                invoice_number=f"INV-REQ-{n}",
                supplier_id="SUP-1",
                supplier_name="Synthetic",
                remit_to_address="Synthetic street",
                po_number=f"PO-{n}",
                invoice_date="2026-11-24",
                currency="USD",
                tax="0.00",
                shipping="0.00",
                discount="0.00",
                invoice_total=f"{quantity * 21}.00",
                line_number="1",
                po_line_number="1",
                item_code="ITEM-1",
                quantity=str(quantity),
                unit="EA",
                unit_price="21.00",
                line_amount=f"{quantity * 21}.00",
            )
        )
        pos.append(
            dict(
                po_number=f"PO-{n}",
                supplier_id="SUP-1",
                po_date="2026-11-20",
                currency="USD",
                po_line_number="1",
                item_code="ITEM-1",
                description="Synthetic item",
                ordered_quantity="10",
                unit="EA",
                unit_price="20.00",
            )
        )
        receipts.append(
            dict(
                receipt_id=f"R-{n}",
                receipt_line_id="1",
                receipt_date="2026-11-23",
                supplier_id="SUP-1",
                po_number=f"PO-{n}",
                po_line_number="1",
                item_code="ITEM-1",
                received_quantity=str(quantity),
                unit="EA",
            )
        )
    supplier = dict(
        supplier_id="SUP-1",
        supplier_name="Synthetic",
        email_domain="example.test",
        remit_to_address="Synthetic street",
    )
    return dict(invoice=invoices, supplier=[supplier], po=pos, receipt=receipts)


def scenario(cluster, client, principal, **kwargs):
    from database.verify_summary import connected_summary

    org, case, batch = principal.organization_id, kwargs["case"], kwargs["batch"]
    cases = f"/api/v1/organizations/{org}/cases"
    base = f"{cases}/{case}"
    client.headers.update(
        {
            "Origin": client.app.state.settings.account_trusted_origins[0],
            "X-CSRF-Token": client.cookies.get("xs_owner_local"),
        }
    )
    observed = []
    requests = []

    def ids(**params):
        page = client.get(cases, params=dict(batch_id=batch, limit=100, **params))
        assert page.status_code == 200, page.text
        assert page.json()["next_cursor"] is None
        return page.json(), {x["id"] for x in page.json()["items"]}

    def failing(detail):
        return sorted(
            {
                x["check_type"]
                for x in detail["checks"]["items"]
                if x["result"] != "pass"
            }
        )

    def observe(step, expected):
        detail = client.get(base)
        assert detail.status_code == 200, detail.text
        detail = detail.json()
        actual = detail["status"]
        # Row, single-status filters, the combined cohort and summary agree
        # whichever status the shared projection produces.
        listing, _ = ids()
        assert (
            next(x for x in listing["items"] if x["id"] == str(case))["status"]
            == actual
        )
        for status in STATUSES:
            _, members = ids(status=status)
            assert (str(case) in members) == (status == actual), (step, status, actual)
        cohort, members = ids(cohort="review_required")
        assert (str(case) in members) == (actual in REVIEW), (step, actual)
        summary = client.get(f"/api/v1/organizations/{org}/batches/{batch}/summary")
        assert summary.status_code == 200, summary.text
        outcomes = summary.json()["cases"]["outcomes"]
        review = int(outcomes["awaiting_review"]) + int(
            outcomes["awaiting_information"]
        )
        assert int(cohort["total_count"]) == review, (step, cohort, outcomes)
        assert int(summary.json()["review_required"]["count"]) == review
        connected_summary(client, org, batch)
        observed.append((step, expected, actual))
        print(
            f"OBSERVE {step}: expected={expected} actual={actual} "
            f"revision={detail['input_revision']} failing={failing(detail)} "
            f"awaiting_information={outcomes['awaiting_information']} "
            f"awaiting_review={outcomes['awaiting_review']} review_required={review}",
            flush=True,
        )
        return detail

    def context():
        ctx = client.get(base + "/decision-context")
        assert ctx.status_code == 200, ctx.text
        assert ctx.json()["next_cursor"] is None
        return ctx.json()

    def request_more(rationale, scopes=()):
        ctx = context()
        command = dict(
            kind="request_more",
            expected_case_version=ctx["case_version"],
            idempotency_key=str(uuid4()),
            rationale=rationale,
            authority_basis="Owner synthetic review",
            scopes=list(scopes),
            provenance_ids=[],
        )
        r = client.post(base + "/decisions", json=command)
        assert r.status_code == 200, r.text
        requests.append((r.json()["decision_id"], rationale))
        return r.json()

    def correct(key, **values):
        detail = client.get(base).json()
        line = detail["lines"]["items"][0]["line_id"]
        fields = []
        for name, value in values.items():
            params = {"field": name}
            if name != "invoice_total":
                params["line_id"] = line
            sources = client.get(base + "/correction-sources", params=params)
            assert sources.status_code == 200 and sources.json()["items"], sources.text
            fields.append(
                dict(
                    line_id=params.get("line_id"),
                    field=name,
                    replacement_raw=value,
                    citation_ids=[sources.json()["items"][0]["id"]],
                )
            )
        saved = client.post(
            base + "/corrections",
            json=dict(
                expected_case_version=detail["version"],
                idempotency_key=key,
                rationale="Synthetic corrected invoice values from the supplier.",
                fields=fields,
                links=[],
            ),
        )
        assert saved.status_code == 200 and saved.json()["changed"], saved.text

    def invoice(quantity, price="20.00"):
        amount = str(Decimal(quantity) * Decimal(price))
        return dict(
            quantity=str(quantity),
            unit_price=price,
            line_amount=amount,
            invoice_total=amount,
        )

    start = observe("initial accepted result", "awaiting_review")
    assert set(failing(start)) & PRICE_CHECKS, failing(start)
    quantity = int(Decimal(start["lines"]["items"][0]["quantity"]))

    # 1. A new case-wide request on a current case waits.
    request_more("Please confirm the agreed unit price with the supplier.")
    observe("request on current case", "awaiting_information")

    # 2. An unchanged-input rerun keeps the request that still applies.
    rerun(cluster, client, principal, **kwargs)
    detail = observe("unchanged-input rerun", "awaiting_information")
    assert detail["input_revision"] == start["input_revision"]

    # 3. A material correction without a newly accepted result is stale.
    #    The price now matches the PO, but the corrected quantity exceeds the
    #    received quantity.
    correct("price-and-quantity-" + str(uuid4()), **invoice(quantity + 1))
    observe("corrected, not rerun", "stale")

    # 4. Price-to-receipt: the earlier price request no longer drives status.
    rerun(cluster, client, principal, **kwargs)
    detail = observe("rerun after correction (price to receipt)", "awaiting_review")
    assert not set(failing(detail)) & PRICE_CHECKS, failing(detail)
    assert failing(detail), "receipt shortage expected"

    # 5. A request explicitly recorded after a correction, while the case is
    #    stale, targets a current issue from the decision context. It belongs
    #    to the corrected revision and is not an "old" request.
    correct("more-quantity-" + str(uuid4()), **invoice(quantity + 2))
    observe("corrected again, not rerun", "stale")
    ctx = context()
    assert ctx["analysis_freshness"] == "stale" and ctx["can_request_more"], ctx
    target = next(x for x in ctx["items"] if x["check_type"] not in PRICE_CHECKS)
    receipt = request_more(
        "Please send the delivery note for the remaining units.",
        [dict(issue_id=target["issue_id"], observation_id=target["observation_id"])],
    )
    assert receipt["committed_state"]["analysis_freshness"] == "stale", receipt
    observe("request recorded while stale after correction", "stale")
    rerun(cluster, client, principal, **kwargs)
    observe("rerun after request recorded post-correction", "awaiting_information")

    # 6. DATABASE FIXTURE, not the API: a targeted request applies only while a
    #    targeted stable issue is still observed in the accepted result. With
    #    this synthetic data the API cannot target an issue that the current
    #    or stale decision context no longer offers, so admin-inserted decision
    #    rows reproduce a request whose only target (the earlier price issue)
    #    is absent from the accepted result.
    with cluster.admin() as c:
        price_issue = c.execute(
            "SELECT o.issue_id,o.id FROM app.issue_observations o JOIN app.check_results ck ON ck.id=o.check_result_id WHERE o.case_id=%s AND ck.check_type='unit_price_vs_po' ORDER BY o.id LIMIT 1",
            (case,),
        ).fetchone()
        assert price_issue
        assert not c.execute(
            "SELECT 1 FROM app.issue_observations o JOIN app.check_results ck ON ck.id=o.check_result_id JOIN app.cases cs ON cs.id=o.case_id WHERE o.case_id=%s AND o.issue_id=%s AND ck.result_id=cs.accepted_result_id",
            (case, price_issue[0]),
        ).fetchone()
        decision = uuid4()
        c.execute(
            "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) SELECT %s,organization_id,id,%s,'request_more','owner review','Synthetic request about the earlier price issue',version,%s,repeat('b',64) FROM app.cases WHERE id=%s",
            (decision, principal.user_id, str(uuid4()), case),
        )
        c.execute(
            "INSERT INTO app.decision_request_targets VALUES(%s,%s,%s,%s,%s)",
            (org, case, decision, *price_issue),
        )
        c.execute("UPDATE app.cases SET version=version+1 WHERE id=%s", (case,))
    observe(
        "[database fixture] targeted request whose issue is absent", "awaiting_review"
    )
    ctx = context()
    target = next(x for x in ctx["items"] if x["check_type"] not in PRICE_CHECKS)
    request_more(
        "Please confirm the received quantity on the delivery note.",
        [dict(issue_id=target["issue_id"], observation_id=target["observation_id"])],
    )
    observe("targeted request on current issue", "awaiting_information")

    # 7. Real API: a target that is still present but no longer needs action.
    #    Restore the price mismatch alongside the receipt shortage, resolve the
    #    price issue, then request information about that resolved issue. The
    #    issue stays observed (its check still fails) but an applicable
    #    resolution discharges it, so the request must not keep the case waiting.
    correct("price-again-" + str(uuid4()), **invoice(quantity + 2, "21.00"))
    observe("price mismatch restored, not rerun", "stale")
    rerun(cluster, client, principal, **kwargs)
    detail = observe("rerun with price and receipt blockers", "awaiting_review")
    assert set(failing(detail)) & PRICE_CHECKS and len(failing(detail)) > 1, failing(
        detail
    )
    ctx = context()
    price = next(x for x in ctx["items"] if x["check_type"] in PRICE_CHECKS)
    assert price["eligible"] and not price["resolved"], price
    resolved = client.post(
        base + "/decisions",
        json=dict(
            kind="resolve",
            expected_case_version=ctx["case_version"],
            idempotency_key=str(uuid4()),
            rationale="Supplier price variance accepted by the owner.",
            authority_basis="Owner synthetic review",
            scopes=[
                dict(issue_id=price["issue_id"], observation_id=price["observation_id"])
            ],
            provenance_ids=[],
        ),
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["committed_state"]["current_outcome"] == "awaiting_review"
    observe("price resolved, receipt still open", "awaiting_review")
    ctx = context()
    price = next(x for x in ctx["items"] if x["issue_id"] == price["issue_id"])
    assert price["resolved"] and not price["eligible"], price
    request_more(
        "Please confirm the agreed unit price in writing as well.",
        [dict(issue_id=price["issue_id"], observation_id=price["observation_id"])],
    )
    detail = observe("targeted request on present resolved issue", "awaiting_review")
    assert set(failing(detail)) & PRICE_CHECKS, "target must still be present"
    rerun(cluster, client, principal, **kwargs)
    detail = observe(
        "unchanged rerun, resolution reapplies to the present target", "awaiting_review"
    )
    assert set(failing(detail)) & PRICE_CHECKS, failing(detail)
    price = next(x for x in context()["items"] if x["issue_id"] == price["issue_id"])
    assert price["resolved"], price
    # Control: the same kind of request on the open receipt issue does wait.
    target = next(x for x in context()["items"] if x["check_type"] not in PRICE_CHECKS)
    request_more(
        "Please send the delivery note for the remaining units again.",
        [dict(issue_id=target["issue_id"], observation_id=target["observation_id"])],
    )
    observe("targeted request on open receipt issue", "awaiting_information")

    # 8. A rerun that clears the case shows its clearance, not the request.
    correct("clearing-" + str(uuid4()), **invoice(quantity))
    observe("corrected to receipt, not rerun", "stale")
    rerun(cluster, client, principal, **kwargs)
    detail = observe("rerun that clears", "auto_cleared")
    assert not failing(detail), failing(detail)

    # Every request and its rationale stays readable in history.
    history = client.get(base + "/history?limit=100")
    assert history.status_code == 200, history.text
    assert history.json()["next_cursor"] is None
    decided = {
        x["decision_id"]: x
        for x in history.json()["items"]
        if x["event_type"] == "reviewer_decision"
    }
    for decision_id, rationale in requests:
        item = decided[decision_id]
        assert item["decision_kind"] == "request_more", item
        text = client.get(item["rationale_url"])
        assert text.status_code == 200 and text.json()["text"] == rationale, text.text
        receipt = client.get(base + "/decisions/" + decision_id)
        assert receipt.status_code == 200 and receipt.json()["kind"] == "request_more"
        assert receipt.json()["rationale"] == rationale
    print(f"PASS history retains {len(requests)} information requests", flush=True)

    wrong = [x for x in observed if x[1] != x[2]]
    assert not wrong, wrong
    print(
        "PASS information-request status: current request, unchanged rerun, correction "
        "staleness, price-to-receipt rerun, post-correction request, absent-target fixture, "
        "present-but-resolved target, "
        "clearing rerun, queue/filter/cohort/summary parity and history",
        flush=True,
    )


def connected(cluster, client, principal, fixture, source_bytes):
    with patch("database.verify_business_pipeline.promotion_races", scenario):
        probe(
            cluster,
            client,
            principal,
            lambda count: business_fixture(
                cluster, principal, count, source_bytes, shape=shape
            ),
            source_bytes,
        )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster, sync_check=connected)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
