"""Independent oracle: re-derive authored relations from generated CSV rows.

It imports no label code and reads authored labels only to compare them. It decides nothing at
runtime: this is test arithmetic under contract §10-§14, and no service uses it.
"""

import re
from decimal import ROUND_HALF_UP, Decimal

from synthetic.adversarial.tests.support import as_json, batch_rows, labels

NUMERIC = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
SCALES = {"quantity": 3, "unit_price": 4}


def number(raw, field=None):
    """A known value, or None when blank, malformed or beyond its scale (contract §5.1, §5.2)."""
    if not NUMERIC.fullmatch(raw or ""):
        return None
    value = Decimal(raw)
    if field and value != value.quantize(Decimal(1).scaleb(-SCALES[field])):
        return None
    return value


def exact(entry):
    return None if entry is None else Decimal(entry["exact"])


def _line_key(row):
    return (row["po_number"], row["po_line_number"])


class Batch:
    def __init__(self, files, name):
        self.name = name
        tables = batch_rows(files, name)
        self.suppliers = {r["supplier_id"]: r for r in tables["suppliers"]}
        self.po_lines = {_line_key(r): r for r in tables["purchase_orders"]}
        self.eligible = {}
        for key, row in self.po_lines.items():
            seen = {}
            for receipt in tables["receipts"]:
                matches = _line_key(receipt) == key and all(
                    receipt[c] == row[c] for c in ("supplier_id", "item_code", "unit")
                )
                if matches:
                    seen[(receipt["receipt_id"], receipt["receipt_line_id"])] = number(receipt["received_quantity"])
            self.eligible[key] = sum(seen.values(), Decimal(0))
        plan_map = as_json(files, "evaluation/plan-map.json")
        records = {}
        for row in tables["invoices"]:
            records.setdefault(row["source_invoice_record_id"], []).append(row)
        self.cases = {
            plan: records[entry["source_invoice_record_id"]]
            for plan, entry in plan_map["cases"].items()
            if entry["batch"] == name
        }
        self.label = as_json(files, f"evaluation/batches/{name}.json")

    def supplier_of(self, rows):
        supplier = rows[0]["supplier_id"]
        return supplier if supplier in self.suppliers else None

    def po_of(self, rows):
        supplier = self.supplier_of(rows)
        number_ = rows[0]["po_number"]
        known = {k[0]: r["supplier_id"] for k, r in self.po_lines.items()}
        return number_ if supplier and known.get(number_) == supplier else None

    def candidates(self, rows, row):
        """Trustworthy candidate PO lines of a line (contract §12.5); None means batch scope."""
        supplier = self.supplier_of(rows)
        po = self.po_of(rows)
        if supplier is None:
            return None
        if po:
            return [(po, row["po_line_number"])]
        return sorted(
            k for k, r in self.po_lines.items() if r["supplier_id"] == supplier and r["item_code"] == row["item_code"]
        )


