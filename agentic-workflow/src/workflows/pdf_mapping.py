"""Technical PDF anchors plus immutable original extraction and owner corrections."""

import re
from dataclasses import dataclass
from uuid import UUID, uuid5

from src.contracts.extraction import Correction, ExtractionRequest, Identity
from src.extraction_session import document
from src.workflows.application_mapping import HEADER, LINE, ApplicationMapping


@dataclass(frozen=True)
class TechnicalRow:
    # Internal anchor only. Never represented as a normalized business record.
    kind: str = "invoice"


class PdfMapping(ApplicationMapping):
    def source_documents(self):
        return [d for d in self.envelope.documents if d.profile != "pdf"]

    def _documents(self):
        super()._documents()
        self.pdf_sources = {}
        self.ordinals = {}
        for source in self.envelope.documents:
            if source.profile != "pdf":
                continue
            parent = source.source_records[0]
            self.pdf_sources[parent["id"]] = source
            for row in source.source_rows:
                if row["id"] in self.rows:
                    raise ValueError("duplicate_pdf_technical_row")
                self.rows[row["id"]] = TechnicalRow()
                self.records[row["id"]] = {**parent, "record_kind": "invoice"}
                self.ordinals[row["id"]] = row["technical_ordinal"]
            self.documents.append(document(self.envelope, source))

    def member_documents(self, doc):
        return tuple(
            d
            for d in self.documents
            if d.profile != "pdf" or d.document_id == doc.document_id
        )

    def line_path(self, member, line_id):
        row = self.lines[line_id]
        return (
            "lines." + str(self.ordinals[row])
            if row in self.ordinals
            else super().line_path(member, line_id)
        )

    def member(self, member):
        source = self.pdf_sources.get(member["source_record_id"])
        if source is None:
            return super().member(member)
        env = self.envelope
        identity = Identity(
            request_id=str(
                uuid5(env.request.snapshot_id, "registry:" + member["case_id"])
            ),
            organization_id=str(env.request.organization_id),
            case_id=member["case_id"],
            input_revision=member["input_revision"],
            batch_context_version=env.request.context_generation,
            snapshot_id=str(env.request.snapshot_id),
        )
        latest = {}
        for command in env.corrections:
            if command["case_id"] != member["case_id"]:
                continue
            if command["organization_id"] != identity.organization_id:
                raise ValueError("foreign_pdf_correction")
            for op in command["operations"]:
                target = op["target"]
                if target == "links":
                    continue
                match = re.fullmatch(r"lines\[([^]]+)\]\.([a-z_]+)", target)
                if match:
                    line_id, name = match.groups()
                    if name not in LINE or line_id not in {
                        line["line_id"] for line in member["lines"]
                    }:
                        raise ValueError("foreign_pdf_correction_line")
                    path = self.line_path(member, line_id) + "." + name
                elif target in HEADER:
                    path = "header." + target
                else:
                    raise ValueError("invalid_pdf_correction_target")
                cid = str(uuid5(UUID(op["id"]), path))
                self.authorities[cid] = op["id"]
                latest[path] = Correction(
                    correction_id=cid,
                    organization_id=identity.organization_id,
                    case_id=identity.case_id,
                    input_revision=identity.input_revision,
                    field_path=path,
                    replacement_raw=op["replacement_raw"] or "",
                    actor_id=command["actor_id"],
                    authority_reference="operation:" + op["id"],
                    recorded_at=command["created_at"],
                )
        doc = next(
            d for d in self.documents if d.document_id == str(source.document_id)
        )
        return ExtractionRequest(
            schema_version="extraction-v1",
            identity=identity,
            invoice_document_id=doc.document_id,
            documents=self.member_documents(doc),
            corrections=tuple(latest[k] for k in sorted(latest)),
        )

    def validate_member(self, member, extraction):
        if member["source_record_id"] not in self.pdf_sources:
            return super().validate_member(member, extraction)
        fields = {f.field_path: f for f in extraction.fields}
        targets = [
            ("header." + name, name, member["header"].get(name)) for name in HEADER
        ]
        targets.extend(
            (self.line_path(member, line["line_id"]) + "." + name, name, line.get(name))
            for line in member["lines"]
            for name in LINE
        )
        for path, name, frozen in targets:
            f = fields.get(path)
            if (
                f is None
                or (f.correction and not self.matches_snapshot(name, [f], frozen))
                or (not f.correction and frozen is not None)
            ):
                raise ValueError("pdf_effective_snapshot_mismatch")
