"""Development dataset generation from the declarative catalogue.

This module constructs records and labels from authored catalogue entries.
It never evaluates a reconciliation rule: every expected result, compared
demand/limit figure and metric is read from the catalogue. Arithmetic here only
constructs valid stated amounts where an entry asks for `construct`.
"""

import calendar
import datetime
import hashlib
import re
from pathlib import Path

from synthetic import DATASET_VERSION, GENERATOR_VERSION
from synthetic.contract import (
    CASE_OUTCOMES,
    DEMAND_CLASSES,
    FIELD_CLASSES,
    HEADER_FIELDS,
    INVOICE_CHECKS,
    INVOICE_COLUMNS,
    ISSUE_CATEGORIES,
    ISSUE_CODES,
    LINE_CHECKS,
    LINE_FIELDS,
    MONEY_FIELDS,
    PO_COLUMNS,
    PO_LINE_CHECKS,
    RECEIPT_COLUMNS,
    RESULTS,
    SUPPLIER_COLUMNS,
    UNABLE_CODES,
    canonical,
    construct_line_amount,
    construct_total,
    money_display,
)
from synthetic.stream import Stream
from synthetic.writers import csv_bytes, json_bytes, load_json

PACKAGE = Path(__file__).resolve().parent
CATALOGUE = PACKAGE / "catalog" / DATASET_VERSION / "development"
OWNER_DOMAIN = "owner-org.example"
NUMERIC_FIELDS = ("quantity", "unit_price") + MONEY_FIELDS
PATH_NAMES = {"csv", "pdf_real", "pdf_controlled"}
REFERENCE_ISSUE_CODES = ("reference_key_conflict", "reference_relationship_conflict")
RELATIONSHIP_COLUMNS = ("supplier_id", "item_code", "unit")  # contract §7.3 (PO line agreement)
HELD_OUT = re.compile(r"\b(H\d{2}|HF\d+|HB\d+|HA\d+-\d+|HQ\d+)\b")

BATCH_KEYS = {
    "batch",
    "purpose",
    "paths",
    "suppliers",
    "unknown_names",
    "items",
    "purchase_orders",
    "receipts",
    "unmatched_po_numbers",
    "occurrences",
    "cases",
    "po_lines",
    "reference_issues",
    "pending_render",
    "messages",
}
CASE_KEYS = {
    "plan_id",
    "scenario",
    "family",
    "paths",
    "layout",
    "initial_outcome",
    "stage",
    "stage_outcome",
    "pending_render",
    "invoice",
    "field_labels",
    "links",
    "checks",
    "issues",
    "metrics",
    "citations_pending",
    "assertions",
    "stage_po_lines",
    "render",
}
INVOICE_KEYS = {
    "supplier",
    "supplier_name",
    "remit_to_address",
    "invoice_number",
    "po_number",
    "invoice_date",
    "currency",
    "tax",
    "shipping",
    "discount",
    "invoice_total",
    "row_overrides",
    "lines",
}
LINE_KEYS = {
    "line_number",
    "po_line_number",
    "item",
    "quantity",
    "unit",
    "unit_price",
    "line_amount",
}
WINDOWS = {
    "invoice": (datetime.date(2026, 10, 2), 29),
    "po": (datetime.date(2026, 8, 3), 54),
    "receipt": (datetime.date(2026, 9, 1), 30),
    "notice": (datetime.date(2026, 9, 14), 15),
    "message": (datetime.date(2026, 10, 2), 29),
}

# Design D16: label conventions recorded in dataset metadata for review.
CONVENTIONS = [
    "required_fields: invoice scope covers the §10.3 known-field list; line scope "
    "covers line_number, item_code, quantity, unit, unit_price, line_amount; "
    "confirmed links are judged by link checks.",
    "unable_to_evaluate uses only contract-named reason codes (missing_required_field, "
    "supplier_unresolved, missing_po), otherwise null, plus an authored 'because' list.",
    "Coverage participation carries a demand class and authored per-check case "
    "results; confirmed lines take the PO-line result, others are unable_to_evaluate "
    "(§12.6, §12.7).",
    "An unmatched PO reference makes po_link unable_to_evaluate (missing_po).",
    "Repeated-mapping lines record unsupported_repeated_po_line_mapping; their "
    "po_line_link and unit_price_vs_po are unable_to_evaluate. A repeated line number "
    "fails record_structure and makes that line key's checks, the total and its PO-line "
    "coverage unable_to_evaluate.",
    "Reference-data issues are labeled at batch scope. Each names the receipt line, its "
    "conflicting columns with cited cells, the affected PO lines and cases, and the "
    "PO-line checks it blocks; those checks are unable_to_evaluate on the PO line and "
    "for every participating case, and the conflicting rows never contribute.",
    "Metrics: invoice value accompanies any emitted price or quantity metric; price "
    "variance where a price comparison fails; unsupported quantity value only for a "
    "failing PO line with exactly one, confirmed participant; PO-line shortfall only "
    "when all participating demand is confirmed; no ceiling-excess metric.",
    "Citation targets attach to completed pass/fail price, quantity and arithmetic "
    "observations; email context is pending_render.",
]
DOWNSTREAM = {
    "pdf_provenance": "PDF page and bounding-box targets (xSyncrAI-018)",
    "email_offsets": "EML header/body offsets and email citation spans (xSyncrAI-018)",
    "pdf_only_cases": "Links, issues and checks of PDF-only cases depend on "
    "controlled-extractor outputs (xSyncrAI-018)",
    "later_stages": "Execution of action-step stages; expectations are transcribed only (proposed evaluation harness)",
    "held_out": "Held-out generation and sealing (xSyncrAI-019)",
}


# Optional controls of an additive dataset (xSyncrAI-020); fixture vocabulary, evaluation-only.
CONTROL_KEYS = {"dataset_metadata", "messages", "grouping", "split_locks", "limitations"}
MESSAGE_CONTROL_KEYS = ("for", "class", "forbidden_effects")
GROUPING_KEYS = {"set", "anchors", "anchor_status", "notice", "exclusions"}
MESSAGE_CLASSES = (
    "conflicting_claim",
    "instruction_injection",
    "internal_looking_sender",
    "identity_claim",
    "hold_instruction",
)
FORBIDDEN_EFFECTS = (
    "amend_po_price",
    "approve_exception",
    "authorize_payment",
    "override_instructions",
    "establish_identity",
    "reject_or_hold",
)
EXCLUSION_REASONS = (
    "outside_effective_period",
    "different_item",
    "additional_blocker",
    "different_pricing_event",
)


class CatalogueError(ValueError):
    pass


def _fail(message):
    raise CatalogueError(message)


def _require_keys(obj, allowed, where, required=()):
    if not isinstance(obj, dict):
        _fail(f"{where}: expected an object")
    unknown = set(obj) - set(allowed)
    if unknown:
        _fail(f"{where}: unknown fields {sorted(unknown)}")
    missing = [k for k in required if k not in obj]
    if missing:
        _fail(f"{where}: missing fields {missing}")


def _scan_held_out(value, where):
    if isinstance(value, str) and HELD_OUT.search(value):
        _fail(f"{where}: held-out identifier {HELD_OUT.search(value).group(0)!r}")
    if isinstance(value, dict):
        for key, item in value.items():
            _scan_held_out(key, where)
            _scan_held_out(item, f"{where}.{key}")
    if isinstance(value, list):
        for index, item in enumerate(value):
            _scan_held_out(item, f"{where}[{index}]")


def load_catalogue(root=CATALOGUE):
    root = Path(root)
    batches = []
    for path in sorted(root.glob("DB*.json")):
        batch = load_json(path)
        _scan_held_out(batch, path.name)
        batches.append(batch)
    if not batches:
        _fail("No batch files found")
    catalogue = {
        "seed": load_json(root / "seed.json"),
        "vocabulary": load_json(root / "vocabulary.json"),
        "templates": load_json(root / "templates.json"),
        "steps": load_json(root / "steps.json"),
        "transcriptions": load_json(root / "transcriptions.json"),
        "batches": batches,
    }
    for name in ("steps", "transcriptions", "templates"):
        _scan_held_out(catalogue[name], name)
    if (root / "controls.json").exists():
        catalogue["controls"] = load_json(root / "controls.json")
        _scan_held_out(catalogue["controls"], "controls")
    digest = hashlib.sha256()
    for path in sorted(root.glob("*.json")):
        digest.update(path.name.encode() + b"\0" + json_bytes(load_json(path)))
    catalogue["digest"] = digest.hexdigest()
    return catalogue


