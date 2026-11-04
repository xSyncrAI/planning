"""Render stage: verified 017 output in, documents, plans, targets and completed labels out.

Design R2-R10. Nothing here evaluates a reconciliation rule: controlled-path expectations are
authored in the overlay catalogue and built by 017's fail-closed label builder; every other
expectation is the 017 label with only provenance and citation targets remapped.
"""

import copy
import hashlib
import json
import re
from pathlib import Path

from synthetic import DATASET_VERSION
from synthetic.build import Generator, load_catalogue
from synthetic.render import RENDERER_VERSION
from synthetic.render.documents import (
    canonical_eml_body,
    eml_bytes,
    eml_header_values,
    pdf_bytes,
    txt_bytes,
)
from synthetic.render.layout import invoice_placements, rounded, supporting_placements
from synthetic.stream import Stream
from synthetic.writers import load_json

PACKAGE = Path(__file__).resolve().parent
OVERLAY = PACKAGE / "catalog" / DATASET_VERSION / "development" / "pdf_controlled.json"
GOLDEN_017 = PACKAGE.parent / "golden" / f"{DATASET_VERSION}-development.json"
OWNER = "xSyncrAI-018"

# Where each 017 message joins an existing ingestion (design R4, approved revisions).
#   initial: the batch's initial occurrence, before initial analyses (CSV run and PDF run)
#   with_step: the occurrence that step already ingests (AS10 carries DC69 and its supporting PDF)
MESSAGE_PLACEMENT = {
    "E04": ("initial", None),
    "E10": ("initial", None),
    "D69": ("with_step", "AS10"),
    "F01": ("initial", None),
}
ROLES = {"eml": "email_evidence", "document": "supporting_evidence", "txt": "unsupported_control"}
FILE_NAMES = {"document": "document.pdf", "txt": "statement.txt"}
MEDIA = {".csv": "text/csv", ".pdf": "application/pdf", ".eml": "message/rfc822", ".txt": "text/plain"}
# Evidence spans cited by labels and steps (design R8; contract §9 example for the notice).
EVIDENCE_SPANS = {
    "E04": lambda body: re.search(r"\$\d+\.\d{2}", body).group(0),
    "E10": lambda body: body.split(". ")[0] + ".",
}
EMAIL_HEADERS = ("From", "To", "Date", "Subject", "Message-ID")


class Profile:
    """What differs between the development render and the xSyncrAI-019 sealed render (design D3).

    The default is the development profile: 017 golden verification, the DB4/DB16 overlay, the
    development message placement, spans, notice and step evidence. Only `synthetic.heldout`
    constructs another profile; the public render CLI always uses the default.
    """

    def __init__(
        self,
        name="development",
        verify=None,
        overlay=OVERLAY,
        placement=None,
        spans=None,
        notice="E04",
        step_evidence="development",
        generator_kwargs=None,
        golden=GOLDEN_017,
        notice_targets=None,
        conventions=None,
    ):
        self.name = name
        self.golden = golden
        self.notice_targets = notice_targets
        self.conventions = conventions
        self.verify = verify or verify_source
        self.overlay = overlay
        self.placement = MESSAGE_PLACEMENT if placement is None else placement
        self.spans = EVIDENCE_SPANS if spans is None else spans
        self.notice = notice
        self.step_evidence = step_evidence
        self.generator_kwargs = generator_kwargs or {}


INTAKE_HANDOFF = [
    "Only invoice documents create invoice cases. Supporting-evidence PDFs, email evidence and unsupported "
    "controls ingested in the same occurrence must not become additional invoice cases.",
    "A non-invoice PDF without an invoice layout is evidence for review steps; classify it without "
    "extracting invoice fields from it.",
    "EML messages are context evidence; their headers confer no identity or authority (contract §6.5).",
    "TXT files are an unsupported layout in fixture v0.1 and are never parsed evidence (contract §8.4).",
    "Document roles and expected classifications are evaluation-only; they are never sent to runtime.",
]


class RenderError(Exception):
    pass


def _check_floats(value, where="$", in_boxes=False):
    if isinstance(value, float):
        if not in_boxes:
            raise TypeError(f"Float at {where}; only bboxes may hold numbers with fractions")
        if round(value, 3) != value:
            raise TypeError(f"Box coordinate at {where} has more than 3 decimals")
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_floats(item, f"{where}.{key}", in_boxes or key == "bboxes")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_floats(item, f"{where}[{index}]", in_boxes)


def json_bytes(value) -> bytes:
    """017 canonical JSON (sorted, two-space indent, UTF-8, LF) with box coordinates as 3-decimal numbers."""
    _check_floats(value)
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def _fail(message):
    raise RenderError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


# ----- source (design R2) -----------------------------------------------------------------------
def source_digests(source: Path):
    return {p.relative_to(source).as_posix(): _sha(p.read_bytes()) for p in sorted(source.rglob("*")) if p.is_file()}


