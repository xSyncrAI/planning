"""Structural separation from v0.1 and from held-out forms (design D5). Problems name only the class."""

import datetime
import json
import re
from decimal import Decimal

from synthetic.adversarial.tests.support import as_json, csv_rows

# Forms the public v0.1 and held-out generators produce.
OLD_FORMS = {
    "supplier_id": r"SUP-\d{6}",
    "item_code": r"ITM-\d{5}",
    "po_number": r"PO-\d{5}",
    "receipt_id": r"RCV-\d{5}",
    "invoice_number": r"INV-\d{6}",
    "source_invoice_record_id": r"[a-z2-7]{26}",
    "batch_token": r"[a-z2-7]{26}",
    "occurrence_key": r"[a-z2-7]{26}",
    "document_key": r"[a-z2-7]{26}",
    "render_key": r"[a-z2-7]{26}",
    "message_id": r"<[a-z2-7]{16}@owner-org\.example>",
}
# The constant v0.2 forms; a value of another length fails, so a form cannot vary by case.
FORMS = {
    "supplier_id": r"SUP-\d{8}",
    "item_code": r"ITM-\d{7}",
    "po_number": r"PO-\d{7}",
    "receipt_id": r"RCV-\d{7}",
    "invoice_number": r"(INV|inv)-\d{8}",
    "source_invoice_record_id": r"[a-z2-7]{30}",
    "batch_token": r"[a-z2-7]{30}",
    "occurrence_key": r"[a-z2-7]{30}",
    "document_key": r"[a-z2-7]{30}",
    "render_key": r"[a-z2-7]{30}",
    "message_id": r"<[a-z2-7]{20}@owner-org\.example>",
}
VOCABULARY_CLASSES = ("supplier_name", "email_domain", "address", "supplier_base")
OTHER_CLASSES = ("pricing_event", "unit_price", "signature", "date")
CLASSES = tuple(FORMS) + VOCABULARY_CLASSES + OTHER_CLASSES
PRICE_BOUND = Decimal("200.00")  # public: held-out PO prices reach 185.00 and increases reach 15.00
LATEST_DATE = datetime.date(2026, 7, 31)  # v0.1 starts in August 2026, held-out in October 2026
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def message_ids(files):
    out = set()
    for path, data in files.items():
        if path.startswith("render/"):
            for message in json.loads(data).get("messages", []):
                if "headers" in message:
                    out.add(message["headers"]["Message-ID"])
    return out


def dates(files):
    """Every input and stated date, in ISO form."""
    found = set()
    for path, data in files.items():
        if path.startswith("runtime/") and path.endswith(".csv"):
            for row in csv_rows(data):
                found |= {row[c] for c in ("invoice_date", "po_date", "receipt_date") if row.get(c)}
        if path.startswith("render/"):
            for message in json.loads(data).get("messages", []):
                if message.get("date"):
                    found.add(message["date"])
                if message.get("effective_date"):
                    found.add(message["effective_date"])
                for month, day, year in re.findall(rf"({MONTHS}) (\d{{1,2}}), (\d{{4}})", message["body"]):
                    number = MONTHS.split("|").index(month) + 1
                    found.add(f"{year}-{number:02d}-{int(day):02d}")
    return found


def prices(files):
    found = set()
    for path, data in files.items():
        if path.startswith("runtime/") and path.endswith((("purchase_orders.csv", "invoices.csv"))):
            found |= {row["unit_price"] for row in csv_rows(data)}
    return found


def unpriced_cases(files):
    """Cases with no priced line could not be distinguished by the signature rule."""
    out = []
    for path, data in files.items():
        if path.startswith("evaluation/labels/") and path.count("/") == 2:
            lines = json.loads(data)["fields"]["lines"].values()
            if not any(line["unit_price"]["value"] != "unknown" for line in lines):
                out.append(path)
    return out


def pricing_events(generator):
    events = set()
    for batch in generator.catalogue["batches"]:
        b = batch["batch"]
        for po in batch.get("purchase_orders", {}).values():
            for line in po["lines"]:
                events.add(
                    (
                        generator.suppliers[(b, po["supplier"])]["supplier_id"],
                        generator.items[(b, line["item"])]["item_code"],
                    )
                )
    return events


def inventory(generator, files, rendered):
    """Every identity the dataset produces, by class. An unmapped registry kind stays visible."""
    values = {kind: set(found) for kind, found in generator.registry.items()}
    values["render_key"] = set(as_json(rendered, "evaluation/registry.json")["render_keys"])
    values["message_id"] = message_ids(files)
    values["supplier_base"] = set(generator.base_names.values())
    values["pricing_event"] = pricing_events(generator)
    values["unit_price"] = prices(files) | prices(rendered)
    values["unpriced_case"] = set(unpriced_cases(files))
    values["date"] = dates(files)
    return values


def reference(v01_generator, v01_files, v01_rendered):
    """Public v0.1 identities and vocabulary to stay away from."""
    return {
        "values": inventory(v01_generator, v01_files, v01_rendered),
        "vocabulary": v01_generator.vocab,
    }


def _vocabulary_problem(kind, value, vocabulary):
    if kind == "supplier_base":
        words = set(vocabulary["adjectives"]) | set(vocabulary["nouns"])
        return bool(set(value.split()) & words)
    if kind == "supplier_name":
        adjectives = set(vocabulary["adjectives"])
        return value.split()[0] in adjectives
    if kind == "email_domain":
        return value.split("-")[0] in {a.lower() for a in vocabulary["adjectives"]}
    if kind == "address":
        return any(street in value for street in vocabulary["streets"]) or any(
            value.endswith(city) for city in vocabulary["cities"]
        )
    return False


def separation_problems(values, ref):
    """Class names of every violation; never the value itself."""
    problems = set()
    for kind, found in values.items():
        known = kind in CLASSES or kind == "unpriced_case"
        if not known:
            problems.add(f"unmapped identity kind: {kind}")
            continue
        old = ref["values"].get(kind, set())
        if found & old and kind not in ("date", "unit_price"):
            problems.add(f"overlap with v0.1: {kind}")
        if kind in FORMS and any(not re.fullmatch(FORMS[kind], value) for value in found):
            problems.add(f"form: {kind}")
        if kind in VOCABULARY_CLASSES and any(_vocabulary_problem(kind, v, ref["vocabulary"]) for v in found):
            problems.add(f"vocabulary: {kind}")
    if any(Decimal(p) <= PRICE_BOUND for p in values.get("unit_price", ())):
        problems.add("signature: unit price not above the held-out bound")
    if values.get("unpriced_case"):
        problems.add("signature: case without a priced line")
    if any(datetime.date.fromisoformat(d) > LATEST_DATE for d in values.get("date", ())):
        problems.add("date: outside the v0.2 window")
    return sorted(problems)
