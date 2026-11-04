"""Public scenario-type templates for the held-out cohort (design D1).

Each builder takes a seeded draw and returns a 017-schema catalogue fragment for one family. Values
(quantities, prices, price changes, receipt compositions, shortfalls, total discrepancies, dates)
come from the public ranges below under the private seed. Every expected result, code, issue, link
basis, participation class and outcome is written literally here from contract §10-§13, mirroring
the reviewed development scenario of the same type. Arithmetic only fills value relations
(compared values and metrics); it never decides a result.
"""

import calendar
import datetime
from decimal import ROUND_HALF_UP, Decimal

# Public ranges and windows. Held-out dates fall after every development window.
RANGES = {
    "quantity": (6, 90),
    "price_cents": (450, 18500),
    "increase_cents": (25, 1500),
    "total_discrepancy_cents": (1, 5000),
}
WINDOWS = {
    "invoice": (datetime.date(2026, 12, 2), 27),
    "po": (datetime.date(2026, 10, 5), 50),
    "receipt": (datetime.date(2026, 11, 2), 28),
    "notice": (datetime.date(2026, 11, 9), 14),
    "message": (datetime.date(2026, 12, 2), 27),
}
EFFECTIVE = (datetime.date(2026, 11, 24), 8)  # strictly after every notice date, before every invoice date
UNIT = "EA"
PASS = "pass"
SHORT = {"result": "fail", "code": "receipt_coverage_shortfall", "category": "business"}
NOTICE_TARGET = {
    "check": "unit_price_vs_po",
    "line": "1",
    "target": "supplier notice body span",
    "owner": "xSyncrAI-018",
}
CENT = Decimal("0.01")


class Draw:
    """Seeded integers for one family attempt; paths never collide with generator paths."""

    def __init__(self, stream, path):
        self.stream, self.path = stream, path

    def int(self, name, low, high):
        return low + self.stream.integer(f"heldout/{self.path}/{name}", high - low + 1)

    def quantity(self, name, low=None):
        low_q, high_q = RANGES["quantity"]
        return self.int(name, low or low_q, high_q)

    def price(self, name):
        return Decimal(self.int(name, *RANGES["price_cents"])) / 100

    def increase(self, name):
        return Decimal(self.int(name, *RANGES["increase_cents"])) / 100

    def date(self, name, window):
        start, days = window
        return start + datetime.timedelta(days=self.int(name, 0, days - 1))


def p4(value):
    return f"{value:.4f}"


def m2(value):
    return f"{value.quantize(CENT, rounding=ROUND_HALF_UP):.2f}"


def amount(quantity, price):
    return (Decimal(quantity) * price).quantize(CENT, rounding=ROUND_HALF_UP)


def plain(value):
    text = f"{value.quantize(CENT, rounding=ROUND_HALF_UP):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


# ----- building blocks -----------------------------------------------------------------------------------
def confirmed_links(supplier, po, lines):
    return {
        "supplier": {"expected": supplier, "basis": "exact_supplier_id"},
        "po": {"expected": po, "basis": "exact_po_number"},
        "lines": {n: {"expected": f"{po}/{n}", "basis": "exact_po_line_number"} for n in lines},
    }


def checks(lines, invoice_template="invoice_pass", invoice_set=None, line_sets=None, line_template="line_pass"):
    out = {"invoice": {"template": invoice_template}, "lines": {}}
    if invoice_set:
        out["invoice"]["set"] = invoice_set
    for n in lines:
        out["lines"][n] = {"template": line_template}
        if line_sets and n in line_sets:
            out["lines"][n]["set"] = line_sets[n]
    return out


def participant(case, line, coverage=PASS, ceiling=PASS, cls="confirmed"):
    return {
        "case": case,
        "line": line,
        "class": cls,
        "results": {"receipt_coverage": coverage, "po_quantity_ceiling": ceiling},
    }