def _case_problems(batch, plan, rows, label, duplicates):
    problems = []
    checks = label["checks"]
    supplier, po = batch.supplier_of(rows), batch.po_of(rows)
    say = lambda text: problems.append(f"{plan}: {text}")  # noqa: E731

    identity = checks["invoice"]["supplier_identity"]["result"]
    if identity != ("pass" if supplier else "unable_to_evaluate"):
        say(f"supplier identity {identity} disagrees with the supplier master")
    if (label["links"]["supplier"]["expected"] or None) != supplier:
        say("supplier link disagrees with the supplier master")
    if checks["invoice"]["po_link"]["result"] != ("pass" if po else "unable_to_evaluate"):
        say("PO link disagrees with the PO rows")
    if (label["links"]["po"]["expected"] or None) != po:
        say("PO expectation disagrees with the PO rows")

    # Total (contract §11.1): stated line amounts, tax and shipping, less discount.
    stated_total = number(rows[0]["invoice_total"])
    expected_total = sum((number(r["line_amount"]) for r in rows), Decimal(0))
    expected_total += number(rows[0]["tax"]) + number(rows[0]["shipping"]) - number(rows[0]["discount"])
    total = checks["invoice"]["invoice_total_arithmetic"]
    if total["result"] != ("pass" if stated_total == expected_total else "fail"):
        say(f"total result {total['result']} disagrees with {expected_total}")
    if exact(total["compared"]["expected_total"]) != expected_total:
        say(f"authored expected total differs from {expected_total}")

    # Duplicate candidacy (contract §13).
    expected_candidates = sorted(duplicates.get(plan, []))
    duplicate = checks["invoice"]["duplicate_detection"]
    if supplier is None:
        wanted = "unable_to_evaluate"
    else:
        wanted = "fail" if expected_candidates else "pass"
    if duplicate["result"] != wanted:
        say(f"duplicate result {duplicate['result']} should be {wanted}")
    if sorted(duplicate.get("candidates", [])) != expected_candidates:
        say(f"duplicate candidates differ from {expected_candidates}")

    issues = {(i["code"], i["line"]) for i in label["issues"]}
    derived = set()
    if total["result"] == "fail":
        derived.add(("invoice_total_mismatch", None))
    if duplicate["result"] == "fail":
        derived.add(("possible_duplicate", None))

    for row in rows:
        key = row["line_number"]
        line_checks = checks["lines"][key]
        link = label["links"]["lines"][key]
        q, price = number(row["quantity"], "quantity"), number(row["unit_price"], "unit_price")
        stated = number(row["line_amount"])
        if q is None:
            derived.add(("excess_precision", key))
        arithmetic = line_checks["line_arithmetic"]
        if q is None:
            if arithmetic["result"] != "unable_to_evaluate":
                say(f"line {key}: arithmetic needs an unknown result")
        else:
            expected_amount = (q * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if arithmetic["result"] != ("pass" if expected_amount == stated else "fail"):
                say(f"line {key}: arithmetic disagrees with {expected_amount}")
            if exact(arithmetic["compared"]["expected_line_amount"]) != expected_amount:
                say(f"line {key}: authored expected amount differs from {expected_amount}")
        candidates = batch.candidates(rows, row)
        authored = link.get("candidates", "absent")
        if not po and authored != "absent":
            wanted = None if candidates is None else ["/".join(c) for c in candidates]
            if (authored if authored is None else sorted(authored)) != wanted:
                say(f"line {key}: candidates {authored} differ from {wanted}")
        metrics = label.get("metrics", {}).get(key, {})
        if po:
            reference = batch.po_lines[(po, row["po_line_number"])]
            if link["expected"] != f"{po}/{row['po_line_number']}":
                say(f"line {key}: PO-line link differs")
            po_price = number(reference["unit_price"])
            price_check = line_checks["unit_price_vs_po"]
            if price_check["result"] != ("pass" if price == po_price else "fail"):
                say(f"line {key}: price result disagrees with {price} vs {po_price}")
            if exact(price_check["compared"]["po_unit_price"]) != po_price:
                say(f"line {key}: compared PO price differs from {po_price}")
            if price != po_price:
                derived.add(("price_mismatch", key))
                variance = (price - po_price) * q
                if exact(metrics.get("price_variance")) != variance:
                    say(f"line {key}: price variance should be {variance}")
                if exact(metrics.get("invoice_value")) != stated:
                    say(f"line {key}: invoice value should be {stated}")
            elif "price_variance" in metrics:
                say(f"line {key}: price variance without a price failure")
    label_lines = {str(k) for k in checks["lines"]}
    if label_lines != {r["line_number"] for r in rows}:
        say("line keys differ from the invoice rows")
    return problems, derived, issues


def _po_line_problems(batch, plans_rows, unconfirmed_supplier):
    """Every PO line under contract §12.3 and §12.4. Problems name the participating cases."""
    problems, shortfall_issues = [], {}
    case_results = {}
    for entry in batch.label["po_lines"].values():
        key = tuple(entry["po_line_key"].rsplit("/", 1))
        row = batch.po_lines[key]
        limit_received = batch.eligible[key]
        confirmed, potential, unbounded = Decimal(0), Decimal(0), False
        derived_parts = {}
        for plan, rows in plans_rows.items():
            for line in rows:
                candidates = batch.candidates(rows, line)
                if candidates is None:
                    continue
                if key not in candidates:
                    continue
                q = number(line["quantity"], "quantity")
                if q is None:
                    unbounded = True
                    derived_parts[(plan, line["line_number"])] = "unbounded"
                elif batch.po_of(rows):
                    confirmed += q
                    derived_parts[(plan, line["line_number"])] = "confirmed"
                else:
                    potential += q
                    derived_parts[(plan, line["line_number"])] = "potential"
        names = sorted({part["case"] for part in entry["participants"]}) or [f"PO line {entry['po_line_key']}"]
        say = lambda text, names=names: problems.append(f"{', '.join(names)}: {text}")  # noqa: E731
        ordered = number(row["ordered_quantity"])
        for check, limit in (("receipt_coverage", limit_received), ("po_quantity_ceiling", ordered)):
            label = entry[check]
            if confirmed > limit:
                wanted = "fail"
            elif unbounded or unconfirmed_supplier:
                wanted = "unable_to_evaluate"
            elif confirmed + potential <= limit:
                wanted = "pass"
            else:
                wanted = "unable_to_evaluate"
            if label["result"] != wanted:
                say(f"{check} is {label['result']}, should be {wanted}")
            compared = label["compared"]
            if exact(compared["limit"]) != limit:
                say(f"{check} limit should be {limit}")
            if exact(compared["confirmed_demand"]) != confirmed:
                say(f"{check} confirmed demand should be {confirmed}")
            if exact(compared["potential_demand"]) != potential:
                say(f"{check} potential demand should be {potential}")
            for part in entry["participants"]:
                own = part["case_results"][check]["result"]
                klass = derived_parts.get((part["case"], part["line"]))
                expected_own = wanted if klass == "confirmed" else "unable_to_evaluate"
                if own != expected_own:
                    say(f"{check} result of {part['case']} should be {expected_own}", [part["case"]])
                case_results.setdefault(part["case"], []).append(own)
        coverage = entry["receipt_coverage"]["result"]
        shortfall = confirmed - limit_received
        metric = exact(entry.get("metrics", {}).get("coverage_shortfall_quantity"))
        if (coverage == "fail") != (metric is not None):
            say("shortfall metric must exist exactly for a coverage failure")
        if coverage == "fail":
            if metric != shortfall:
                say(f"shortfall should be {shortfall}")
            participants = entry["participants"]
            for part in participants:
                shortfall_issues.setdefault(part["case"], set()).add(("receipt_coverage_shortfall", part["line"]))
            if len(participants) == 1:
                value = shortfall * number(
                    next(r for r in plans_rows[participants[0]["case"]] if r["line_number"] == participants[0]["line"])[
                        "unit_price"
                    ]
                )
                shortfall_issues.setdefault("_values", {})[(participants[0]["case"], participants[0]["line"])] = value
        expected_parts = {k: v for k, v in derived_parts.items()}
        authored_parts = {(p["case"], p["line"]): p["demand_class"] for p in entry["participants"]}
        if unconfirmed_supplier:
            expected_parts = {
                (plan, line["line_number"]): "unbounded"
                for plan, rows in plans_rows.items()
                for line in rows
                if batch.supplier_of(rows) is None and line["po_number"] == key[0]
            }
        if authored_parts != expected_parts:
            say(f"participants {authored_parts} differ from {expected_parts}")
    return problems, shortfall_issues, case_results


def oracle_problems(files):
    """Every disagreement between authored labels and generated rows; empty when they agree."""
    problems = []
    case_labels = labels(files)
    plan_map = as_json(files, "evaluation/plan-map.json")
    for name in plan_map["batches"]:
        batch = Batch(files, name)
        groups = {}
        for plan, rows in batch.cases.items():
            supplier = batch.supplier_of(rows)
            if supplier:
                groups.setdefault((supplier, rows[0]["invoice_number"]), []).append(plan)
        duplicates = {p: [o for o in g if o != p] for g in groups.values() if len(g) > 1 for p in g}
        unconfirmed = any(batch.supplier_of(rows) is None for rows in batch.cases.values())
        line_problems, shortfalls, case_results = _po_line_problems(batch, batch.cases, unconfirmed)
        problems += line_problems
        values = shortfalls.pop("_values", {})
        for plan, rows in batch.cases.items():
            label = case_labels[plan]
            found, derived, issues = _case_problems(batch, plan, rows, label, duplicates)
            problems += found
            derived |= shortfalls.get(plan, set())
            if derived != issues:
                problems.append(f"{plan}: issues {sorted(map(str, issues))} differ from {sorted(map(str, derived))}")
            for line, metrics in label.get("metrics", {}).items():
                if "unsupported_quantity_value" in metrics and exact(
                    metrics["unsupported_quantity_value"]
                ) != values.get((plan, line)):
                    problems.append(f"{plan}: unsupported quantity value should be {values.get((plan, line))}")
            for (case, line), value in values.items():
                if (
                    case == plan
                    and exact(label.get("metrics", {}).get(line, {}).get("unsupported_quantity_value")) != value
                ):
                    problems.append(f"{plan}: unsupported quantity value should be {value}")
            observations = [o["result"] for o in label["checks"]["invoice"].values()]
            observations += [o["result"] for line in label["checks"]["lines"].values() for o in line.values()]
            observations += case_results.get(plan, [])
            clean = all(r == "pass" for r in observations) and not issues
            wanted = "auto_cleared" if clean else "awaiting_review"
            if label["initial_outcome"] != wanted:
                problems.append(f"{plan}: outcome {label['initial_outcome']} should be {wanted}")
    return problems
