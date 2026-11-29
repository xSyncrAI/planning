"""Verified frozen application evidence to delivered business stage inputs."""

import re
from collections import defaultdict
from decimal import Decimal
from uuid import UUID, uuid5

from src.contracts.business_transport import canonical
from src.contracts.business_v2 import BusinessSubmissionV2
from src.contracts.business_v3 import BusinessSubmissionV3
from src.contracts.business_v4 import BusinessSubmissionV4
from src.contracts.extraction import Correction, Document, ExtractionRequest, Identity
from src.contracts.matching import Binding, Completeness, Confirmation, MatchingRequest
from src.contracts.reconciliation import Rejection
from src.workflows.extraction_evidence import normalized
from src.workflows.extraction_values import validate as field_value
from src.workflows.matching_links import value

HEADER = frozenset(
    "invoice_number supplier_id supplier_name remit_to_address po_number "
    "invoice_date currency tax shipping discount invoice_total".split()
)
LINE = frozenset(
    "line_number po_line_number item_code quantity unit unit_price line_amount".split()
)
NUMBERS = frozenset(
    "tax shipping discount invoice_total line_number po_line_number quantity "
    "unit_price line_amount ordered_quantity received_quantity receipt_line_id".split()
)


def equal(name, a, b):
    if a is None or b is None:
        return a is b
    return Decimal(str(a)) == Decimal(str(b)) if name in NUMBERS else str(a) == str(b)