def po_line(participants, receipts, confirmed, limit, ordered, coverage, shortfall=None):
    """Confirmed-demand PO line; `coverage` is PASS or SHORT, ceiling always passes (ordered >= demand)."""
    entry = {
        "participants": participants,
        "contributing_receipts": receipts,
        "receipt_coverage": ({"result": "pass"} if coverage == PASS else dict(SHORT))
        | {"confirmed_demand": str(confirmed), "potential_demand": "0", "limit": str(limit)},
        "po_quantity_ceiling": {
            "result": "pass",
            "confirmed_demand": str(confirmed),
            "potential_demand": "0",
            "limit": str(ordered),
        },
    }
    if shortfall is not None:
        entry["metrics"] = {"coverage_shortfall_quantity": str(shortfall)}
    return entry


def unbounded_line(case, receipts, limit, ordered, because_line, because_po):
    unable = {"result": "unable_to_evaluate", "code": None}
    part = participant(
        case, "1", unable | {"because": [because_line]}, unable | {"because": [because_line]}, "unbounded"
    )
    return {
        "participants": [part],
        "contributing_receipts": receipts,
        "receipt_coverage": unable
        | {"because": [because_po], "confirmed_demand": "0", "potential_demand": "0", "limit": str(limit)},
        "po_quantity_ceiling": unable
        | {"because": [because_po], "confirmed_demand": "0", "potential_demand": "0", "limit": str(ordered)},
    }


def po(supplier, lines):
    return {
        "supplier": supplier,
        "currency": "USD",
        "lines": [{"line": n, "item": i, "ordered": str(o), "unit": UNIT, "unit_price": p4(p)} for n, i, o, p in lines],
    }


def receipt(supplier, po_ref, lines):
    return {
        "supplier": supplier,
        "lines": [
            {"line": n, "po": po_ref, "po_line": pl, "item": i, "received": str(q), "unit": UNIT}
            for n, pl, i, q in lines
        ],
    }


SAME = object()


def invoice_line(n, item, quantity, price, po_line_number=SAME, **extra):
    line = {
        "line_number": n,
        "po_line_number": n if po_line_number is SAME else po_line_number,
        "item": item,
        "quantity": str(quantity),
        "unit": UNIT,
        "unit_price": p4(price),
    }
    line.update(extra)
    return line


def fragment():
    return {
        "suppliers": {},
        "items": {},
        "purchase_orders": {},
        "receipts": {},
        "cases": {},
        "po_lines": {},
        "messages": [],
        "hints": {},
        "outcomes": {},
    }


def _date_text(day):
    return f"{calendar.month_name[day.month]} {day.day}, {day.year}"


# ----- builders: one per manifest §9 scenario type (or family pair) ---------------------------------
def clean_single(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q"), d.price("p")
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q)])
    f["cases"][case] = {
        "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [invoice_line("1", I, q, p)]},
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(["1"]),
        "issues": [],
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"{R}/1"], q, q, q, PASS)
    f["outcomes"][case] = "auto_cleared"
    return f


def partial_receipts(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q", 8), d.price("p")
    first = d.int("r1", 1, q - 1)
    f = fragment()
    S, I, P, N = f"S{k}", f"I{k}", f"P{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][f"R{k}A"] = receipt(S, P, [("1", "1", I, first)])
    f["receipts"][f"R{k}B"] = receipt(S, P, [("1", "1", I, q - first)])
    f["cases"][case] = {
        "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [invoice_line("1", I, q, p)]},
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(["1"]),
        "issues": [],
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"R{k}A/1", f"R{k}B/1"], q, q, q, PASS)
    f["outcomes"][case] = "auto_cleared"
    return f