def verify_source(source: Path, golden_path=None, catalogue_root=None):
    """Refuse anything but the exact, golden-verified 017 development output of the selected dataset."""
    source = Path(source)
    if not source.is_dir():
        _fail(f"missing 017 output directory {source}")
    golden = json.loads((golden_path or GOLDEN_017).read_text())
    actual = source_digests(source)
    problems = []
    for path in sorted(set(golden["files"]) | set(actual)):
        if path not in actual:
            problems.append(f"missing {path}")
        elif path not in golden["files"]:
            problems.append(f"unexpected {path}")
        elif golden["files"][path] != actual[path]:
            problems.append(f"changed {path}")
    if problems:
        _fail("017 source does not verify against its golden digests: " + "; ".join(problems))
    dataset = json.loads((source / "dataset.json").read_text())
    if dataset.get("split") != "development":
        _fail("only the development split can be rendered")
    catalogue = load_catalogue(catalogue_root) if catalogue_root else load_catalogue()
    if not catalogue["digest"] == dataset["catalogue_digest"] == golden.get("catalogue_digest"):
        _fail("committed 017 catalogue differs from the verified source")
    return catalogue, dataset, golden


class Source:
    def __init__(self, root: Path, profile=None):
        self.root = Path(root)
        self.profile = profile or Profile()
        self.catalogue, self.dataset, self.golden = self.profile.verify(self.root)
        if self.dataset.get("split") != self.profile.name:
            _fail("the source split differs from the render profile")
        self.plan_map = self.json("evaluation/plan-map.json")
        self.registry = self.json("evaluation/registry.json")
        self.handoff = self.json("handoff-018.json")
        self.labels = {
            p.stem: json.loads(p.read_text()) for p in sorted((self.root / "evaluation/labels").glob("*.json"))
        }
        self.batches = {
            p.stem: json.loads(p.read_text()) for p in sorted((self.root / "evaluation/batches").glob("*.json"))
        }
        self.renders = {}
        for b, entry in self.plan_map["batches"].items():
            path = self.root / "render" / entry["token"] / "documents.json"
            if path.exists():
                self.renders[b] = json.loads(path.read_text())

    def json(self, rel):
        return json.loads((self.root / rel).read_text())

    def bytes(self, rel):
        return (self.root / rel).read_bytes()

    def ingestion(self, b):
        token = self.plan_map["batches"][b]["token"]
        return self.json(f"runtime/{token}/ingestion.json")["occurrences"]