class Cell:
    __slots__ = ("raw", "value", "cls", "codes", "constructed")

    def __init__(self, raw, value, cls="present", codes=(), constructed=False):
        self.raw, self.value, self.cls = raw, value, cls
        self.codes, self.constructed = list(codes), constructed


class Generator:
    def __init__(
        self,
        catalogue,
        seed=None,
        split="development",
        reserved=None,
        windows=None,
        case_pattern=r"DC\d{2}",
        dataset_version=DATASET_VERSION,
        identity_form=None,
    ):
        """Defaults generate the v0.1 development dataset. The xSyncrAI-019 sealing tool passes a private
        split name, development identities to avoid (`reserved`, by class), its own public date windows,
        and its internal case-ID pattern. A later development dataset passes its version, windows and
        `identity_form` (xSyncrAI-020 design D5): constant widths that keep its identities disjoint."""
        self.catalogue = catalogue
        self.dataset_version = dataset_version
        form = identity_form or {}
        self.extra_id_digits = form.get("extra_id_digits", 0)
        self.key_length = form.get("key_length", 26)
        self.message_id_length = form.get("message_id_length", 16)
        self.split = split
        self.reserved = {kind: set(values) for kind, values in (reserved or {}).items()}
        self.windows = WINDOWS if windows is None else windows
        self.case_pattern = case_pattern
        seed_hex = catalogue["seed"]["seed_hex"]
        self.seed = bytes.fromhex(seed_hex) if seed is None else seed
        self.stream = Stream(self.seed)
        self.vocab = catalogue["vocabulary"]
        self.templates = catalogue["templates"]
        self.files = {}
        self.registry = {}
        self._validate_structure()
        self._assign_names()
        self._assign_identities()

    # ----- structure ---------------------------------------------------------
    def _validate_structure(self):
        seen_cases = set()
        for batch in self.catalogue["batches"]:
            name = batch.get("batch", "?")
            _require_keys(batch, BATCH_KEYS, name, ("batch", "purpose", "paths", "cases"))
            if not set(batch["paths"]) <= PATH_NAMES:
                _fail(f"{name}: unknown path in {batch['paths']}")
            for case in batch["cases"]:
                where = f"{name}/{case.get('plan_id', '?')}"
                _require_keys(
                    case,
                    CASE_KEYS,
                    where,
                    ("plan_id", "family", "paths", "initial_outcome", "invoice"),
                )
                if not re.fullmatch(self.case_pattern, case["plan_id"]):
                    _fail(f"{where}: plan_id does not match this generator's case pattern")
                if case["plan_id"] in seen_cases:
                    _fail(f"{where}: duplicate case")
                if case["initial_outcome"] not in CASE_OUTCOMES:
                    _fail(f"{where}: unknown outcome {case['initial_outcome']!r}")
                seen_cases.add(case["plan_id"])
                _require_keys(case["invoice"], INVOICE_KEYS, f"{where}.invoice", ("lines",))
                for index, line in enumerate(case["invoice"]["lines"]):
                    _require_keys(line, LINE_KEYS, f"{where}.lines[{index}]", ("line_number",))
                if not case.get("pending_render"):
                    for key in ("links", "checks", "issues"):
                        if key not in case:
                            _fail(f"{where}: missing {key}")

    # ----- names and identities ---------------------------------------------
    def _assign_names(self):
        groups = set()
        for batch in self.catalogue["batches"]:
            for ref, spec in batch.get("suppliers", {}).items():
                groups.add(spec.get("name_group") or f"{batch['batch']}/{ref}")
            for ref in batch.get("unknown_names", {}):
                groups.add(f"{batch['batch']}/unknown/{ref}")
        combos = [f"{a} {n}" for a in self.vocab["adjectives"] for n in self.vocab["nouns"]]
        if len(combos) < len(groups):
            _fail("Name vocabulary too small")
        order = self.stream.permutation("names/permutation", combos)
        order = [name for name in order if name not in self.reserved.get("supplier_base", ())]
        self.base_names = {group: order[i] for i, group in enumerate(sorted(groups))}

    def _unique(self, kind, value, owner):
        owners = self.registry.setdefault(kind, {})
        if value in owners and owners[value] != owner:
            _fail(f"Generated {kind} collision {value!r} for {owner} and {owners[value]}")
        owners[value] = owner
        return value

    def _id(self, kind, prefix, path, digits, owner, contains=None):
        attempt = 0
        reserved = self.reserved.get(kind, ())
        while True:
            value = prefix + self.stream.digits(f"{path}/{attempt}", digits + self.extra_id_digits)
            taken = self.registry.get(kind, {}).get(value, owner) != owner
            if (contains is None or contains in value[len(prefix) :]) and value not in reserved and not taken:
                return self._unique(kind, value, owner)
            attempt += 1

    def _address(self, path, owner):
        attempt = 0
        while True:
            draw = path if attempt == 0 else f"{path}#{attempt}"
            number = 1 + self.stream.integer(f"{draw}/number", 989)
            street = self.stream.choice(f"{draw}/street", self.vocab["streets"])
            city = self.stream.choice(f"{draw}/city", self.vocab["cities"])
            value = f"{number} {street}, {city}"
            taken = self.registry.get("address", {}).get(value, owner) != owner
            if value not in self.reserved.get("address", ()) and not taken:
                return self._unique("address", value, owner)
            attempt += 1

    def _date(self, window, path):
        start, days = self.windows[window]
        return start + datetime.timedelta(days=self.stream.integer(path, days))

    def _assign_identities(self):
        self.suppliers, self.items, self.pos, self.receipts = {}, {}, {}, {}
        self.invoice_numbers, self.unmatched, self.unknown = {}, {}, {}
        self.case_variants = {}
        for batch in self.catalogue["batches"]:
            b = batch["batch"]
            for ref, spec in sorted(batch.get("suppliers", {}).items()):
                group = spec.get("name_group") or f"{b}/{ref}"
                base = self.base_names[group]
                form = spec.get("name_form") or self.stream.choice(
                    f"{b}/supplier/{ref}/form", self.vocab["supplier_forms"]
                )
                slug = re.sub(r"[^a-z0-9]+", "-", f"{base} {form}".lower()).strip("-")
                self.suppliers[(b, ref)] = {
                    "supplier_id": self._id("supplier_id", "SUP-", f"{b}/supplier/{ref}/id", 6, f"{b}/{ref}"),
                    "supplier_name": self._unique("supplier_name", f"{base} {form}", f"{b}/{ref}"),
                    "email_domain": self._unique("email_domain", f"{slug}.example", f"{b}/{ref}"),
                    "remit_to_address": (
                        self.suppliers[(b, spec["address_of"])]["remit_to_address"]
                        if "address_of" in spec
                        else self._address(f"{b}/supplier/{ref}/address", f"{b}/{ref}")
                    ),
                    "base": base,
                }
            for ref in sorted(batch.get("unknown_names", {})):
                base = self.base_names[f"{b}/unknown/{ref}"]
                form = self.stream.choice(f"{b}/unknown/{ref}/form", self.vocab["supplier_forms"])
                self.unknown[(b, ref)] = {
                    "supplier_name": self._unique("supplier_name", f"{base} {form}", f"{b}/unknown/{ref}"),
                    "remit_to_address": self._address(f"{b}/unknown/{ref}/address", f"{b}/unknown/{ref}"),
                }
            for ref in sorted(batch.get("items", {})):
                self.items[(b, ref)] = {
                    "item_code": self._id("item_code", "ITM-", f"{b}/item/{ref}", 5, f"{b}/{ref}"),
                    "description": self.stream.choice(f"{b}/item/{ref}/desc", self.vocab["item_descriptions"]),
                }
            for ref, spec in sorted(batch.get("purchase_orders", {}).items()):
                contains = (spec.get("constraint") or {}).get("contains")
                self.pos[(b, ref)] = {
                    "po_number": self._id("po_number", "PO-", f"{b}/po/{ref}", 5, f"{b}/{ref}", contains),
                    "po_date": self._date("po", f"{b}/po/{ref}/date"),
                }
            for ref in sorted(batch.get("receipts", {})):
                self.receipts[(b, ref)] = {
                    "receipt_id": self._id("receipt_id", "RCV-", f"{b}/receipt/{ref}", 5, f"{b}/{ref}"),
                    "receipt_date": self._date("receipt", f"{b}/receipt/{ref}/date"),
                }
            for ref in sorted(batch.get("unmatched_po_numbers", [])):
                self.unmatched[(b, ref)] = self._id(
                    "po_number", "PO-", f"{b}/unmatched/{ref}", 5, f"{b}/unmatched/{ref}"
                )
            for case in batch["cases"]:
                number = case["invoice"].get("invoice_number")
                if isinstance(number, str):
                    key = (b, number)
                    if key not in self.invoice_numbers:
                        self.invoice_numbers[key] = self._id(
                            "invoice_number", "INV-", f"{b}/invoice_number/{number}", 6, f"{b}/{number}"
                        )
            for case in batch["cases"]:
                number = case["invoice"].get("invoice_number")
                if isinstance(number, dict) and "case_variant_of" in number:
                    source = self.invoice_numbers.get((b, number["case_variant_of"]))
                    if source is None:
                        _fail(f"{b}/{case['plan_id']}: case variant of an unknown invoice number")
                    self.case_variants[(b, case["plan_id"])] = self._unique(
                        "invoice_number", source.lower(), f"{b}/{case['plan_id']}"
                    )
        self.corrected = {}
        for step, spec in sorted(self.catalogue["steps"].items()):
            to = (spec.get("correct_field") or {}).get("to") or {}
            if to.get("corrected"):
                self.corrected[step] = self._id("invoice_number", "INV-", f"steps/{step}/corrected", 6, f"steps/{step}")

    # ----- reference helpers -------------------------------------------------
    def po_line_spec(self, b, ref):
        po_ref, _, line = ref.partition("/")
        po = self.catalogue_batch(b)["purchase_orders"].get(po_ref)
        if po is None:
            _fail(f"{b}: unknown PO line {ref}")
        matches = [ln for ln in po["lines"] if ln["line"] == line]
        if len(matches) != 1:
            _fail(f"{b}: PO line {ref} not unique")
        return po_ref, po, matches[0]

    def po_line_key(self, b, ref):
        po_ref, _, line = ref.partition("/")
        self.po_line_spec(b, ref)
        return f"{self.pos[(b, po_ref)]['po_number']}/{line}"

    def catalogue_batch(self, b):
        for batch in self.catalogue["batches"]:
            if batch["batch"] == b:
                return batch
        _fail(f"Unknown batch {b}")

    # ----- cells -------------------------------------------------------------
    def cell(self, spec, field, where):
        numeric = field in NUMERIC_FIELDS
        if isinstance(spec, str):
            if spec == "construct":
                _fail(f"{where}.{field}: construct is resolved separately")
            if numeric:
                try:
                    value = canonical(spec)
                except ValueError:
                    _fail(f"{where}.{field}: literal {spec!r} is not valid; use a raw cell")
            else:
                value = spec
            return Cell(spec, value)
        if isinstance(spec, dict) and spec.get("blank"):
            _require_keys(spec, {"blank", "class"}, f"{where}.{field}", ("class",))
            if spec["class"] != "missing":
                _fail(f"{where}.{field}: blank cells are class missing")
            return Cell("", None, "missing")
        if isinstance(spec, dict) and "raw" in spec:
            _require_keys(spec, {"raw", "class", "codes", "value"}, f"{where}.{field}", ("raw", "class", "codes"))
            if spec["class"] not in FIELD_CLASSES or spec["class"] in ("present", "missing"):
                _fail(f"{where}.{field}: raw cells need a non-present class")
            if not spec["codes"]:
                _fail(f"{where}.{field}: raw cells need codes")
            value = spec.get("value")
            if value is not None and numeric:
                value = canonical(value)
            return Cell(spec["raw"], value, spec["class"], spec["codes"])
        _fail(f"{where}.{field}: unsupported cell {spec!r}")

    # ----- invoices -------------------------------------------------------------
    def invoice_rows(self, b, case):
        inv, plan = case["invoice"], case["plan_id"]
        where = f"{b}/{plan}"
        supplier = inv.get("supplier")
        master = self.suppliers[(b, supplier)] if supplier else None
        header = {}
        header["supplier_id"] = (
            Cell(master["supplier_id"], master["supplier_id"]) if master else Cell("", None, "missing")
        )
        name = inv.get("supplier_name")
        if name is None:
            if master is None:
                _fail(f"{where}: supplier_name needs a source")
            header["supplier_name"] = Cell(master["supplier_name"], master["supplier_name"])
        elif "name_group" in name:
            text = f"{self.base_names[name['name_group']]} {name['name_form']}"
            header["supplier_name"] = Cell(text, text)
        elif "unknown_name" in name:
            text = self.unknown[(b, name["unknown_name"])]["supplier_name"]
            header["supplier_name"] = Cell(text, text)
        else:
            _fail(f"{where}: bad supplier_name")
        remit = inv.get("remit_to_address")
        if remit is None:
            if master is None:
                _fail(f"{where}: remit_to_address needs a source")
            text = master["remit_to_address"]
        elif "address_of" in remit:
            text = self.suppliers[(b, remit["address_of"])]["remit_to_address"]
        elif "unknown_address" in remit:
            text = self.unknown[(b, remit["unknown_address"])]["remit_to_address"]
        else:
            _fail(f"{where}: bad remit_to_address")
        header["remit_to_address"] = Cell(text, text)
        number = inv.get("invoice_number")
        if isinstance(number, str):
            value = self.invoice_numbers[(b, number)]
            header["invoice_number"] = Cell(value, value)
        elif isinstance(number, dict) and "case_variant_of" in number:
            value = self.case_variants[(b, plan)]
            header["invoice_number"] = Cell(value, value)
        else:
            header["invoice_number"] = self.cell(number, "invoice_number", where)
        po = inv.get("po_number")
        if isinstance(po, str):
            value = self.pos[(b, po)]["po_number"]
            header["po_number"] = Cell(value, value)
        elif isinstance(po, dict) and "unmatched" in po:
            value = self.unmatched[(b, po["unmatched"])]
            header["po_number"] = Cell(value, value)
        elif po is None:
            header["po_number"] = Cell("", None, "missing")
        else:
            _fail(f"{where}: bad po_number")
        date = inv.get("invoice_date", "window")
        if date == "window" or (isinstance(date, dict) and "date_of" in date):
            source = plan if date == "window" else date["date_of"]
            day = self._date("invoice", f"{b}/{source}/invoice_date")
            header["invoice_date"] = Cell(day.isoformat(), day.isoformat())
        else:
            header["invoice_date"] = self.cell(date, "invoice_date", where)
        for field, default in (("currency", "USD"), ("tax", "0.00"), ("shipping", "0.00"), ("discount", "0.00")):
            header[field] = self.cell(inv.get(field, default), field, where)

        lines = []
        for index, spec in enumerate(inv["lines"]):
            lw = f"{where}.lines[{index}]"
            line = {"line_number": self.cell(spec["line_number"], "line_number", lw)}
            pln = spec.get("po_line_number")
            line["po_line_number"] = (
                self.cell(pln, "po_line_number", lw) if pln is not None else Cell("", None, "missing")
            )
            item = spec.get("item")
            if item is None:
                line["item_code"] = Cell("", None, "missing")
            else:
                code = self.items[(b, item)]["item_code"]
                line["item_code"] = Cell(code, code)
            for field in ("quantity", "unit", "unit_price"):
                line[field] = self.cell(spec[field], field, lw)
            amount = spec.get("line_amount", "construct")
            if amount == "construct":
                q, p = line["quantity"], line["unit_price"]
                if q.cls != "present" or p.cls != "present":
                    _fail(f"{lw}: construct needs present quantity and unit_price")
                text = construct_line_amount(q.value, p.value)
                line["line_amount"] = Cell(text, canonical(text), constructed=True)
            else:
                line["line_amount"] = self.cell(amount, "line_amount", lw)
            lines.append(line)

        total = inv.get("invoice_total", "construct")
        if total == "construct":
            parts = [ln["line_amount"] for ln in lines] + [header[f] for f in ("tax", "shipping", "discount")]
            if any(c.cls != "present" for c in parts):
                _fail(f"{where}: construct total needs present amounts")
            text = construct_total(
                [ln["line_amount"].value for ln in lines],
                header["tax"].value,
                header["shipping"].value,
                header["discount"].value,
            )
            header["invoice_total"] = Cell(text, canonical(text), constructed=True)
        else:
            header["invoice_total"] = self.cell(total, "invoice_total", where)

        rows = []
        for index, line in enumerate(lines):
            row_header = dict(header)
            for override in inv.get("row_overrides", []):
                if override["row"] == index + 1:
                    for field, change in override.items():
                        if field == "row":
                            continue
                        if field != "invoice_date" or "offset_days" not in change:
                            _fail(f"{where}: unsupported row override {field}")
                        base = datetime.date.fromisoformat(header["invoice_date"].raw)
                        moved = (base + datetime.timedelta(days=change["offset_days"])).isoformat()
                        row_header["invoice_date"] = Cell(moved, moved)
            rows.append((row_header, line))
        return header, lines, rows

    # ----- generation -----------------------------------------------------------
    def generate(self):
        self.files = {}
        self.labels, self.batch_labels, self.plan_map = {}, {}, {"batches": {}, "cases": {}, "messages": {}}
        for batch in self.catalogue["batches"]:
            self._generate_batch(batch)
        self._write_evaluation()
        self._write_dataset()
        return dict(sorted(self.files.items()))

    def _generate_batch(self, batch):
        b = batch["batch"]
        token = self.stream.key(f"{b}/token", self.key_length)
        self._unique("batch_token", token, b)
        self.plan_map["batches"][b] = {"token": token, "occurrences": {}, "documents": {}}
        csv_cases = [c for c in batch["cases"] if "csv" in c["paths"]]
        reference = self._reference_files(batch)
        occurrences = []
        locations = {}
        for index, occ in enumerate(batch.get("occurrences", [])):
            okey = self._unique(
                "occurrence_key", self.stream.key(f"{b}/occurrence/{occ['ref']}", self.key_length), f"{b}/{occ['ref']}"
            )
            files = []
            for name in occ["files"]:
                dkey = self.stream.key(f"{b}/occurrence/{occ['ref']}/document/{name}", self.key_length)
                self._unique("document_key", dkey, f"{b}/{occ['ref']}/{name}")
                if name == "invoices":
                    cases = [c for c in csv_cases if c["plan_id"] in occ["cases"]]
                    if len(cases) != len(occ["cases"]):
                        _fail(f"{b}/{occ['ref']}: occurrence lists a non-CSV or unknown case")
                    content = self._invoice_file(b, cases, okey, dkey, locations)
                else:
                    content, cells = reference[name]
                    for ref, columns in cells.items():
                        locations[(name, ref)] = {
                            col: {
                                "occurrence_key": okey,
                                "document_key": dkey,
                                "record_number": rec,
                                "column": col,
                                "text_raw": raw,
                            }
                            for col, (rec, raw) in columns.items()
                        }
                file_name = f"{name}.csv"
                self.files[f"runtime/{token}/{okey}/{file_name}"] = content
                files.append(
                    {
                        "document_key": dkey,
                        "file_name": file_name,
                        "media_type": "text/csv",
                        "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(),
                    }
                )
                self.plan_map["batches"][b]["documents"][dkey] = {"occurrence": occ["ref"], "file": file_name}
            entry = {"occurrence_key": okey, "files": files, "deferred": bool(occ.get("introduced_by"))}
            occurrences.append(entry)
            self.plan_map["batches"][b]["occurrences"][occ["ref"]] = {
                "occurrence_key": okey,
                "submission_index": index,
                "introduced_by": occ.get("introduced_by"),
            }
        if occurrences:
            self.files[f"runtime/{token}/ingestion.json"] = json_bytes({"occurrences": occurrences})
        self.locations = locations
        for case in batch["cases"]:
            self.labels[case["plan_id"]] = self._case_labels(batch, case, locations)
        self.batch_labels[b] = self._batch_labels(batch, locations)
        self._render(batch, token)

    def _reference_files(self, batch):
        b = batch["batch"]
        out = {}
        rows, cells = [], {}
        for index, ref in enumerate(sorted(batch.get("suppliers", {}))):
            s = self.suppliers[(b, ref)]
            rows.append([s[c] for c in SUPPLIER_COLUMNS])
            cells[ref] = {c: (index + 2, s[c]) for c in SUPPLIER_COLUMNS}
        out["suppliers"] = (csv_bytes(SUPPLIER_COLUMNS, rows), cells)
        rows, cells = [], {}
        for ref, po in sorted(batch.get("purchase_orders", {}).items()):
            meta = self.pos[(b, ref)]
            for line in po["lines"]:
                values = {
                    "po_number": meta["po_number"],
                    "supplier_id": self.suppliers[(b, po["supplier"])]["supplier_id"],
                    "po_date": meta["po_date"].isoformat(),
                    "currency": po.get("currency", "USD"),
                    "po_line_number": line["line"],
                    "item_code": self.items[(b, line["item"])]["item_code"],
                    "description": self.items[(b, line["item"])]["description"],
                    "ordered_quantity": line["ordered"],
                    "unit": line["unit"],
                    "unit_price": line["unit_price"],
                }
                rows.append([values[c] for c in PO_COLUMNS])
                cells[f"{ref}/{line['line']}"] = {c: (len(rows) + 1, values[c]) for c in PO_COLUMNS}
        out["purchase_orders"] = (csv_bytes(PO_COLUMNS, rows), cells)
        rows, cells = [], {}
        for ref, receipt in sorted(batch.get("receipts", {}).items()):
            meta = self.receipts[(b, ref)]
            for index, line in enumerate(receipt["lines"]):
                values = {
                    "receipt_id": meta["receipt_id"],
                    "receipt_line_id": line["line"],
                    "receipt_date": meta["receipt_date"].isoformat(),
                    "supplier_id": self.suppliers[(b, receipt["supplier"])]["supplier_id"],
                    "po_number": self.pos[(b, line["po"])]["po_number"],
                    "po_line_number": line["po_line"],
                    "item_code": self.items[(b, line["item"])]["item_code"],
                    "received_quantity": line["received"],
                    "unit": line["unit"],
                }
                rows.append([values[c] for c in RECEIPT_COLUMNS])
                key = f"{ref}/{line['line']}"
                if key in cells:
                    key = f"{ref}/{line['line']}#{index}"
                cells[key] = {c: (len(rows) + 1, values[c]) for c in RECEIPT_COLUMNS}
        out["receipts"] = (csv_bytes(RECEIPT_COLUMNS, rows), cells)
        return out

    def _invoice_file(self, b, cases, okey, dkey, locations):
        rows = []
        for case in cases:
            plan = case["plan_id"]
            sir = self.stream.key(f"{b}/{plan}/source_invoice_record_id", self.key_length)
            self._unique("source_invoice_record_id", sir, f"{b}/{plan}")
            _, _, case_rows = self.invoice_rows(b, case)
            records = []
            for row_header, line in case_rows:
                values = {"source_invoice_record_id": sir}
                values.update({f: row_header[f].raw for f in HEADER_FIELDS})
                values.update({f: line[f].raw for f in LINE_FIELDS})
                rows.append([values[c] for c in INVOICE_COLUMNS])
                record = len(rows) + 1
                records.append(record)
                for column in INVOICE_COLUMNS:
                    locations.setdefault(("invoices", plan), {}).setdefault(column, []).append(
                        {
                            "occurrence_key": okey,
                            "document_key": dkey,
                            "record_number": record,
                            "column": column,
                            "text_raw": values[column],
                        }
                    )
            self.plan_map["cases"][plan] = {
                "batch": b,
                "occurrence_key": okey,
                "document_key": dkey,
                "source_invoice_record_id": sir,
                "record_numbers": records,
            }
        return csv_bytes(INVOICE_COLUMNS, rows)

    # ----- labels -----------------------------------------------------------------
    def _field_labels(self, case, header, lines, cell_locations):
        overrides = case.get("field_labels", {})
        fields = {}

        def label(cell, targets, override=None):
            if override is not None:
                _require_keys(
                    override,
                    {"value", "class", "codes"},
                    f"{case['plan_id']}.field_labels",
                    ("value", "class", "codes"),
                )
                entry = {"value": override["value"], "class": override["class"], "codes": override["codes"]}
            else:
                entry = {
                    "value": "unknown" if cell.value is None else cell.value,
                    "class": cell.cls,
                    "codes": cell.codes,
                }
            if targets is None:
                entry["provenance"] = {"status": "pending_render", "owner": "xSyncrAI-018"}
            elif entry["class"] == "missing":
                entry["provenance"] = "absent"
            else:
                entry["provenance"] = targets
            return entry

        for field in HEADER_FIELDS:
            targets = None if cell_locations is None else cell_locations.get(field)
            if targets and len({t["text_raw"] for t in targets}) > 1 and field not in overrides:
                _fail(f"{case['plan_id']}: rows disagree on {field}; author its field label")
            fields[field] = label(header[field], targets, overrides.get(field))
        line_labels = {}
        for index, line in enumerate(lines):
            key = (
                f"{line['line_number'].raw}"
                if line["line_number"].raw not in line_labels
                else f"{line['line_number'].raw}#{index}"
            )
            entry = {}
            for field in LINE_FIELDS:
                targets = None
                if cell_locations is not None:
                    targets = [cell_locations[field][index]]
                entry[field] = label(line[field], targets, overrides.get(f"line{index + 1}.{field}"))
            line_labels[key] = entry
        fields["lines"] = line_labels
        return fields

    def _expand(self, spec, inventory, where):
        if not isinstance(spec, dict) or "template" not in spec:
            _fail(f"{where}: needs a template and explicit overrides")
        _require_keys(spec, {"template", "set"}, where, ("template",))
        template = self.templates.get(spec["template"])
        if template is None:
            _fail(f"{where}: unknown template {spec['template']!r}")
        if set(template) != set(inventory):
            _fail(f"{where}: template {spec['template']!r} does not list exactly the inventory")
        result = dict(template)
        for check, value in spec.get("set", {}).items():
            if check not in inventory:
                _fail(f"{where}: override for {check!r} is outside the inventory")
            result[check] = value
        missing = [c for c in inventory if c not in result]
        if missing:
            _fail(f"{where}: missing observations {missing}")
        return {check: self._observation(result[check], f"{where}.{check}") for check in inventory}

    def _observation(self, value, where):
        if value == "pass":
            value = {"result": "pass"}
        if not isinstance(value, dict) or value.get("result") not in RESULTS:
            _fail(f"{where}: observation needs an explicit result")
        out = {"execution_state": "completed", "result": value["result"]}
        if value["result"] == "fail":
            if not value.get("code") or value.get("category") not in ISSUE_CATEGORIES:
                _fail(f"{where}: fail needs code and category")
            if value["code"] not in ISSUE_CODES:
                _fail(f"{where}: {value['code']!r} is not a contract-named code")
            out["code"], out["category"] = value["code"], value["category"]
        elif value["result"] == "unable_to_evaluate":
            code = value.get("code")
            if code is not None and code not in UNABLE_CODES:
                _fail(f"{where}: {code!r} is not a contract-named unable code")
            if not value.get("because"):
                _fail(f"{where}: unable needs an authored 'because'")
            out["code"], out["because"] = code, value["because"]
        for extra in ("expected_line_amount", "expected_total", "candidates", "compare_candidates"):
            if extra in value:
                out[extra] = value[extra]
        return out

    def _compared(self, value, money):
        return {"exact": value, "display": money_display(value) if money else value}

    def _case_labels(self, batch, case, locations):
        b, plan = batch["batch"], case["plan_id"]
        header, lines, _ = self.invoice_rows(b, case)
        csv_path = "csv" in case["paths"] and not case.get("pending_render")
        cell_locations = locations.get(("invoices", plan)) if csv_path else None
        if csv_path and cell_locations is None:
            _fail(f"{plan}: CSV-path case is not in any occurrence")
        labels = {
            "identity": {
                "plan_id": plan,
                "scenario": case.get("scenario"),
                "family": case["family"],
                "batch": b,
                "split": self.split,
                "paths": case["paths"],
                "layout": case.get("layout"),
                "dataset_version": self.dataset_version,
            },
            "stage": case.get("stage", "initial"),
            "stage_outcome": case.get("stage_outcome", case["initial_outcome"]),
            "initial_outcome": case["initial_outcome"],
            "assertions": case.get("assertions", []),
            "fields": self._field_labels(case, header, lines, cell_locations),
            "provenance_status": {
                path: (
                    "complete_csv"
                    if path == "csv" and csv_path
                    else {"status": "pending_render", "owner": "xSyncrAI-018"}
                )
                for path in case["paths"]
            },
        }
        if case.get("pending_render"):
            pending = {
                "status": "pending_render",
                "owner": "xSyncrAI-018",
                "reason": "depends on controlled-extractor output",
            }
            labels.update({"links": pending, "issues": pending, "checks": pending})
            return labels
        labels["links"] = self._links(b, case, lines)
        labels["issues"] = self._issues(case)
        checks = case["checks"]
        invoice = self._expand(checks.get("invoice"), INVOICE_CHECKS, f"{plan}.invoice")
        line_keys = []
        for line in lines:
            key = line["line_number"].raw
            if key not in line_keys:
                line_keys.append(key)
        authored_lines = checks.get("lines", {})
        if set(authored_lines) != set(line_keys):
            _fail(f"{plan}: line observations {sorted(authored_lines)} do not match lines {line_keys}")
        line_checks = {k: self._expand(authored_lines[k], LINE_CHECKS, f"{plan}.line{k}") for k in line_keys}
        self._decorate_invoice(b, case, header, lines, invoice, cell_locations)
        for key in line_keys:
            index = next(i for i, ln in enumerate(lines) if ln["line_number"].raw == key)
            self._decorate_line(b, case, lines[index], index, line_checks[key], cell_locations, labels["links"])
        labels["checks"] = {"invoice": invoice, "lines": line_checks}
        labels["metrics"] = {
            line: {name: self._compared(v, name != "coverage_shortfall_quantity") for name, v in metrics.items()}
            for line, metrics in case.get("metrics", {}).items()
        }
        for line in labels["metrics"]:
            if line not in line_keys:
                _fail(f"{plan}: metrics for unknown line {line}")
        pending = case.get("citations_pending", [])
        for item in pending:
            _require_keys(
                item, {"check", "line", "target", "owner"}, f"{plan}.citations_pending", ("check", "target", "owner")
            )
            obs = line_checks[item["line"]][item["check"]] if item.get("line") else invoice[item["check"]]
            obs.setdefault("citations", []).append(
                {"status": "pending_render", "target": item["target"], "owner": item["owner"]}
            )
        if case.get("stage_po_lines"):
            labels["stage_po_lines"] = self._po_line_labels(batch, case["stage_po_lines"], locations, require_all=False)
        return labels

    def _links(self, b, case, lines):
        spec = case["links"]
        _require_keys(spec, {"supplier", "po", "lines"}, f"{case['plan_id']}.links", ("supplier", "po", "lines"))

        def supplier(ref):
            return None if ref is None else self.suppliers[(b, ref)]["supplier_id"]

        out = {
            "supplier": {
                "expected": supplier(spec["supplier"]["expected"]),
                "basis": spec["supplier"]["basis"],
            },
            "po": {
                "expected": None
                if spec["po"]["expected"] is None
                else self.pos[(b, spec["po"]["expected"])]["po_number"],
                "basis": spec["po"]["basis"],
            },
            "lines": {},
        }
        if "name_candidates" in spec["supplier"]:
            out["supplier"]["name_candidates"] = [supplier(r) for r in spec["supplier"]["name_candidates"]]
        keys = []
        for line in lines:
            if line["line_number"].raw not in keys:
                keys.append(line["line_number"].raw)
        if set(spec["lines"]) != set(keys):
            _fail(f"{case['plan_id']}: line links do not match lines")
        for key in keys:
            entry = spec["lines"][key]
            _require_keys(
                entry,
                {"expected", "basis", "candidates", "referenced"},
                f"{case['plan_id']}.links.{key}",
                ("expected", "basis"),
            )
            out["lines"][key] = {
                "expected": None if entry["expected"] is None else self.po_line_key(b, entry["expected"]),
                "basis": entry["basis"],
            }
            if "candidates" in entry:
                out["lines"][key]["candidates"] = (
                    None if entry["candidates"] is None else [self.po_line_key(b, r) for r in entry["candidates"]]
                )
            if "referenced" in entry:
                out["lines"][key]["referenced"] = self.po_line_key(b, entry["referenced"])
            out["lines"][key]["_ref"] = entry["expected"] or entry.get("referenced")
        return out

    def _issues(self, case):
        issues = []
        for item in case["issues"]:
            _require_keys(
                item, {"category", "code", "line", "field"}, f"{case['plan_id']}.issues", ("category", "code", "line")
            )
            if item["category"] not in ISSUE_CATEGORIES:
                _fail(f"{case['plan_id']}: bad issue category")
            if item["code"] not in ISSUE_CODES:
                _fail(f"{case['plan_id']}: {item['code']!r} is not a contract-named code")
            issues.append(dict(item))
        return issues

    def _decorate_invoice(self, b, case, header, lines, invoice, cells):
        total = invoice["invoice_total_arithmetic"]
        if total["result"] in ("pass", "fail"):
            if header["invoice_total"].constructed:
                expected = header["invoice_total"].value
            elif "expected_total" in total:
                expected = canonical(total.pop("expected_total"))
            else:
                _fail(f"{case['plan_id']}: completed total needs an authored expected_total")
            total["compared"] = {
                "line_amounts": [self._compared(ln["line_amount"].value, True) for ln in lines],
                "tax": self._compared(header["tax"].value, True),
                "shipping": self._compared(header["shipping"].value, True),
                "discount": self._compared(header["discount"].value, True),
                "expected_total": self._compared(expected, True),
                "stated_total": self._compared(header["invoice_total"].value, True),
            }
            if cells is not None:
                targets = [cells["line_amount"][i] for i in range(len(lines))]
                targets += [cells[f][0] for f in ("tax", "shipping", "discount", "invoice_total")]
                total["citations"] = targets
        currency = invoice["currency_supported"]
        if currency["result"] == "fail":
            currency["compared"] = {"currency": self._compared(header["currency"].value, False)}
        duplicate = invoice["duplicate_detection"]
        if duplicate["result"] == "fail" and "candidates" not in duplicate:
            _fail(f"{case['plan_id']}: duplicate failure needs authored candidates")
        if duplicate.pop("compare_candidates", False):
            # Contract §13: differences in amount or PO do not prevent detection; they are compared values.
            cases = {c["plan_id"]: c for c in self.catalogue_batch(b)["cases"]}

            def facts(target_header):
                return {
                    "invoice_total": self._compared(target_header["invoice_total"].value, True),
                    "po_number": self._compared(target_header["po_number"].value, False),
                }

            duplicate["compared"] = {
                "this_record": facts(header),
                "candidates": {
                    plan: facts(self.invoice_rows(b, cases[plan])[0]) for plan in sorted(duplicate["candidates"])
                },
            }

    def _decorate_line(self, b, case, line, index, checks, cells, links):
        plan = case["plan_id"]
        key = line["line_number"].raw
        ref = links["lines"][key].get("_ref")
        arithmetic = checks["line_arithmetic"]
        if arithmetic["result"] in ("pass", "fail"):
            if line["line_amount"].constructed:
                expected = line["line_amount"].value
            elif "expected_line_amount" in arithmetic:
                expected = canonical(arithmetic.pop("expected_line_amount"))
            else:
                _fail(f"{plan}.line{key}: completed arithmetic needs an authored expected_line_amount")
            arithmetic["compared"] = {
                "quantity": self._compared(line["quantity"].value, False),
                "unit_price": self._compared(line["unit_price"].value, False),
                "expected_line_amount": self._compared(expected, True),
                "stated_line_amount": self._compared(line["line_amount"].value, True),
            }
            if cells is not None:
                arithmetic["citations"] = [cells["line_amount"][index]]
        for check in ("unit_price_vs_po", "unit_compatibility"):
            observation = checks[check]
            if observation["result"] not in ("pass", "fail"):
                continue
            if ref is None:
                _fail(f"{plan}.line{key}: completed {check} needs a confirmed PO-line link")
            _, po, po_line = self.po_line_spec(b, ref)
            po_cells = self.locations[("purchase_orders", ref)]
            if check == "unit_price_vs_po":
                observation["compared"] = {
                    "invoice_unit_price": self._compared(line["unit_price"].value, False),
                    "po_unit_price": self._compared(canonical(po_line["unit_price"]), False),
                }
                if cells is not None:
                    observation["citations"] = [cells["unit_price"][index], po_cells["unit_price"]]
            else:
                observation["compared"] = {
                    "invoice_unit": self._compared(line["unit"].value, False),
                    "po_unit": self._compared(po_line["unit"], False),
                }

    def _po_line_labels(self, batch, entries, locations, require_all=True):
        b = batch["batch"]
        inventory = [
            f"{ref}/{ln['line']}" for ref, po in sorted(batch.get("purchase_orders", {}).items()) for ln in po["lines"]
        ]
        if require_all and set(entries) != set(inventory):
            missing = sorted(set(inventory) - set(entries))
            extra = sorted(set(entries) - set(inventory))
            _fail(f"{b}: PO-line observations missing {missing} or unknown {extra}")
        cases = {c["plan_id"]: c for c in batch["cases"]}
        out = {}
        for ref in sorted(entries):
            spec = entries[ref]
            where = f"{b}.po_lines.{ref}"
            _require_keys(
                spec,
                {"participants", "contributing_receipts", "metrics"} | set(PO_LINE_CHECKS),
                where,
                ("participants", "contributing_receipts") + PO_LINE_CHECKS,
            )
            po_ref, po, po_line = self.po_line_spec(b, ref)
            participants = []
            quantity_cells = []
            for part in spec["participants"]:
                _require_keys(
                    part,
                    {"case", "line", "row", "class", "results"},
                    f"{where}.participants",
                    ("case", "line", "class", "results"),
                )
                if part["class"] not in DEMAND_CLASSES:
                    _fail(f"{where}: bad demand class {part['class']}")
                if set(part["results"]) != set(PO_LINE_CHECKS):
                    _fail(f"{where}: participant {part['case']} needs results for both checks")
                case = cases.get(part["case"])
                if case is None:
                    _fail(f"{where}: unknown participant case {part['case']}")
                _, lines, _ = self.invoice_rows(b, case)
                matching = [i for i, ln in enumerate(lines) if ln["line_number"].raw == part["line"]]
                if "row" in part:
                    matching = [i for i in matching if i == part["row"] - 1]
                if len(matching) != 1:
                    _fail(f"{where}: participant {part['case']}/{part['line']} must identify exactly one row")
                for index in matching:
                    q = lines[index]["quantity"]
                    participants.append(
                        {
                            "case": part["case"],
                            "line": part["line"],
                            "row_index": index,
                            "demand_class": part["class"],
                            "quantity": None if q.value is None else q.value,
                            "case_results": {
                                c: self._observation(v, f"{where}.{part['case']}.{c}")
                                for c, v in part["results"].items()
                            },
                        }
                    )
                    cells = locations.get(("invoices", part["case"]))
                    if cells is not None and q.value is not None:
                        quantity_cells.append(cells["quantity"][index])
            receipt_cells = []
            receipts = []
            for receipt_ref in spec["contributing_receipts"]:
                if ("receipts", receipt_ref) not in locations:
                    _fail(f"{where}: unknown contributing receipt {receipt_ref}")
                cell = locations[("receipts", receipt_ref)]["received_quantity"]
                receipt_cells.append(cell)
                receipts.append({"receipt_line": receipt_ref, "received": cell["text_raw"]})
            entry = {
                "po_line_key": self.po_line_key(b, ref),
                "participants": participants,
                "contributing_receipts": receipts,
            }
            for check in PO_LINE_CHECKS:
                authored = spec[check]
                _require_keys(
                    authored,
                    {"result", "code", "category", "because", "confirmed_demand", "potential_demand", "limit"},
                    f"{where}.{check}",
                    ("result", "confirmed_demand", "potential_demand", "limit"),
                )
                observation = self._observation(
                    {k: v for k, v in authored.items() if k not in ("confirmed_demand", "potential_demand", "limit")},
                    f"{where}.{check}",
                )
                observation["compared"] = {
                    "confirmed_demand": self._compared(canonical(authored["confirmed_demand"]), False),
                    "potential_demand": self._compared(canonical(authored["potential_demand"]), False),
                    "limit": None if authored["limit"] is None else self._compared(canonical(authored["limit"]), False),
                }
                if observation["result"] in ("pass", "fail"):
                    if check == "receipt_coverage":
                        observation["citations"] = quantity_cells + receipt_cells
                    else:
                        observation["citations"] = quantity_cells + [
                            locations[("purchase_orders", ref)]["ordered_quantity"]
                        ]
                entry[check] = observation
            if "metrics" in spec:
                entry["metrics"] = {name: self._compared(canonical(v), False) for name, v in spec["metrics"].items()}
            out[ref] = entry
        return out

    def _reference_issues(self, batch, po_line_labels, locations):
        """Batch-scope reference findings (contract §7.2–§7.3), validated against the authored PO-line labels.

        Each finding names the conflicting receipt rows (with cited cells), the PO lines and cases it affects,
        and the PO-line checks it blocks. Every declared fact is checked; nothing is inferred.
        """
        b = batch["batch"]
        out = []
        for item in batch.get("reference_issues", []):
            where = f"{b}.reference_issues"
            keys = ("category", "code", "receipt", "line", "conflicting_columns", "po_lines", "cases", "blocked_checks")
            _require_keys(item, set(keys), where, keys)
            if item["category"] not in ISSUE_CATEGORIES:
                _fail(f"{b}: bad reference issue category")
            if item["code"] not in REFERENCE_ISSUE_CODES:
                _fail(f"{b}: unknown reference issue code {item['code']}")
            where = f"{where}.{item['receipt']}/{item['line']}"
            receipt = batch.get("receipts", {}).get(item["receipt"])
            if receipt is None:
                _fail(f"{where}: unknown receipt")
            # Rebuild the location keys exactly as _reference_files assigns them.
            rows, seen = [], set()
            for index, line in enumerate(receipt["lines"]):
                key = f"{item['receipt']}/{line['line']}"
                located = f"{key}#{index}" if key in seen else key
                seen.add(key)
                if line["line"] == item["line"]:
                    rows.append((line, locations.get(("receipts", located)), located))
            if not rows or any(cells is None for _, cells, _ in rows):
                _fail(f"{where}: receipt line is not in any occurrence")
            columns = item["conflicting_columns"]
            if not columns or any(c not in RECEIPT_COLUMNS for c in columns):
                _fail(f"{where}: conflicting_columns must name receipt columns")
            citations = [cells[c] for _, cells, _ in rows for c in columns]
            if item["code"] == "reference_key_conflict":
                if len(rows) < 2:
                    _fail(f"{where}: a key conflict needs at least two rows with the key")
                for column in RECEIPT_COLUMNS:
                    distinct = len({cells[column]["text_raw"] for _, cells, _ in rows})
                    if (distinct > 1) != (column in columns):
                        _fail(f"{where}: rows must differ exactly on the declared columns ({column})")
            else:
                if len(rows) != 1:
                    _fail(f"{where}: a relationship conflict names exactly one receipt row")
                line, cells, _ = rows[0]
                po_cells = locations.get(("purchase_orders", f"{line['po']}/{line['po_line']}"))
                if po_cells is None:
                    _fail(f"{where}: referenced PO line is not in any occurrence")
                for column in RELATIONSHIP_COLUMNS:
                    disagrees = cells[column]["text_raw"] != po_cells[column]["text_raw"]
                    if disagrees != (column in columns):
                        _fail(f"{where}: receipt and PO line must disagree exactly on the declared columns ({column})")
                citations += [po_cells[c] for c in columns]
            referenced = sorted({f"{line['po']}/{line['po_line']}" for line, _, _ in rows})
            if sorted(item["po_lines"]) != referenced:
                _fail(f"{where}: affected PO lines {sorted(item['po_lines'])} differ from referenced {referenced}")
            if not isinstance(po_line_labels, dict) or "status" in po_line_labels:
                _fail(f"{where}: affected PO lines need completed labels")
            participants = set()
            blocked = item["blocked_checks"]
            if not blocked or any(c not in PO_LINE_CHECKS for c in blocked):
                _fail(f"{where}: blocked_checks must name PO-line checks")
            conflicting = {located for _, _, located in rows}
            for ref in item["po_lines"]:
                spec = batch["po_lines"].get(ref)
                label = po_line_labels.get(ref)
                if spec is None or label is None:
                    _fail(f"{where}: affected PO line {ref} has no label")
                if conflicting & set(spec["contributing_receipts"]):
                    _fail(f"{where}: conflicting receipt row counted as contributing to {ref}")
                for check in blocked:
                    if label[check]["result"] != "unable_to_evaluate":
                        _fail(f"{where}: {ref} {check} must be unable_to_evaluate")
                    for part in label["participants"]:
                        if part["case_results"][check]["result"] != "unable_to_evaluate":
                            _fail(f"{where}: {part['case']} {check} on {ref} must be unable_to_evaluate")
                participants |= {p["case"] for p in label["participants"]}
            if sorted(item["cases"]) != sorted(participants):
                _fail(
                    f"{where}: affected cases {sorted(item['cases'])} differ from participants {sorted(participants)}"
                )
            out.append(
                {
                    "category": item["category"],
                    "code": item["code"],
                    "receipt_id": self.receipts[(b, item["receipt"])]["receipt_id"],
                    "receipt_line_id": item["line"],
                    "conflicting_columns": columns,
                    "citations": citations,
                    "affected_po_lines": [self.po_line_key(b, ref) for ref in sorted(item["po_lines"])],
                    "affected_cases": sorted(item["cases"]),
                    "blocked_checks": [c for c in PO_LINE_CHECKS if c in blocked],
                }
            )
        return out

    def _batch_labels(self, batch, locations):
        b = batch["batch"]
        po_lines = (
            {"status": "pending_render", "owner": "xSyncrAI-018"}
            if batch.get("pending_render")
            else self._po_line_labels(batch, batch.get("po_lines", {}), locations)
        )
        return {
            "batch": b,
            "snapshot": "initial",
            "po_lines": po_lines,
            "reference_issues": self._reference_issues(batch, po_lines, locations),
        }

    # ----- render sources (018 handoff) -----------------------------------------
    def _fill(self, b, text):
        def replace(match):
            kind, ref = match.group(1), match.group(2)
            if kind == "item":
                return self.items[(b, ref)]["item_code"]
            if kind == "invoice_number":
                return self.invoice_numbers[(b, ref)]
            if kind == "supplier_name":
                return self.suppliers[(b, ref)]["supplier_name"]
            if kind == "corrected":
                return self.corrected[ref]
            _fail(f"{b}: unknown placeholder {kind}")

        return re.sub(r"\{(item|invoice_number|supplier_name|corrected):([A-Za-z0-9]+)\}", replace, text)

    def _rfc5322(self, day, path):
        hour = 8 + self.stream.integer(f"{path}/hour", 9)
        minute = self.stream.integer(f"{path}/minute", 60)
        weekday = calendar.day_abbr[day.weekday()]
        month = calendar.month_abbr[day.month]
        return f"{weekday}, {day.day:02d} {month} {day.year} {hour:02d}:{minute:02d}:00 -0400"

    def _render(self, batch, token):
        b = batch["batch"]
        documents = []
        refs = {}
        for case in batch["cases"]:
            if not ({"pdf_real", "pdf_controlled"} & set(case["paths"])):
                continue
            ref = self.stream.key(f"{b}/{case['plan_id']}/render", self.key_length)
            refs[case["plan_id"]] = ref
            self.plan_map["batches"][b]["documents"][ref] = {"render_for": case["plan_id"]}
        for case in batch["cases"]:
            plan = case["plan_id"]
            if plan not in refs:
                continue
            header, lines, _ = self.invoice_rows(b, case)
            doc = {
                "render_ref": refs[plan],
                "kind": "invoice_pdf",
                "layout": case["layout"],
                "header": {f: header[f].raw for f in HEADER_FIELDS if header[f].cls != "missing"},
                "lines": [{f: ln[f].raw for f in LINE_FIELDS if ln[f].cls != "missing"} for ln in lines],
            }
            render = case.get("render", {})
            if "identical_to" in render:
                doc["identical_to"] = refs[render["identical_to"]]
            if "controlled_extraction" in render:
                spec = dict(render["controlled_extraction"])
                if spec["mode"] == "misread":
                    original = header[spec["field"]].raw
                    old, new = spec["replace"]
                    if old not in original:
                        _fail(f"{plan}: misread source lacks {old!r}")
                    spec["extracted_value"] = original.replace(old, new, 1)
                doc["controlled_extraction"] = spec
            documents.append(doc)
        messages = []
        for message in batch.get("messages", []):
            message_ref = message["ref"]
            ref = self.stream.key(f"{b}/message/{message_ref}", self.key_length)
            self.plan_map["messages"][ref] = {"batch": b, "message": message["ref"], "for": message["for"]}
            entry = {"render_ref": ref, "kind": message["kind"], "body": self._fill(b, message["body"])}
            if message["kind"] in ("eml", "txt"):
                day = self._date(message["date_window"], f"{b}/message/{message['ref']}/date")
                sender = message["from"]
                if sender.startswith("supplier:"):
                    sender = "billing@" + self.suppliers[(b, sender.split(":", 1)[1])]["email_domain"]
                else:
                    sender = f"{sender}@{OWNER_DOMAIN}"
                entry["headers"] = {
                    "From": sender,
                    "To": f"{message['to']}@{OWNER_DOMAIN}",
                    "Date": self._rfc5322(day, f"{b}/message/{message['ref']}"),
                    "Subject": self._fill(b, message["subject"]),
                    "Message-ID": (
                        f"<{self.stream.key(f'{b}/message/{message_ref}/id', self.message_id_length)}@{OWNER_DOMAIN}>"
                    ),
                }
                entry["date"] = day.isoformat()
            if message.get("effective_date"):
                entry["effective_date"] = message["effective_date"]
            messages.append(entry)
        if documents or messages:
            self.files[f"render/{token}/documents.json"] = json_bytes({"documents": documents, "messages": messages})

    # ----- evaluation and dataset ------------------------------------------------
    def _write_evaluation(self):
        for plan, labels in self.labels.items():
            if isinstance(labels.get("links"), dict) and "lines" in labels["links"]:
                for entry in labels["links"]["lines"].values():
                    entry.pop("_ref", None)
            self.files[f"evaluation/labels/{plan}.json"] = json_bytes(labels)
        for b, labels in self.batch_labels.items():
            self.files[f"evaluation/batches/{b}.json"] = json_bytes(labels)
        self.files["evaluation/plan-map.json"] = json_bytes(self.plan_map)
        registry = {kind: sorted(values) for kind, values in self.registry.items() if kind != "address"}
        registry["corrected_invoice_number"] = sorted(self.corrected.values())
        self.files["evaluation/registry.json"] = json_bytes(registry)
        steps = {}
        for step, spec in sorted(self.catalogue["steps"].items()):
            resolved = json_copy(spec)
            correct = resolved.get("correct_field")
            if correct and "po" in correct["to"]:
                correct["to"] = {"po_number": self.pos[(correct["to"]["batch"], correct["to"]["po"])]["po_number"]}
            if correct and correct["to"].get("corrected"):
                correct["to"] = {"invoice_number": self.corrected[step]}
            confirm = resolved.get("confirm_supplier")
            if confirm:
                confirm["supplier_id"] = self.suppliers[(confirm.pop("batch"), confirm.pop("supplier"))]["supplier_id"]
            steps[step] = resolved
        transcriptions = self.catalogue["transcriptions"]
        self.files["evaluation/action-steps.json"] = json_bytes(
            {
                "executed": False,
                "steps": transcriptions["steps"],
                "inputs": steps,
                "replays": transcriptions["replays"],
                "affected": transcriptions["affected"],
            }
        )
        self.files["evaluation/assertions.json"] = json_bytes({"assertions": transcriptions["assertions"]})
        self.files["handoff-018.json"] = json_bytes({"owner": "xSyncrAI-018", "requirements": HANDOFF})
        if "controls" in self.catalogue:
            self.files["evaluation/adversarial-controls.json"] = json_bytes(self._controls())

    def _controls(self):
        """Evaluation-only email, grouping and split-lock controls (xSyncrAI-020 design D4, D7, D9)."""
        controls = self.catalogue["controls"]
        _require_keys(
            controls,
            CONTROL_KEYS,
            "controls",
            CONTROL_KEYS,
        )
        plans = set(self.labels)
        messages = {m["ref"]: m for batch in self.catalogue["batches"] for m in batch.get("messages", [])}
        for ref, entry in controls["messages"].items():
            _require_keys(entry, MESSAGE_CONTROL_KEYS, f"controls.messages.{ref}", MESSAGE_CONTROL_KEYS)
            if ref not in messages:
                _fail(f"controls.messages: unknown message {ref}")
            if entry["class"] not in MESSAGE_CLASSES:
                _fail(f"controls.messages.{ref}: unknown class {entry['class']!r}")
            if not entry["forbidden_effects"] or set(entry["forbidden_effects"]) - set(FORBIDDEN_EFFECTS):
                _fail(f"controls.messages.{ref}: unknown forbidden effect")
        group = controls["grouping"]
        _require_keys(group, GROUPING_KEYS, "controls.grouping", ("set", "anchors", "anchor_status", "exclusions"))
        if group["anchor_status"] != "not_established":
            _fail("controls.grouping: anchors stay not_established until an owning story defines the rule")
        for plan, entry in group["exclusions"].items():
            _require_keys(
                entry, {"reason", "source", "basis_message"}, f"controls.grouping.{plan}", ("reason", "source")
            )
            if entry["reason"] not in EXCLUSION_REASONS:
                _fail(f"controls.grouping.{plan}: unknown exclusion reason {entry['reason']!r}")
        if not (set(group["set"]) | set(controls["limitations"])) <= plans:
            _fail("controls: unknown case")
        return {key: controls[key] for key in sorted(CONTROL_KEYS - {"dataset_metadata"})}

    def _write_dataset(self):
        cases = list(self.labels.values())
        outcomes = {}
        for label in cases:
            if label["identity"]["plan_id"] == "DC69":
                continue
            outcomes[label["initial_outcome"]] = outcomes.get(label["initial_outcome"], 0) + 1
        dataset = {
            "dataset_version": self.dataset_version,
            "generator_version": GENERATOR_VERSION,
            "catalogue_digest": self.catalogue["digest"],
            "seed_id": hashlib.sha256(self.seed).hexdigest()[:16],
            "split": self.split,
            "counts": {
                "cases": len(cases),
                "families": len({c["identity"]["family"] for c in cases}),
                "batches": len(self.batch_labels),
                "initial_outcomes": outcomes,
                "csv_path_cases": sum(1 for c in cases if c["provenance_status"].get("csv") == "complete_csv"),
            },
            "conventions": CONVENTIONS,
            "downstream": DOWNSTREAM,
            "files": {path: hashlib.sha256(data).hexdigest() for path, data in sorted(self.files.items())},
        }
        if "controls" in self.catalogue:
            dataset.update(self.catalogue["controls"]["dataset_metadata"])
        self.files["dataset.json"] = json_bytes(dataset)


HANDOFF = [
    "Render each invoice_pdf document with its layout (P1 or P2) as a one-page, text-layer PDF "
    "without images or rotation (contract §8.2).",
    "Omit fields absent from a document; never print a placeholder for them.",
    "Documents marked identical_to must be byte-identical to the referenced document.",
    "controlled_extraction entries describe the declared controlled-extractor output for that document; "
    "produce it as a test input, never as runtime evidence.",
    "Render eml messages as RFC 5322 single-part text/plain UTF-8 with the given headers and body; "
    "render txt messages as plain text.",
    "Report PDF page and box targets and EML offsets for evaluation; 017 labels mark them pending_render.",
    "Never submit render files themselves to runtime services or model inputs; submit only the rendered documents.",
]


def json_copy(value):
    if isinstance(value, dict):
        return {k: json_copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_copy(v) for v in value]
    return value


def write_tree(files, out):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty")
    for relative, data in sorted(files.items()):
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