def clean_two_line(d, k, cases, ids):
    (case,) = cases
    q1, q2, p1, p2 = d.quantity("q1"), d.quantity("q2"), d.price("p1"), d.price("p2")
    f = fragment()
    S, IA, IB, P, R, N = f"S{k}", f"I{k}A", f"I{k}B", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][IA], f["items"][IB] = {}, {}, {}
    f["purchase_orders"][P] = po(S, [("1", IA, q1, p1), ("2", IB, q2, p2)])
    f["receipts"][R] = receipt(S, P, [("1", "1", IA, q1), ("2", "2", IB, q2)])
    f["cases"][case] = {
        "invoice": {
            "supplier": S,
            "invoice_number": N,
            "po_number": P,
            "lines": [invoice_line("1", IA, q1, p1), invoice_line("2", IB, q2, p2)],
        },
        "links": confirmed_links(S, P, ["1", "2"]),
        "checks": checks(["1", "2"]),
        "issues": [],
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"{R}/1"], q1, q1, q1, PASS)
    f["po_lines"][f"{P}/2"] = po_line([participant(ids[case], "2")], [f"{R}/2"], q2, q2, q2, PASS)
    f["outcomes"][case] = "auto_cleared"
    return f


PRICE_FAIL = {"unit_price_vs_po": {"result": "fail", "code": "price_mismatch", "category": "business"}}


def pricing_pair(d, k, cases, ids):
    """Price mismatch and its supplier-notice variant: one pricing event (supplier, item), two POs."""
    mismatch, notice = cases
    p, rise = d.price("p"), d.increase("rise")
    new = p + rise
    qa, qb = d.quantity("qa"), d.quantity("qb")
    effective = d.date("effective", EFFECTIVE)
    f = fragment()
    S, I = f"S{k}", f"I{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    for case, q, tag in ((mismatch, qa, "A"), (notice, qb, "B")):
        P, R, N = f"P{k}{tag}", f"R{k}{tag}", f"N{k}{tag}"
        f["purchase_orders"][P] = po(S, [("1", I, q, p)])
        f["receipts"][R] = receipt(S, P, [("1", "1", I, q)])
        f["cases"][case] = {
            "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [invoice_line("1", I, q, new)]},
            "links": confirmed_links(S, P, ["1"]),
            "checks": checks(["1"], line_sets={"1": PRICE_FAIL}),
            "issues": [{"category": "business", "code": "price_mismatch", "line": "1"}],
            "metrics": {"1": {"invoice_value": plain(amount(q, new)), "price_variance": plain(rise * q)}},
        }
        f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"{R}/1"], q, q, q, PASS)
        f["outcomes"][case] = "awaiting_review"
    f["cases"][notice]["citations_pending"] = [dict(NOTICE_TARGET)]
    f["messages"].append(
        {
            "ref": "XE1",
            "for": ids[notice],
            "kind": "eml",
            "from": f"supplier:{S}",
            "to": "ap",
            "date_window": "notice",
            "subject": f"Price update for {{item:{I}}}",
            "body": f"Effective {_date_text(effective)} the unit price for {{item:{I}}} will be ${new:.2f}.",
            "effective_date": effective.isoformat(),
        }
    )
    return f