# ----- the renderer ------------------------------------------------------------------------------
class Renderer:
    def __init__(self, source: Source):
        self.src = source
        self.stream = Stream(bytes.fromhex(source.catalogue["seed"]["seed_hex"]))
        self.profile = source.profile
        self.injected = {}
        self.base = Generator(copy.deepcopy(source.catalogue), **self.profile.generator_kwargs)
        self.base.generate()  # deterministic; used for display-only descriptions and as a cross-check
        self.descriptions = {v["item_code"]: v["description"] for v in self.base.items.values()}
        self.files = {}
        self.used = set(source.registry["occurrence_key"]) | set(source.registry["document_key"])
        self.used |= {r for b in source.plan_map["batches"].values() for r in b["documents"]}
        self.used |= set(source.plan_map["messages"])
        self.plan_map = {"batches": {}, "cases": {}, "messages": {}}
        self.targets = {}
        self.pdf_cache = {}
        self.case_targets = {}
        self.ledger = []

    # ----- keys (design R3) ---------------------------------------------------------------------
    def key(self, path):
        value = self.stream.key(f"render/{path}", self.base.key_length)
        if value in self.used:
            _fail(f"render key collision at {path}")
        self.used.add(value)
        return value

    # ----- documents ----------------------------------------------------------------------------
    def _messages(self, b):
        out = {}
        for message in self.src.renders.get(b, {}).get("messages", []):
            meta = self.src.plan_map["messages"][message["render_ref"]]
            out[meta["message"]] = (message, meta)
        return out

    def _invoice_pdf(self, b, document):
        ref = document["render_ref"]
        if ref in self.pdf_cache:
            return self.pdf_cache[ref]
        placements = invoice_placements(document, self.descriptions)
        if "identical_to" in document:
            twin = next(d for d in self.src.renders[b]["documents"] if d["render_ref"] == document["identical_to"])
            if (twin["header"], twin["lines"], twin["layout"]) != (
                document["header"],
                document["lines"],
                document["layout"],
            ):
                _fail(f"document {ref} is declared identical to {twin['render_ref']} but its content differs")
            data, _ = self._invoice_pdf(b, twin)
            result = (data, placements)
        else:
            result = (pdf_bytes(placements, "Invoice"), placements)
        self.pdf_cache[ref] = result
        return result

    # ----- targets ------------------------------------------------------------------------------
    @staticmethod
    def _pdf_target(okey, dkey, placement, start=0, end=None):
        text = placement.text[start : len(placement.text) if end is None else end]
        return {
            "occurrence_key": okey,
            "document_key": dkey,
            "page": 1,
            "text_raw": text,
            "text_normalized": " ".join(text.split()),
            "bboxes": [rounded(placement.box(start, end))],
        }

    def _invoice_targets(self, okey, dkey, document, placements):
        header = {
            f: "absent"
            for f in (
                "invoice_number",
                "supplier_id",
                "supplier_name",
                "remit_to_address",
                "po_number",
                "invoice_date",
                "currency",
                "tax",
                "shipping",
                "discount",
                "invoice_total",
            )
        }
        rows = [
            {
                f: "absent"
                for f in ("line_number", "po_line_number", "item_code", "quantity", "unit", "unit_price", "line_amount")
            }
            for _ in document["lines"]
        ]
        for placement in placements:
            if placement.target is None:
                continue
            target = self._pdf_target(okey, dkey, placement)
            if placement.target[0] == "header":
                header[placement.target[1]] = target
            else:
                rows[placement.target[1]][placement.target[2]] = target
        for field, value in header.items():
            if value != "absent" and field not in document["header"]:
                _fail(f"{dkey}: printed a value for omitted {field}")
            if value == "absent" and field in document["header"]:
                _fail(f"{dkey}: {field} present in source but not printed")
        return {
            "kind": "pdf",
            "layout": document["layout"],
            "occurrence_key": okey,
            "document_key": dkey,
            "header": header,
            "lines": rows,
        }

    def _eml_targets(self, okey, dkey, data, message_id):
        body = canonical_eml_body(data)
        headers = {}
        for name, value in eml_header_values(data):
            if name in EMAIL_HEADERS:
                headers[name] = {"occurrence_key": okey, "document_key": dkey, "header": name, "text_raw": value}
        spans = []
        if message_id in self.profile.spans:
            text = self.profile.spans[message_id](body)
            if body.count(text) != 1:
                _fail(f"{message_id}: evidence span is not unique")
            start = body.index(text)
            spans.append(
                {
                    "occurrence_key": okey,
                    "document_key": dkey,
                    "part": "body",
                    "char_start": start,
                    "char_end": start + len(text),
                    "text_raw": text,
                }
            )
        return {"kind": "eml", "occurrence_key": okey, "document_key": dkey, "headers": headers, "spans": spans}

    # ----- one document into an occurrence ------------------------------------------------------
    def _message_entry(self, b, message, meta, okey, dkey, token):
        kind = message["kind"]
        if kind == "eml":
            data, name = eml_bytes(message), None
        elif kind == "txt":
            data, name = txt_bytes(message), FILE_NAMES["txt"]
        elif kind == "document":
            placements = supporting_placements(message["body"])
            data, name = pdf_bytes(placements, "Document"), FILE_NAMES["document"]
        else:
            _fail(f"unknown message kind {kind}")
        if kind == "eml":
            self.targets[dkey] = self._eml_targets(okey, dkey, data, meta["message"])
        elif kind == "document":
            corrected = self.src.registry["corrected_invoice_number"]
            if len(corrected) != 1 or message["body"].count(corrected[0]) != 1:
                _fail("supporting document must show the corrected invoice number exactly once")
            start = message["body"].index(corrected[0])
            self.targets[dkey] = {
                "kind": "pdf",
                "occurrence_key": okey,
                "document_key": dkey,
                "evidence": [self._pdf_target(okey, dkey, placements[0], start, start + len(corrected[0]))],
            }
        return (
            data,
            name,
            {"role": ROLES[kind], "message": meta["message"], "for": meta["for"], "expected_invoice_cases": 0},
        )

    # ----- runs and plans (design R4) -----------------------------------------------------------
    def render(self):
        catalogue_batches = {b["batch"]: b for b in self.src.catalogue["batches"]}
        for b in sorted(catalogue_batches, key=lambda x: int(x[2:])):
            if b not in self.src.renders:
                continue
            batch = catalogue_batches[b]
            token = self.src.plan_map["batches"][b]["token"]
            entry = {"token": token, "runs": {}}
            messages = self._messages(b)
            documents = {d["render_ref"]: d for d in self.src.renders[b]["documents"]}
            pdf_cases = [c for c in batch["cases"] if {"pdf_real", "pdf_controlled"} & set(c["paths"])]
            if "csv" in batch["paths"] and messages:
                entry["runs"]["csv"] = self._csv_run(b, token, messages)
            if pdf_cases:
                path = "pdf_controlled" if "pdf_controlled" in pdf_cases[0]["paths"] else "pdf_real"
                entry["runs"]["pdf"] = self._pdf_run(b, token, path, pdf_cases, documents, messages)
            self.plan_map["batches"][b] = entry
        return self

    def _plan_file(self, token, run, occurrences):
        plan = {"occurrences": []}
        for occ in occurrences:
            plan["occurrences"].append(
                {
                    "occurrence_key": occ["occurrence_key"],
                    "deferred": occ["introduced_by"] is not None,
                    "files": [
                        {
                            "document_key": d["document_key"],
                            "file_name": d["file_name"],
                            "media_type": MEDIA[Path(d["file_name"]).suffix],
                            "bytes": len(d["data"]),
                            "sha256": _sha(d["data"]),
                        }
                        for d in occ["documents"]
                    ],
                }
            )
            for d in occ["documents"]:
                self.files[f"runtime/{token}/{occ['occurrence_key']}/{d['file_name']}"] = d["data"]
        self.files[f"runtime/{token}/plans/{run}.json"] = json_bytes(plan)

    def _evaluation_run(self, run_path, plan_rel, occurrences, supplements):
        return {
            "path": run_path,
            "plan": plan_rel,
            "supplements_017_plan": supplements,
            "occurrences": [
                {
                    "occurrence_key": occ["occurrence_key"],
                    "submission_index": index,
                    "introduced_by": occ["introduced_by"],
                    "source": occ["source"],
                    "documents": [{k: v for k, v in d.items() if k != "data"} for d in occ["documents"]],
                }
                for index, occ in enumerate(occurrences)
            ],
        }

    def _reference_doc(self, token, okey_017, dkey, name):
        return self.src.bytes(f"runtime/{token}/{okey_017}/{name}")

    def _csv_run(self, b, token, messages):
        """Supplemented CSV plan: 017 occurrences unchanged, evidence appended (design R4)."""
        occurrences = []
        meta_017 = self.src.plan_map["batches"][b]["occurrences"]
        by_key = {v["occurrence_key"]: (ref, v) for ref, v in meta_017.items()}
        for occ in self.src.ingestion(b):
            ref, meta = by_key[occ["occurrence_key"]]
            documents = []
            for f in occ["files"]:
                data = self._reference_doc(token, occ["occurrence_key"], f["document_key"], f["file_name"])
                if _sha(data) != f["sha256"] or len(data) != f["bytes"]:
                    _fail(f"{b}: 017 runtime file {f['file_name']} differs from its plan entry")
                role = "invoice_records" if f["file_name"] == "invoices.csv" else "reference_data"
                documents.append(
                    {
                        "document_key": f["document_key"],
                        "file_name": f["file_name"],
                        "role": role,
                        "source": "017",
                        "data": data,
                    }
                )
            appended = [
                (mid, message, mmeta)
                for mid, (message, mmeta) in sorted(messages.items())
                if self._placement_matches(mid, meta, ref)
            ]
            emails = 0
            for mid, message, mmeta in appended:
                dkey = message["render_ref"]
                data, name, info = self._message_entry(b, message, mmeta, occ["occurrence_key"], dkey, token)
                if name is None:
                    emails += 1
                    name = f"message-{emails}.eml"
                documents.append({"document_key": dkey, "file_name": name, "source": "018", "data": data, **info})
                self.plan_map["messages"].setdefault(mid, []).append(
                    {"run": "csv", "batch": b, "occurrence_key": occ["occurrence_key"], "document_key": dkey}
                )
            occurrences.append(
                {
                    "occurrence_key": occ["occurrence_key"],
                    "introduced_by": meta["introduced_by"],
                    "source": "017",
                    "documents": documents,
                }
            )
        rel = f"runtime/{token}/plans/csv.json"
        self._plan_file(token, "csv", occurrences)
        return self._evaluation_run("csv", rel, occurrences, supplements=True)

    def _placement_matches(self, message_id, occurrence_meta, occurrence_ref):
        where, step = self.profile.placement[message_id]
        if where == "initial":
            return occurrence_meta["introduced_by"] is None and occurrence_meta["submission_index"] == 0
        return occurrence_meta["introduced_by"] == step

    def _pdf_run(self, b, token, path, cases, documents, messages):
        occurrences = []
        meta_017 = self.src.plan_map["batches"][b]["occurrences"]
        initial_017 = next(o for o in self.src.ingestion(b) if not o["deferred"])
        reference = [f for f in initial_017["files"] if f["file_name"] != "invoices.csv"]
        if path == "pdf_controlled" and len(reference) == len(initial_017["files"]):
            # DB4/DB16: the 017 initial occurrence holds reference data only; reuse it unchanged.
            okey, source, docs = initial_017["occurrence_key"], "017", []
            for f in reference:
                docs.append(
                    {
                        "document_key": f["document_key"],
                        "file_name": f["file_name"],
                        "role": "reference_data",
                        "source": "017",
                        "data": self._reference_doc(token, okey, f["document_key"], f["file_name"]),
                    }
                )
        else:
            okey, source, docs = self.key(f"{b}/pdf/initial"), "018", []
            for f in reference:
                data = self._reference_doc(token, initial_017["occurrence_key"], f["document_key"], f["file_name"])
                docs.append(
                    {
                        "document_key": self.key(f"{b}/pdf/initial/{f['file_name']}"),
                        "file_name": f["file_name"],
                        "role": "reference_data",
                        "source": "018",
                        "copied_from": f["document_key"],
                        "data": data,
                    }
                )
        emails = 0
        initial_ref = next(r for r, m in meta_017.items() if m["submission_index"] == 0)
        for mid, (message, mmeta) in sorted(messages.items()):
            if not self._placement_matches(mid, meta_017[initial_ref], initial_ref) or message["kind"] != "eml":
                continue
            dkey = self.key(f"{b}/pdf/initial/{mid}")
            data, _, info = self._message_entry(b, message, mmeta, okey, dkey, token)
            emails += 1
            docs.append(
                {"document_key": dkey, "file_name": f"message-{emails}.eml", "source": "018", "data": data, **info}
            )
            self.plan_map["messages"].setdefault(mid, []).append(
                {"run": "pdf", "batch": b, "occurrence_key": okey, "document_key": dkey}
            )
        occurrences.append({"occurrence_key": okey, "introduced_by": None, "source": source, "documents": docs})
        for case in cases:
            plan = case["plan_id"]
            dkey = next(
                r for r, m in self.src.plan_map["batches"][b]["documents"].items() if m.get("render_for") == plan
            )
            document = documents[dkey]
            data, placements = self._invoice_pdf(b, document)
            pokey = self.key(f"{b}/pdf/{plan}")
            self.case_targets[plan] = self._invoice_targets(pokey, dkey, document, placements)
            self.targets[dkey] = self.case_targets[plan]
            occurrences.append(
                {
                    "occurrence_key": pokey,
                    "introduced_by": None,
                    "source": "018",
                    "documents": [
                        {
                            "document_key": dkey,
                            "file_name": "invoice.pdf",
                            "role": "invoice_document",
                            "for": plan,
                            "layout": document["layout"],
                            "expected_invoice_cases": 1,
                            "source": "018",
                            "data": data,
                        }
                    ],
                }
            )
            self.plan_map["cases"][plan] = {"path": path, "batch": b, "occurrence_key": pokey, "document_key": dkey}
            if "controlled_extraction" in document:
                self._controlled(token, plan, dkey, document, self.case_targets[plan])
        rel = f"runtime/{token}/plans/pdf.json"
        self._plan_file(token, "pdf", occurrences)
        return self._evaluation_run(path, rel, occurrences, supplements=False)

    # ----- controlled-extractor outputs and injected record (design R9, R10) --------------------
    def _controlled(self, token, plan, dkey, document, targets):
        spec = document["controlled_extraction"]

        def located(target):
            return {"page": target["page"], "bboxes": target["bboxes"]}

        fields = {f: {"value": t["text_raw"], **located(t)} for f, t in targets["header"].items() if t != "absent"}
        lines = [
            {f: {"value": t["text_raw"], **located(t)} for f, t in row.items() if t != "absent"}
            for row in targets["lines"]
        ]
        injected = []
        if spec["mode"] == "misread":
            field = spec["field"]
            source_target = targets["header"][field]
            if source_target == "absent":
                _fail(f"{plan}: injected field {field} is not printed")
            fields[field] = {"value": spec["extracted_value"], **located(source_target)}
            injected.append(
                {
                    "field": field,
                    "injected_value": spec["extracted_value"],
                    "source_target": source_target,
                    "replace": spec["replace"],
                }
            )
        elif spec["mode"] != "faithful":
            _fail(f"{plan}: unknown controlled mode {spec['mode']}")
        self.files[f"controlled/{token}/{dkey}.json"] = json_bytes(
            {"document_key": dkey, "pages": 1, "fields": fields, "lines": lines}
        )
        self.injected[plan] = {
            "mode": spec["mode"],
            "document_key": dkey,
            "injected": injected,
            "controlled_output": f"controlled/{token}/{dkey}.json",
            "suite": "recovery_control",
        }


