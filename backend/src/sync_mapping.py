"""Pure mapping plus bounded private reads; no current business-context lookup."""

import base64
import hashlib
import time
from uuid import UUID

from src.contracts.business_transport import (
    MAX_INPUT,
    MAX_SOURCE_BYTES,
    Result,
    Submission,
    canonical,
    fingerprint,
    shared_check_id,
)
from src.intake_storage import admitted_reader


class MappingFailure(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def hydrate(source, root, *, integrated=False):
    if "envelope" in source:
        if source["envelope"].get("transport_version") == "durable-csv-case-v1":
            from src.csv_sync import hydrate as hydrate_csv

            return hydrate_csv(source, root)
        if source["envelope"].get("transport_version") == "durable-business-v4":
            from src.contracts.business_v4 import BusinessSubmissionV4

            return BusinessSubmissionV4.model_validate_json(
                canonical(source["envelope"])
            )
        if source["envelope"].get("transport_version") == "durable-business-v3":
            from src.contracts.business_v3 import BusinessSubmissionV3

            return BusinessSubmissionV3.model_validate_json(
                canonical(source["envelope"])
            )
        if source["envelope"].get("transport_version") == "durable-business-v2":
            from src.contracts.business_v2 import BusinessSubmissionV2

            return BusinessSubmissionV2.model_validate_json(
                canonical(source["envelope"])
            )
        return Submission.model_validate_json(canonical(source["envelope"]))
    # Bounds checked before opening any file; no admin path enters the wire bundle.
    documents = source["documents"]
    if (
        not documents
        or len(documents) > 16
        or sum(d["byte_count"] for d in documents) > MAX_SOURCE_BYTES
    ):
        raise MappingFailure("workflow_capacity_exceeded")
    deadline = time.monotonic() + 30
    pdf = "extraction" in source["request"]["configuration"]
    for doc in documents:
        if doc["profile"] not in (
            {"csv", "eml", "pdf"} if pdf and integrated else {"csv", "eml"}
        ):
            raise MappingFailure("unsupported_workflow_mapping")
        with admitted_reader(
            root, doc.pop("storage_key"), doc["byte_count"], doc["content_hash"]
        ) as stream:
            raw = stream.read(doc.pop("byte_count") + 1)
        if time.monotonic() >= deadline:
            raise MappingFailure("evidence_read_timeout")
        if hashlib.sha256(raw).hexdigest() != doc["content_hash"]:
            raise MappingFailure("evidence_integrity_failed")
        doc["content"] = (
            base64.b64encode(raw).decode("ascii")
            if doc["profile"] == "pdf"
            else raw.decode("utf-8")
        )
    return map_snapshot(source, integrated=integrated)


def map_snapshot(source, *, integrated=False):
    live = (
        source["request"]["configuration"].get("matching", {}).get("mode") == "openai"
    )
    pdf = "extraction" in source["request"]["configuration"]
    if (live or pdf) and not integrated:
        raise MappingFailure("unsupported_workflow_mapping")
    data = {
        "transport_version": "durable-business-v4"
        if pdf
        else "durable-business-v3"
        if live
        else "durable-business-v2"
        if integrated
        else "durable-business-v1",
        "mapping_version": "application-source-v4"
        if pdf
        else "application-source-v3"
        if live
        else "application-source-v2"
        if integrated
        else "application-source-v1",
        "graph_version": "business-pipeline-v3"
        if pdf
        else "business-pipeline-v2"
        if live
        else "business-pipeline-v1",
        **source,
    }
    if len(canonical(data).encode()) > MAX_INPUT:
        raise MappingFailure("workflow_capacity_exceeded")
    from src.contracts.business_v2 import BusinessSubmissionV2
    from src.contracts.business_v3 import BusinessSubmissionV3
    from src.contracts.business_v4 import BusinessSubmissionV4

    envelope = (
        BusinessSubmissionV4
        if pdf
        else BusinessSubmissionV3
        if live
        else BusinessSubmissionV2
        if integrated
        else Submission
    ).model_validate_json(canonical(data))
    req = envelope.request
    rows = {r["id"]: r for d in envelope.documents for r in d.source_rows}
    records = {r["id"]: (r, d) for d in envelope.documents for r in d.source_records}
    if len(rows) != sum(len(d.source_rows) for d in envelope.documents):
        raise MappingFailure("ambiguous_source_lineage")
    line_map = {line["line_id"]: line for line in envelope.line_sources}
    expected_lines = {
        line["line_id"]
        for member in envelope.context.registry
        for line in member["lines"]
    }
    if len(line_map) != len(envelope.line_sources) or set(line_map) != expected_lines:
        raise MappingFailure("incomplete_line_lineage")
    for member in envelope.context.registry:
        record = records.get(member["source_record_id"])
        if (
            record is None
            or record[0].get(
                "record_kind", "invoice" if record[1].profile == "pdf" else None
            )
            != "invoice"
        ):
            raise MappingFailure("incomplete_source_lineage")
        for line in member["lines"]:
            mapping = line_map[line["line_id"]]
            row = rows.get(mapping["source_row_id"])
            if (
                mapping["case_id"] != member["case_id"]
                or row is None
                or row["source_record_id"] != member["source_record_id"]
            ):
                raise MappingFailure("invalid_line_lineage")
    for doc in envelope.documents:
        for row in doc.source_rows:
            if row.get(
                "organization_id",
                str(req.organization_id) if doc.profile == "pdf" else None,
            ) != str(req.organization_id):
                raise MappingFailure("foreign_source_lineage")
        for reference in doc.normalization_references:
            if (
                reference["normalization_id"] != str(doc.normalization_id)
                or reference["document_id"] != str(doc.document_id)
                or reference["organization_id"] != str(req.organization_id)
            ):
                raise MappingFailure("foreign_source_lineage")
    return envelope


def validate_result(value, envelope):
    if envelope.transport_version in {
        "durable-csv-case-v1",
        "durable-business-v2",
        "durable-business-v3",
        "durable-business-v4",
    }:
        from src.business_policy import validate

        return validate(value, envelope)
    result = Result.model_validate_json(canonical(value))
    req = envelope.request
    for field in (
        "request_id",
        "organization_id",
        "batch_id",
        "case_id",
        "case_revision_id",
        "input_revision",
        "expected_case_version",
        "snapshot_id",
        "context_generation",
        "configuration",
    ):
        if getattr(result, field) != getattr(req, field):
            raise MappingFailure("result_identity_mismatch")
    if (
        result.envelope_fingerprint != fingerprint(envelope)
        or result.request_fingerprint != envelope.request_fingerprint
    ):
        raise MappingFailure("result_fingerprint_mismatch")
    from src.contracts.business_transport import runtime_only

    runtime_only(result.model_dump(mode="json"))
    if result.model_version is not None or result.prompt_version is not None:
        # Provider variants require the 050 transport extension.
        raise MappingFailure("unsupported_result_version")
    cases = {
        UUID(m["case_id"]): {UUID(line["line_id"]) for line in m["lines"]}
        for m in envelope.context.registry
    }
    checks = {c.id: c for c in result.checks}
    if len(checks) != len(result.checks):
        raise MappingFailure("duplicate_result_check")
    provenance = {}
    source_refs = set()
    for document in envelope.documents:
        source_rows = {row["id"]: row for row in document.source_rows}
        for reference in document.normalization_references:
            row = source_rows.get(reference.get("source_row_id"))
            if row is not None:
                for source_id in (row["id"], row["source_record_id"]):
                    source_refs.add(
                        (
                            str(document.document_id),
                            canonical(reference["location"]),
                            reference["text_raw"],
                            source_id,
                        )
                    )
    authority = {c["id"] for c in envelope.corrections} | {
        link["id"] for link in envelope.context.links
    }
    for p in result.provenance:
        if (
            set(p) - {"id", "kind", "citation", "authority_id", "parents", "value"}
            or not isinstance(p.get("id"), str)
            or p["id"] in provenance
        ):
            raise MappingFailure("invalid_result_provenance")
        provenance[p["id"]] = p
        kind = p.get("kind")
        if kind == "source":
            citation = p.get("citation")
            if not isinstance(citation, dict) or set(citation) != {
                "document_id",
                "occurrence_id",
                "source_record_id",
                "content_hash",
                "location",
                "text_raw",
            }:
                raise MappingFailure("invalid_result_citation")
            doc = next(
                (
                    d
                    for d in envelope.documents
                    if str(d.document_id) == citation["document_id"]
                ),
                None,
            )
            if (
                doc is None
                or citation["occurrence_id"] != str(doc.occurrence_id)
                or citation["content_hash"] != doc.content_hash
                or citation["source_record_id"]
                not in {r["id"] for r in doc.source_records}
                | {r["id"] for r in doc.source_rows}
                or (
                    citation["document_id"],
                    canonical(citation["location"]),
                    citation["text_raw"],
                    citation["source_record_id"],
                )
                not in source_refs
            ):
                raise MappingFailure("foreign_result_citation")
        elif kind in {"correction", "confirmation"}:
            if p.get("authority_id") not in authority:
                raise MappingFailure("foreign_result_authority")
        elif kind == "context":
            if p.get("value") != req.context_fingerprint:
                raise MappingFailure("foreign_result_context")
        elif kind != "derived":
            raise MappingFailure("invalid_result_provenance")
    for p in provenance.values():
        if not isinstance(p.get("parents", []), list) or any(
            parent not in provenance for parent in p.get("parents", [])
        ):
            raise MappingFailure("invalid_result_parent")
    # Require an acyclic derivation graph; no fabricated independent derived roots.
    visited, active = set(), set()

    def visit(key):
        if key in active:
            raise MappingFailure("cyclic_result_provenance")
        if key in visited:
            return
        active.add(key)
        item = provenance[key]
        if item["kind"] == "derived" and not item.get("parents"):
            raise MappingFailure("unrooted_result_provenance")
        for parent in item.get("parents", []):
            visit(parent)
        active.remove(key)
        visited.add(key)

    for key in provenance:
        visit(key)
    for check in result.checks:
        if check.scope == "po_line" and check.id != shared_check_id(
            req.snapshot_id,
            req.configuration.rule_set_id,
            check.check_type,
            check.subject,
        ):
            raise MappingFailure("unstable_shared_check_identity")
        if any(
            p.case_id not in cases
            or (p.line_id is not None and p.line_id not in cases[p.case_id])
            for p in check.participants
        ):
            raise MappingFailure("foreign_result_participant")
        if any(key not in provenance for key in check.provenance_ids):
            raise MappingFailure("foreign_result_provenance")
    for explanation in result.explanations:
        if (
            set(explanation) != {"check_ids", "provenance_ids"}
            or any(UUID(key) not in checks for key in explanation["check_ids"])
            or any(key not in provenance for key in explanation["provenance_ids"])
        ):
            raise MappingFailure("unsupported_result_explanation")
    return result