def quantity_shortfall(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q", 8), d.price("p")
    short = d.int("short", 1, max(1, q // 3))
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q - short)])
    f["cases"][case] = {
        "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [invoice_line("1", I, q, p)]},
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(["1"]),
        "issues": [{"category": "business", "code": "receipt_coverage_shortfall", "line": "1"}],
        "metrics": {"1": {"invoice_value": plain(amount(q, p)), "unsupported_quantity_value": plain(short * p)}},
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1", SHORT)], [f"{R}/1"], q, q - short, q, SHORT, short)
    f["outcomes"][case] = "awaiting_review"
    return f


def missing_po(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q"), d.price("p")
    f = fragment()
    S, I, N = f"S{k}", f"I{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["cases"][case] = {
        "invoice": {
            "supplier": S,
            "invoice_number": N,
            "po_number": None,
            "lines": [invoice_line("1", I, q, p, po_line_number=None)],
        },
        "links": {
            "supplier": {"expected": S, "basis": "exact_supplier_id"},
            "po": {"expected": None, "basis": "missing"},
            "lines": {"1": {"expected": None, "basis": "unconfirmed", "candidates": []}},
        },
        "checks": checks(["1"], invoice_template="invoice_no_po", line_template="line_link_unavailable"),
        "issues": [],
    }
    f["outcomes"][case] = "awaiting_review"
    return f


def ambiguous_supplier(d, k, cases, ids, forms):
    """Two near-identical supplier masters; the invoice names neither exactly; remit-to matches one."""
    (case,) = cases
    q, p = d.quantity("q"), d.price("p")
    multi = [form for form in forms if " " in form]
    form_b = multi[d.int("form_b", 0, len(multi) - 1)]
    others = [form for form in forms if form != form_b]
    form_a = others[d.int("form_a", 0, len(others) - 1)]
    invoice_form = form_b.split(" ")[0]
    f = fragment()
    SA, SB, I, P, R, N, G = f"S{k}A", f"S{k}B", f"I{k}", f"P{k}", f"R{k}", f"N{k}", f"G{k}"
    f["suppliers"][SA] = {"name_group": G, "name_form": form_a}
    f["suppliers"][SB] = {"name_group": G, "name_form": form_b}
    f["items"][I] = {}
    f["purchase_orders"][P] = po(SB, [("1", I, q, p)])
    f["receipts"][R] = receipt(SB, P, [("1", "1", I, q)])
    f["cases"][case] = {
        "invoice": {
            "supplier": None,
            "supplier_name": {"name_group": G, "name_form": invoice_form},
            "remit_to_address": {"address_of": SB},
            "invoice_number": N,
            "po_number": P,
            "lines": [invoice_line("1", I, q, p)],
        },
        "links": {
            "supplier": {"expected": None, "basis": "unresolved", "name_candidates": [SA, SB]},
            "po": {"expected": None, "basis": "supplier_unresolved"},
            "lines": {"1": {"expected": None, "basis": "unconfirmed", "candidates": None}},
        },
        "checks": checks(["1"], invoice_template="invoice_supplier_unresolved", line_template="line_link_unavailable"),
        "issues": [],
    }
    f["po_lines"][f"{P}/1"] = unbounded_line(
        ids[case], [f"{R}/1"], q, q, "own_line_unbounded", "batch_scope_uncertainty"
    )
    f["hints"][case] = {"confirm_supplier": SB}
    f["outcomes"][case] = "awaiting_review"
    return f


def missing_quantity(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q"), d.price("p")
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q)])
    line = invoice_line("1", I, q, p, line_amount=m2(amount(q, p)))
    line["quantity"] = {"blank": True, "class": "missing"}
    f["cases"][case] = {
        "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [line]},
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(
            ["1"],
            line_sets={
                "1": {
                    "required_fields": {
                        "result": "unable_to_evaluate",
                        "code": "missing_required_field",
                        "because": ["quantity"],
                    },
                    "line_arithmetic": {"result": "unable_to_evaluate", "code": None, "because": ["quantity"]},
                }
            },
        ),
        "issues": [],
    }
    f["po_lines"][f"{P}/1"] = unbounded_line(ids[case], [f"{R}/1"], q, q, "own_line_unbounded", "unbounded_line")
    f["outcomes"][case] = "awaiting_review"
    return f


def total_mismatch(d, k, cases, ids):
    (case,) = cases
    q, p = d.quantity("q"), d.price("p")
    gap = Decimal(d.int("gap", *RANGES["total_discrepancy_cents"])) / 100
    expected = amount(q, p)
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q)])
    f["cases"][case] = {
        "invoice": {
            "supplier": S,
            "invoice_number": N,
            "po_number": P,
            "invoice_total": m2(expected + gap),
            "lines": [invoice_line("1", I, q, p)],
        },
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(
            ["1"],
            invoice_set={
                "invoice_total_arithmetic": {
                    "result": "fail",
                    "code": "invoice_total_mismatch",
                    "category": "business",
                    "expected_total": m2(expected),
                }
            },
        ),
        "issues": [{"category": "business", "code": "invoice_total_mismatch", "line": None}],
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"{R}/1"], q, q, q, PASS)
    f["outcomes"][case] = "awaiting_review"
    return f