# ----- labels (design R8, R9) and the ledger --------------------------------------------------------
PENDING = "pending_render"
SEMANTIC_DROP = {"provenance", "citations", "provenance_status"}


def pending_entries(value, pointer=""):
    if isinstance(value, dict):
        if value.get("status") == PENDING:
            yield pointer, value
            return
        for key, child in value.items():
            yield from pending_entries(child, f"{pointer}/{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from pending_entries(child, f"{pointer}/{index}")


def resolve(value, pointer):
    for part in pointer.split("/")[1:]:
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def semantic(value):
    """Projection that must be equal between a 017 label and its PDF-path label."""
    if isinstance(value, dict):
        return {k: semantic(v) for k, v in value.items() if k not in SEMANTIC_DROP}
    if isinstance(value, list):
        return [semantic(v) for v in value]
    return value


def _dedupe(items):
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


class Labeler:
    def __init__(self, renderer: Renderer):
        self.r = renderer
        self.src = renderer.src
        self.out = {}

    def _invoice_map(self, plan_map, plans):
        mapping = {}
        for plan in plans:
            case = plan_map["cases"][plan]
            for row, record in enumerate(case["record_numbers"]):
                mapping[(case["document_key"], record)] = (plan, row)
        return mapping

    def _remap(self, value, invoice_map, reference_map, notice, only_pending=False):
        if isinstance(value, list):
            return [self._remap(v, invoice_map, reference_map, notice, only_pending) for v in value]
        if not isinstance(value, dict):
            return value
        if value.get("status") == PENDING and "target" in value:
            span = notice.get(value["target"]) if self.r.profile.notice_targets is not None else notice
            if span is None:
                _fail(f"pending citation {value['target']} has no rendered evidence")
            return copy.deepcopy(span)
        if "document_key" in value and "record_number" in value:
            if only_pending:
                return value
            key = (value["document_key"], value["record_number"])
            if key in invoice_map:
                plan, row = invoice_map[key]
                targets = self.r.case_targets[plan]
                column = value["column"]
                target = targets["header"][column] if column in targets["header"] else targets["lines"][row][column]
                if target == "absent" or target["text_raw"] != value["text_raw"]:
                    _fail(f"{plan}: cited {column} {value['text_raw']!r} is not printed as such")
                return copy.deepcopy(target)
            if value["document_key"] in reference_map:
                return {**value, **reference_map[value["document_key"]]}
            _fail(f"citation to unknown document {value['document_key']}")
        out = {k: self._remap(v, invoice_map, reference_map, notice, only_pending) for k, v in value.items()}
        if isinstance(out.get("provenance"), list):
            out["provenance"] = _dedupe(out["provenance"])
        return out

    def _reference_map(self, run):
        mapping = {}
        initial = run["occurrences"][0]
        for d in initial["documents"]:
            if d["role"] == "reference_data":
                mapping[d.get("copied_from", d["document_key"])] = {
                    "occurrence_key": initial["occurrence_key"],
                    "document_key": d["document_key"],
                }
        return mapping

    def _notice(self, run):
        targets = self.r.profile.notice_targets
        if targets is not None:
            return {target: self._message_span(message, run) for target, message in targets.items()}
        notice = self.r.profile.notice
        entries = [e for e in self.r.plan_map["messages"].get(notice, []) if e["run"] == run] if notice else []
        if len(entries) != 1:
            return None
        return copy.deepcopy(self.r.targets[entries[0]["document_key"]]["spans"][0])

    def _message_span(self, message, run):
        entries = [e for e in self.r.plan_map["messages"].get(message, []) if e["run"] == run]
        if len(entries) != 1:
            return None
        return copy.deepcopy(self.r.targets[entries[0]["document_key"]]["spans"][0])

    def build(self):
        self._pdf_real()
        self._csv_completion()
        if self.r.profile.overlay is not None:
            self._controlled()
        self._ledger()
        if self.r.profile.step_evidence == "development":
            self._steps()
        elif self.r.profile.step_evidence:
            self.out["evaluation/step-evidence.json"] = self.r.profile.step_evidence(self.r)
        return self.out

    def _pdf_real(self):
        for b, entry in self.r.plan_map["batches"].items():
            run = entry["runs"].get("pdf")
            if run is None or run["path"] != "pdf_real":
                continue
            plans = [p for p, c in self.r.plan_map["cases"].items() if c["batch"] == b]
            invoice_map = self._invoice_map(self.src.plan_map, plans)
            reference_map = self._reference_map(run)
            notice = self._notice("pdf")
            for plan in plans:
                label = self._remap(self.src.labels[plan], invoice_map, reference_map, notice)
                label["provenance_status"] = {"pdf_real": "complete_pdf"}
                label["path"] = "pdf_real"
                if semantic(label) != semantic({**self.src.labels[plan], "path": "pdf_real"}):
                    _fail(f"{plan}: PDF-path label changed a settled 017 expectation")
                self.out[f"evaluation/labels/pdf_real/{plan}.json"] = label
            batch = self._remap(self.src.batches[b], invoice_map, reference_map, notice)
            batch["path"] = "pdf_real"
            self.out[f"evaluation/batches/pdf_real/{b}.json"] = batch

    def _csv_completion(self):
        for plan, label in self.src.labels.items():
            pending = [p for p, v in pending_entries(label.get("checks", {})) if "target" in v]
            if not pending:
                continue
            completed = self._remap(label, {}, {}, self._notice("csv"), only_pending=True)
            completed["path"] = "csv"
            if semantic(completed) != semantic({**label, "path": "csv"}):
                _fail(f"{plan}: CSV completion changed a settled 017 expectation")
            self.out[f"evaluation/labels/csv/{plan}.json"] = completed

    def overlay_catalogue(self):
        overlay = load_json(OVERLAY)
        catalogue = copy.deepcopy(self.src.catalogue)
        controlled = {}
        for file_batch, spec in overlay["batches"].items():
            name = f"DB{int(file_batch[2:])}"
            batch = next(b for b in catalogue["batches"] if b["batch"] == name)
            if not batch.get("pending_render"):
                _fail(f"{name}: overlay targets a batch whose 017 labels are already complete")
            plans = [c["plan_id"] for c in batch["cases"]]
            if sorted(spec["cases"]) != sorted(plans):
                _fail(f"{name}: overlay cases {sorted(spec['cases'])} differ from {sorted(plans)}")
            batch.pop("pending_render")
            batch["paths"] = ["csv"]
            batch["po_lines"] = spec["po_lines"]
            (occurrence,) = batch["occurrences"]
            occurrence["files"] = occurrence["files"] + ["invoices"]
            occurrence["cases"] = plans
            for case in batch["cases"]:
                authored = spec["cases"][case["plan_id"]]
                if not case.pop("pending_render", False):
                    _fail(f"{case['plan_id']}: overlay may only complete pending cases")
                controlled[case["plan_id"]] = case["paths"]
                case["paths"] = ["csv"]
                case.pop("render", None)
                for key in ("links", "checks", "issues"):
                    case[key] = authored[key]
            controlled[name] = None
        return catalogue, controlled

    def _controlled(self):
        catalogue, controlled = self.overlay_catalogue()
        generator = Generator(catalogue)
        generator.generate()
        for b in [k for k, v in controlled.items() if v is None]:
            ours, theirs = generator.plan_map["batches"][b], self.src.plan_map["batches"][b]
            if ours["occurrences"]["O1"]["occurrence_key"] != theirs["occurrences"]["O1"]["occurrence_key"]:
                _fail(f"{b}: transient build changed the reference occurrence key")
            for dkey, meta in theirs["documents"].items():
                if "file" in meta and ours["documents"].get(dkey) != meta:
                    _fail(f"{b}: transient build changed reference document {meta['file']}")
            run = self.r.plan_map["batches"][b]["runs"]["pdf"]
            plans = [p for p, c in self.r.plan_map["cases"].items() if c["batch"] == b]
            invoice_map = self._invoice_map(generator.plan_map, plans)
            reference_map = self._reference_map(run)
            for plan in plans:
                label = self._remap(generator.labels[plan], invoice_map, reference_map, None)
                label["identity"]["paths"] = controlled[plan]
                label["provenance_status"] = {"pdf_controlled": "complete_pdf"}
                label["path"] = "pdf_controlled"
                label["suite"] = "recovery_control"
                if label["initial_outcome"] != self.src.labels[plan]["initial_outcome"]:
                    _fail(f"{plan}: authored outcome differs from the manifest")
                settled = {
                    k: v
                    for k, v in self.src.labels[plan].items()
                    if k not in ("fields", "links", "issues", "checks", "provenance_status")
                }
                mine = {k: v for k, v in label.items() if k in settled}
                if semantic(mine) != semantic(settled):
                    _fail(f"{plan}: controlled build changed a settled 017 value")
                if semantic(label["fields"]) != semantic(self.src.labels[plan]["fields"]):
                    _fail(f"{plan}: controlled build changed source-document field truth")
                self.out[f"evaluation/labels/pdf_controlled/{plan}.json"] = label
            batch = self._remap(generator.batch_labels[b], invoice_map, reference_map, None)
            batch["path"] = "pdf_controlled"
            self.out[f"evaluation/batches/pdf_controlled/{b}.json"] = batch

    def _completed_file(self, rel, pointer):
        kind, name = rel.split("/")[1], Path(rel).stem
        if kind == "labels":
            if pointer.startswith("/provenance_status/"):
                path = pointer.split("/")[2]
                return f"evaluation/labels/{path}/{name}.json"
            if "/citations/" in pointer:
                return f"evaluation/labels/csv/{name}.json"
            return f"evaluation/labels/pdf_controlled/{name}.json"
        return f"evaluation/batches/pdf_controlled/{name}.json"

    def _ledger(self):
        entries = []
        sources = [(f"evaluation/labels/{p}.json", v) for p, v in self.src.labels.items()]
        sources += [(f"evaluation/batches/{b}.json", v) for b, v in self.src.batches.items()]
        for rel, document in sources:
            for pointer, value in pending_entries(document):
                completed_rel = self._completed_file(rel, pointer)
                if completed_rel not in self.out:
                    entries.append(
                        {
                            "source": rel,
                            "pointer": pointer,
                            "resolution": "pending",
                            "owner": value.get("owner"),
                            "reason": "no completed label produced",
                        }
                    )
                    continue
                completed = resolve(self.out[completed_rel], pointer)
                if isinstance(completed, dict) and completed.get("status") == PENDING:
                    _fail(f"{completed_rel}{pointer} is still pending")
                resolution = "absent" if completed == "absent" else "completed"
                entries.append(
                    {"source": rel, "pointer": pointer, "resolution": resolution, "completed_in": completed_rel}
                )
        self.out["evaluation/ledger.json"] = {"owner": OWNER, "entries": entries}

    def _steps(self):
        e10 = next(e for e in self.r.plan_map["messages"]["E10"] if e["run"] == "csv")
        d69 = next(e for e in self.r.plan_map["messages"]["D69"] if e["run"] == "csv")
        dc16 = self.r.injected["DC16"]
        self.out["evaluation/step-evidence.json"] = {
            "AS04": {"evidence": self.r.targets[e10["document_key"]]["spans"], "ingested_at": "initial"},
            "AS05": {
                "evidence": [dc16["injected"][0]["source_target"]],
                "corrects_injected_value": dc16["injected"][0]["injected_value"],
            },
            "AS12": {"evidence": self.r.targets[d69["document_key"]]["evidence"], "ingested_at": "AS10"},
        }


# ----- assembly, fingerprint and tiers (design R13) --------------------------------------------------
FINGERPRINT_PACKAGES = ("reportlab", "pdfplumber", "pdfminer.six", "pypdfium2", "pillow", "charset-normalizer")
CONVENTIONS = [
    "Values print as their 017 source text; a missing header field omits its label and value, a missing line "
    "field leaves its cell empty; descriptions and subtotals are display-only and carry no target.",
    "PDF boxes are value-only, in PDF points from the top-left of the CropBox with y downward, computed from the "
    "committed core-font metrics (ascent 718, descent -207 per 1000 em), never read back from a parser.",
    "Controlled cases keep three truths apart: field labels and source targets cite the printed document; "
    "evaluation/injected.json records injected extractor values; links, checks, issues and outcomes describe "
    "processing of the controlled output. A source target is never rewritten to support an injected value.",
    "Controlled-extractor outputs carry value, page and boxes only, never cited text or expected answers; they are "
    "recovery/control inputs excluded from real-provider extraction-quality metrics.",
    "Evidence joins existing ingestions: E04 and E10 join DB1's initial occurrence, D69 joins the AS10 occurrence "
    "after DC69's invoice CSV, FC01 joins DB20's initial occurrence; each invoice PDF is its own occurrence.",
    "Supplemented CSV plans keep 017 occurrence keys and file entries in order and append evidence; use exactly one "
    "plan per runtime batch.",
    "The supplier-notice citation is the claimed price span; AS04 cites the authorization sentence of E10.",
]


def toolchain():
    import importlib.metadata as metadata
    import platform

    from synthetic.render.layout import metrics_digest

    return {
        "python": platform.python_version(),
        "renderer_version": RENDERER_VERSION,
        "packages": {name: metadata.version(name) for name in FINGERPRINT_PACKAGES},
        "fonts": {
            "Helvetica": "PDF standard 14, not embedded",
            "Helvetica-Bold": "PDF standard 14, not embedded",
            "metrics_sha256": metrics_digest(),
        },
    }


def fingerprint_key(chain):
    """The parts of the toolchain that can change PDF bytes."""
    return {
        "python_minor": ".".join(chain["python"].split(".")[:2]),
        "renderer_version": chain["renderer_version"],
        "reportlab": chain["packages"]["reportlab"],
        "metrics_sha256": chain["fonts"]["metrics_sha256"],
    }


def tier(path, data):
    """Tier 2: PDFs, plans listing a PDF, and the toolchain record. Everything else is tier 1."""
    if path.endswith(".pdf") or path == "toolchain.json":
        return 2
    if path.startswith("runtime/") and path.endswith(".json") and b'"application/pdf"' in data:
        return 2
    return 1


def generate(source_dir, profile=None):
    source = Source(source_dir, profile)
    renderer = Renderer(source).render()
    labels = Labeler(renderer).build()
    files = dict(renderer.files)
    for rel, value in labels.items():
        files[rel] = json_bytes(value)
    files["evaluation/targets.json"] = json_bytes({"documents": renderer.targets})
    files["evaluation/injected.json"] = json_bytes(renderer.injected)
    files["evaluation/plan-map.json"] = json_bytes(renderer.plan_map)
    keys = sorted(renderer.used - set(source.registry["occurrence_key"]) - set(source.registry["document_key"]))
    files["evaluation/registry.json"] = json_bytes({"render_keys": keys})
    files["handoff-intake.json"] = json_bytes(
        {"owners": ["xSyncrAI-022", "xSyncrAI-024"], "requirements": INTAKE_HANDOFF}
    )
    counts = {
        "invoice_pdfs": sum(1 for p in files if p.endswith("/invoice.pdf")),
        "supporting_pdfs": sum(1 for p in files if p.endswith("/document.pdf")),
        "eml_files": sum(1 for p in files if p.endswith(".eml")),
        "eml_messages": len(
            {m for m, entries in renderer.plan_map["messages"].items() if entries and m in renderer.profile.spans}
        ),
        "txt": sum(1 for p in files if p.endswith(".txt")),
        "pdf_real_labels": sum(1 for p in labels if p.startswith("evaluation/labels/pdf_real/")),
        "pdf_controlled_labels": sum(1 for p in labels if p.startswith("evaluation/labels/pdf_controlled/")),
        "ledger_entries": len(labels["evaluation/ledger.json"]["entries"]),
    }
    files["render-dataset.json"] = json_bytes(
        {
            "dataset_version": source.dataset["dataset_version"],
            "renderer_version": RENDERER_VERSION,
            "split": source.dataset["split"],
            "source": {
                "generator_version": source.dataset["generator_version"],
                "catalogue_digest": source.dataset["catalogue_digest"],
                "seed_id": source.dataset["seed_id"],
                "golden_sha256": _sha(renderer.profile.golden.read_bytes())
                if renderer.profile.name == "development"
                else None,
            },
            "overlay_sha256": _sha(OVERLAY.read_bytes()) if renderer.profile.overlay is not None else None,
            "counts": counts,
            "conventions": renderer.profile.conventions or CONVENTIONS,
            "tiers": {
                "1": "byte-identical on any supported toolchain",
                "2": "byte-identical for the recorded fingerprint",
            },
        }
    )
    files["toolchain.json"] = json_bytes(toolchain())
    return files


def write_tree(files, out):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty")
    for rel, data in sorted(files.items()):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