class ApplicationMapping:
    @staticmethod
    def validated_envelope(envelope):
        model = (
            BusinessSubmissionV4
            if envelope.transport_version == "durable-business-v4"
            else BusinessSubmissionV3
            if envelope.transport_version == "durable-business-v3"
            else BusinessSubmissionV2
        )
        return model.model_validate_json(canonical(envelope))

    def __init__(self, envelope):
        self.envelope = self.validated_envelope(envelope)
        self.documents = []
        self.rows = {}
        self.records = {}
        self.lines = {}
        self.authorities = {}
        self.refs = {}
        self.bindings = []
        self._documents()
        self._references()
        if {
            r["id"] for r in self.records.values() if r["record_kind"] == "invoice"
        } != {m["source_record_id"] for m in self.envelope.context.registry}:
            raise ValueError("incomplete_application_invoice_registry")
        expected = {
            line["line_id"]: member["case_id"]
            for member in self.envelope.context.registry
            for line in member["lines"]
        }
        for mapping in self.envelope.line_sources:
            line, row = mapping["line_id"], mapping["source_row_id"]
            if (
                line in self.lines
                or expected.get(line) != mapping["case_id"]
                or row not in self.rows
            ):
                raise ValueError("invalid_application_line_mapping")
            self.lines[line] = row
        if set(self.lines) != set(expected) or len(set(self.lines.values())) != len(
            self.lines
        ):
            raise ValueError("incomplete_application_line_mapping")

    def source_documents(self):
        return self.envelope.documents

    def member_documents(self, doc):
        return tuple(self.documents)

    def line_path(self, member, line_id):
        return "records." + self.lines[line_id]

    def line_id(self, case_id, path):
        member = next(
            m for m in self.envelope.context.registry if m["case_id"] == case_id
        )
        return next(
            (
                line["line_id"]
                for line in member["lines"]
                if self.line_path(member, line["line_id"]) == path
            ),
            None,
        )

    def _documents(self):
        req = self.envelope.request
        for source in sorted(self.source_documents(), key=lambda d: str(d.document_id)):
            rows = sorted(
                source.source_rows, key=lambda r: (r["record_number"], r["id"])
            )
            if not rows or len({r["record_number"] for r in rows}) != len(rows):
                raise ValueError("ambiguous_application_source_rows")
            doc = Document(
                document_id=str(source.document_id),
                occurrence_id=str(source.occurrence_id),
                organization_id=str(req.organization_id),
                snapshot_id=str(req.snapshot_id),
                content_hash=source.content_hash,
                profile=source.profile,
                content=source.content,
            )
            records = normalized(doc, source.content.encode(), [r["id"] for r in rows])
            sources = {r["id"]: r for r in source.source_records}
            for row, record in zip(rows, records, strict=True):
                parent = sources.get(row["source_record_id"])
                if (
                    parent is None
                    or parent["record_kind"] != record.kind
                    or row["organization_id"] != str(req.organization_id)
                    or record.source_record_id in self.rows
                    or (
                        record.kind == "invoice"
                        and parent["source_record_id"] != record.group
                    )
                    or (source.profile == "csv" and row["fields_raw"] != record.fields)
                ):
                    raise ValueError("application_source_replay_mismatch")
                refs = {
                    (
                        canonical(
                            {k: v for k, v in r["location"].items() if v is not None}
                        ),
                        r["text_raw"],
                    )
                    for r in source.normalization_references
                    if r.get("source_row_id") == row["id"] or source.profile == "eml"
                }
                if any(
                    (canonical(c.location.model_dump(exclude_none=True)), c.text_raw)
                    not in refs
                    for c in record.references
                ):
                    raise ValueError("application_citation_replay_mismatch")
                self.rows[row["id"]] = record
                self.records[row["id"]] = parent
            self.documents.append(doc.model_copy(update={"records": records}))

    def _references(self):
        context = self.envelope.context
        refs = context.reference_records
        for row_id, record in self.rows.items():
            if record.kind not in {"supplier", "po", "receipt"}:
                continue
            parent = self.records[row_id]
            matches = [
                r
                for r in refs
                if (
                    record.kind == "supplier"
                    and r.get("source_record_id") == parent["id"]
                    and "supplier_name" in r
                )
                or (
                    record.kind in {"po", "receipt"}
                    and r.get("source_row_id") == row_id
                )
            ]
            if len(matches) != 1:
                raise ValueError("incomplete_application_reference_binding")
            ref = matches[0]
            for name, v in record.values.items():
                if name in ref and not equal(name, v, ref[name]):
                    raise ValueError("application_reference_value_mismatch")
            self.refs[ref["id"]] = (row_id, ref)
            self.bindings.append(Binding(source_record_id=row_id, record_id=ref["id"]))

    def extraction_view(self, **values):
        return ExtractionRequest(**values)

    def matching_view(self, **values):
        return MatchingRequest(**values)

    def member(self, member):
        env = self.envelope
        case = member["case_id"]
        # Stable registry correlation keeps shared facts independent of target request.
        identity = Identity(
            request_id=str(uuid5(env.request.snapshot_id, "registry:" + case)),
            organization_id=str(env.request.organization_id),
            case_id=case,
            input_revision=member["input_revision"],
            batch_context_version=env.request.context_generation,
            snapshot_id=str(env.request.snapshot_id),
        )
        doc = next(
            (
                d
                for d in self.documents
                if any(
                    self.records[r.source_record_id]["id"] == member["source_record_id"]
                    for r in d.records
                )
            ),
            None,
        )
        if doc is None or doc.profile != "csv":
            raise ValueError("application_invoice_source_missing")
        selected = [
            r
            for r in doc.records
            if self.records[r.source_record_id]["id"] == member["source_record_id"]
        ]
        groups = {r.group for r in selected}
        if (
            len(groups) != 1
            or None in groups
            or any(r.kind != "invoice" for r in selected)
        ):
            raise ValueError("application_invoice_group_mismatch")
        if {self.lines[line["line_id"]] for line in member["lines"]} != {
            r.source_record_id for r in selected
        }:
            raise ValueError("incomplete_application_invoice_lines")
        corrections = self._corrections(member, selected, identity)
        return self.extraction_view(
            schema_version="extraction-v1",
            identity=identity,
            invoice_document_id=doc.document_id,
            invoice_group=next(iter(groups)),
            documents=self.member_documents(doc),
            corrections=corrections,
        )

    def _corrections(self, member, selected, identity):
        # Commands are immutable and supplied in original publication order.
        latest = {}
        for command in self.envelope.corrections:
            if command["case_id"] != member["case_id"]:
                continue
            if command["organization_id"] != str(self.envelope.request.organization_id):
                raise ValueError("foreign_application_correction")
            for op in command["operations"]:
                target = op["target"]
                if target == "links":
                    continue
                match = re.fullmatch(r"lines\[([^]]+)\]\.([a-z_]+)", target)
                if match:
                    line, name = match.groups()
                    if name not in LINE or line not in self.lines:
                        raise ValueError("invalid_application_correction_target")
                    rows = [self.lines[line]]
                elif target in HEADER:
                    name, rows = target, [r.source_record_id for r in selected]
                else:
                    raise ValueError("invalid_application_correction_target")
                for row in rows:
                    path = "records." + row + "." + name
                    if op["replacement_raw"] is None:
                        replacement = ""
                    else:
                        replacement = op["replacement_raw"]
                    cid = str(uuid5(UUID(op["id"]), path))
                    self.authorities[cid] = op["id"]
                    latest[path] = Correction(
                        correction_id=cid,
                        organization_id=identity.organization_id,
                        case_id=identity.case_id,
                        input_revision=identity.input_revision,
                        field_path=path,
                        replacement_raw=replacement,
                        actor_id=command["actor_id"],
                        authority_reference="operation:" + op["id"],
                        recorded_at=command["created_at"],
                    )
        return tuple(latest[k] for k in sorted(latest))

    @staticmethod
    def matches_snapshot(name, fields, expected):
        if equal(name, value(fields), expected):
            return True
        if not fields or not any(f.findings for f in fields):
            return False
        # Frozen interpretations retain unsupported/structural values; checks keep
        # their blockers rather than erasing the source or fabricating clearance.
        for field in fields:
            raw = (
                field.correction.replacement_raw
                if field.correction
                else field.original.raw
            )
            interpreted = field_value(name, raw)[0]
            if equal(name, interpreted, expected):
                return True
        return False

    def validate_member(self, member, extraction):
        header = defaultdict(list)
        fields = {f.field_path: f for f in extraction.fields}
        for f in extraction.fields:
            header[f.field_path.rsplit(".", 1)[-1]].append(f)
        for name in HEADER:
            if not self.matches_snapshot(
                name, header[name], member["header"].get(name)
            ):
                raise ValueError("application_effective_header_mismatch")
        for line in member["lines"]:
            for name in LINE:
                f = fields.get(self.line_path(member, line["line_id"]) + "." + name)
                if f is None or not self.matches_snapshot(name, [f], line.get(name)):
                    raise ValueError("application_effective_line_mismatch")

    def matching(self, member, request, extraction):
        self.validate_member(member, extraction)
        confirmations = []
        for link in self.envelope.context.links:
            if link["case_id"] != member["case_id"] or link["state"] != "confirmed":
                continue
            relation = next(
                (
                    k
                    for k in ("supplier", "po", "po_line", "receipt", "email")
                    if link.get(k + "_version_id")
                ),
                None,
            )
            if relation in {"receipt", "email"}:
                continue  # supporting evidence cannot confer PO/identity authority
            target = link[relation + "_version_id"]
            if relation == "po":
                candidates = sorted(
                    k
                    for k, (_, r) in self.refs.items()
                    if r.get("po_version_id") == target
                )
                target = candidates[0] if candidates else None
            if target not in self.refs or not link.get("confirmed_by"):
                raise ValueError("unattributable_application_confirmation")
            row = self.refs[target][0]
            source = (
                self.line_path(member, link["line_id"])
                if relation == "po_line"
                else "invoice"
            )
            self.authorities[link["id"]] = link["id"]
            confirmations.append(
                Confirmation(
                    confirmation_id=link["id"],
                    identity=request.identity,
                    relation=relation,
                    source=source,
                    target_id=target,
                    actor_id=link["confirmed_by"],
                    authority_reference="evidence-link:" + link["id"],
                    recorded_at=link["created_at"],
                    references=self.rows[row].references,
                )
            )
        return self.matching_view(
            extraction_request=request,
            extraction_result=extraction,
            context=Completeness(
                identity=request.identity,
                batch_id=str(self.envelope.request.batch_id),
                suppliers=True,
                purchase_orders=True,
                receipts=True,
            ),
            bindings=tuple(sorted(self.bindings, key=lambda b: b.source_record_id)),
            confirmations=tuple(sorted(confirmations, key=lambda c: c.confirmation_id)),
        )

    @staticmethod
    def rejection(member):
        if member.get("rejected_at") is None:
            return None
        value = member["rejection"]
        return Rejection(
            **{
                k: value[k]
                for k in (
                    "disposition_id",
                    "actor_id",
                    "authority_reference",
                    "recorded_at",
                    "rationale",
                )
            }
        )