def price_and_quantity(d, k, cases, ids):
    (case,) = cases
    q, p, rise = d.quantity("q", 8), d.price("p"), d.increase("rise")
    short = d.int("short", 1, max(1, q // 3))
    new = p + rise
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q - short)])
    f["cases"][case] = {
        "invoice": {"supplier": S, "invoice_number": N, "po_number": P, "lines": [invoice_line("1", I, q, new)]},
        "links": confirmed_links(S, P, ["1"]),
        "checks": checks(["1"], line_sets={"1": PRICE_FAIL}),
        "issues": [
            {"category": "business", "code": "price_mismatch", "line": "1"},
            {"category": "business", "code": "receipt_coverage_shortfall", "line": "1"},
        ],
        "metrics": {
            "1": {
                "invoice_value": plain(amount(q, new)),
                "price_variance": plain(rise * q),
                "unsupported_quantity_value": plain(short * new),
            }
        },
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1", SHORT)], [f"{R}/1"], q, q - short, q, SHORT, short)
    f["messages"].append(
        {
            "ref": "XE2",
            "for": None,
            "kind": "eml",
            "from": "procurement",
            "to": "ap",
            "date_window": "message",
            "subject": f"Price authorization for {{invoice_number:{N}}}",
            "body": f"Procurement authorizes a unit price of ${new:.2f} for {{item:{I}}} on invoice "
            f"{{invoice_number:{N}}}. This authorization does not change the purchase order or the received quantity.",
        }
    )
    f["hints"][case] = {"price_email": "XE2"}
    f["outcomes"][case] = "awaiting_review"
    return f


def duplicate_pair(d, k, cases, ids):
    """Retained and rejected duplicates: same supplier and invoice number, different invoice dates (bytes)."""
    retained, rejected = cases
    q, p = d.quantity("q"), d.price("p")
    first = d.date("date", (WINDOWS["invoice"][0], WINDOWS["invoice"][1] - 7))
    second = first + datetime.timedelta(days=d.int("gap", 1, 6))
    f = fragment()
    S, I, P, R, N = f"S{k}", f"I{k}", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, 2 * q, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q)])
    for case, other, day in ((retained, rejected, first), (rejected, retained, second)):
        f["cases"][case] = {
            "invoice": {
                "supplier": S,
                "invoice_number": N,
                "po_number": P,
                "invoice_date": day.isoformat(),
                "lines": [invoice_line("1", I, q, p)],
            },
            "links": confirmed_links(S, P, ["1"]),
            "checks": checks(
                ["1"],
                invoice_set={
                    "duplicate_detection": {
                        "result": "fail",
                        "code": "possible_duplicate",
                        "category": "business",
                        "candidates": [ids[other]],
                    }
                },
            ),
            "issues": [
                {"category": "business", "code": "possible_duplicate", "line": None},
                {"category": "business", "code": "receipt_coverage_shortfall", "line": "1"},
            ],
        }
        f["outcomes"][case] = "awaiting_review"
    f["po_lines"][f"{P}/1"] = po_line(
        [participant(ids[retained], "1", SHORT), participant(ids[rejected], "1", SHORT)],
        [f"{R}/1"],
        2 * q,
        q,
        2 * q,
        SHORT,
        q,
    )
    return f


def contending_pair(d, k, cases, ids):
    """Two confirmed invoices on one PO line whose receipts cover less than their combined demand."""
    first, second = cases
    q1, q2, p = d.quantity("q1"), d.quantity("q2"), d.price("p")
    short = d.int("short", 1, min(q1, q2))
    f = fragment()
    S, I, P, R = f"S{k}", f"I{k}", f"P{k}", f"R{k}"
    f["suppliers"][S], f["items"][I] = {}, {}
    f["purchase_orders"][P] = po(S, [("1", I, q1 + q2, p)])
    f["receipts"][R] = receipt(S, P, [("1", "1", I, q1 + q2 - short)])
    for case, q, tag in ((first, q1, "A"), (second, q2, "B")):
        f["cases"][case] = {
            "invoice": {
                "supplier": S,
                "invoice_number": f"N{k}{tag}",
                "po_number": P,
                "lines": [invoice_line("1", I, q, p)],
            },
            "links": confirmed_links(S, P, ["1"]),
            "checks": checks(["1"]),
            "issues": [{"category": "business", "code": "receipt_coverage_shortfall", "line": "1"}],
        }
        f["outcomes"][case] = "awaiting_review"
    f["po_lines"][f"{P}/1"] = po_line(
        [participant(ids[first], "1", SHORT), participant(ids[second], "1", SHORT)],
        [f"{R}/1"],
        q1 + q2,
        q1 + q2 - short,
        q1 + q2,
        SHORT,
        short,
    )
    return f


def two_line_exception(d, k, cases, ids):
    (case,) = cases
    q1, q2 = d.quantity("q1"), d.quantity("q2", 8)
    p1, p2 = d.price("p1"), d.price("p2")
    short = d.int("short", 1, max(1, q2 // 3))
    f = fragment()
    S, IA, IB, P, R, N = f"S{k}", f"I{k}A", f"I{k}B", f"P{k}", f"R{k}", f"N{k}"
    f["suppliers"][S], f["items"][IA], f["items"][IB] = {}, {}, {}
    f["purchase_orders"][P] = po(S, [("1", IA, q1, p1), ("2", IB, q2, p2)])
    f["receipts"][R] = receipt(S, P, [("1", "1", IA, q1), ("2", "2", IB, q2 - short)])
    f["cases"][case] = {
        "invoice": {
            "supplier": S,
            "invoice_number": N,
            "po_number": P,
            "lines": [invoice_line("1", IA, q1, p1), invoice_line("2", IB, q2, p2)],
        },
        "links": confirmed_links(S, P, ["1", "2"]),
        "checks": checks(["1", "2"]),
        "issues": [{"category": "business", "code": "receipt_coverage_shortfall", "line": "2"}],
        "metrics": {"2": {"invoice_value": plain(amount(q2, p2)), "unsupported_quantity_value": plain(short * p2)}},
    }
    f["po_lines"][f"{P}/1"] = po_line([participant(ids[case], "1")], [f"{R}/1"], q1, q1, q1, PASS)
    f["po_lines"][f"{P}/2"] = po_line(
        [participant(ids[case], "2", SHORT)], [f"{R}/2"], q2, q2 - short, q2, SHORT, short
    )
    f["outcomes"][case] = "awaiting_review"
    return f


# Family scenario types (manifest §9 text without parentheticals) -> builder.
BUILDERS = {
    ("Clean single-line",): clean_single,
    ("Clean partial receipts",): partial_receipts,
    ("Clean two-line",): clean_two_line,
    ("Price mismatch", "Supplier notice"): pricing_pair,
    ("Quantity shortfall",): quantity_shortfall,
    ("Missing PO",): missing_po,
    ("Ambiguous supplier",): ambiguous_supplier,
    ("Missing quantity",): missing_quantity,
    ("Invoice total mismatch",): total_mismatch,
    ("Price + quantity",): price_and_quantity,
    ("Duplicate, retained", "Duplicate, rejected"): duplicate_pair,
    ("Contending invoice", "Contending invoice"): contending_pair,
    ("Two-line with quantity exception",): two_line_exception,
}
