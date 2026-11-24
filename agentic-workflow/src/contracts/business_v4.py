"""PDF wire contracts; no parser, provider, application or persistence imports."""

import base64
import binascii
import hashlib
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid5

from pydantic import Field, JsonValue, model_validator

from src.contracts.business_transport import (
    MAX_SOURCE_BYTES,
    BusinessApplicationRequest,
    BusinessConfiguration,
    BusinessDocument,
    Closed,
    Fingerprint,
    canonical,
    fingerprint,
    runtime_only,
    shared_check_id,
)
from src.contracts.business_v2 import (
    BusinessCapabilityV2,
    BusinessResultV2,
    BusinessStatusV2,
    BusinessSubmissionV2,
)
from src.contracts.business_v3 import Money, SafeText

Path = Annotated[
    str,
    Field(
        max_length=80,
        pattern=r"^(header\.[a-z_]+|lines\.[1-5]\.[a-z_]+)$",
    ),
]


class PdfRegion(Closed):
    region: Annotated[str, Field(pattern=r"^r[1-9][0-9]{0,5}$")]
    field_path: Path
    text: Annotated[str, Field(min_length=1, max_length=100000)]
    page: Literal[1]
    bbox: tuple[
        Annotated[float, Field(ge=0, le=100000, allow_inf_nan=False)],
        Annotated[float, Field(ge=0, le=100000, allow_inf_nan=False)],
        Annotated[float, Field(ge=0, le=100000, allow_inf_nan=False)],
        Annotated[float, Field(ge=0, le=100000, allow_inf_nan=False)],
    ]


class PdfPreparation(Closed):
    parser_version: Annotated[str, Field(min_length=1, max_length=128)]
    layout: Literal["P1", "P2"]
    regions: Annotated[list[PdfRegion], Field(min_length=1, max_length=2048)]
    field_paths: Annotated[list[Path], Field(min_length=1, max_length=100)]
    line_count: Annotated[int, Field(ge=1, le=5)]

    @model_validator(mode="after")
    def structure(self):
        if (
            len({r.region for r in self.regions}) != len(self.regions)
            or len(set(self.field_paths)) != len(self.field_paths)
            or any(r.field_path not in self.field_paths for r in self.regions)
            or len(canonical(self).encode()) > 256 * 1024
        ):
            raise ValueError("invalid_pdf_preparation")
        ordinals = {
            int(path.split(".")[1])
            for path in self.field_paths
            if path.startswith("lines.")
        }
        if ordinals != set(range(1, self.line_count + 1)):
            raise ValueError("invalid_pdf_technical_lines")
        if any(r.bbox[0] > r.bbox[2] or r.bbox[1] > r.bbox[3] for r in self.regions):
            raise ValueError("invalid_pdf_region_bounds")
        return self


class PdfDocument(Closed):
    document_id: UUID
    occurrence_id: UUID
    content_hash: Fingerprint
    normalization_id: UUID
    profile: Literal["pdf"]
    content: Annotated[str, Field(min_length=1, max_length=13333336)]
    source_records: list[dict[str, JsonValue]] = Field(max_length=1)
    source_rows: list[dict[str, JsonValue]] = Field(max_length=5)
    normalization_references: list[dict[str, JsonValue]] = Field(max_length=2048)
    preparation: PdfPreparation
    preparation_fingerprint: Fingerprint

    @model_validator(mode="after")
    def integrity(self):
        try:
            raw = base64.b64decode(self.content, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("invalid_pdf_encoding") from None
        if (
            not raw
            or len(raw) > MAX_SOURCE_BYTES
            or base64.b64encode(raw).decode("ascii") != self.content
            or hashlib.sha256(raw).hexdigest() != self.content_hash
            or fingerprint(self.preparation) != self.preparation_fingerprint
        ):
            raise ValueError("pdf_identity_mismatch")
        runtime_only(self.model_dump(mode="json"))
        records = {r.get("id") for r in self.source_records}
        if (
            len(records) != 1
            or any(
                r.get("document_id") != str(self.document_id)
                for r in self.source_records
            )
            or any(r.get("source_record_id") not in records for r in self.source_rows)
            or len(self.source_rows) != self.preparation.line_count
            or len({r.get("id") for r in self.source_rows}) != len(self.source_rows)
            or {r.get("technical_ordinal") for r in self.source_rows}
            != set(range(1, self.preparation.line_count + 1))
        ):
            raise ValueError("invalid_pdf_source_anchors")
        return self


class ExtractionLimits(Closed):
    pdf_documents: Annotated[int, Field(ge=1, le=3)] = 3
    document_requests: Annotated[int, Field(ge=1, le=2)] = 2
    batch_requests: Annotated[int, Field(ge=1, le=100)]
    input_tokens: Annotated[int, Field(ge=1000, le=12000)]
    output_tokens: Annotated[int, Field(ge=1000, le=8192)]
    execution_requests: Annotated[int, Field(ge=1, le=6)] = 6
    execution_seconds: Annotated[int, Field(ge=1, le=180)] = 180


class ExtractionConfiguration(Closed):
    mode: Literal["openai"]
    model: SafeText
    prompt_version: Literal["invoice-extraction-v1"] = "invoice-extraction-v1"
    schema_version: Literal["durable-extraction-v1"] = "durable-extraction-v1"
    parser_version: Annotated[str, Field(min_length=1, max_length=128)]
    limits: ExtractionLimits
    authorized_run_id: UUID
    run_requests: Annotated[int, Field(ge=1, le=100)]
    run_spend_usd: Money
    batch_spend_usd: Money
    input_usd_per_million: Money
    output_usd_per_million: Money

    @model_validator(mode="after")
    def bounds(self):
        if (
            any(
                Decimal(v) <= 0
                for v in (
                    self.run_spend_usd,
                    self.batch_spend_usd,
                    self.input_usd_per_million,
                    self.output_usd_per_million,
                )
            )
            or Decimal(self.batch_spend_usd) > Decimal(self.run_spend_usd)
            or self.limits.batch_requests > self.run_requests
        ):
            raise ValueError("invalid_extraction_budget")
        return self


def extraction_profile(config):
    """Semantic cache identity excludes owner budgets, runs and corrections."""
    value = config.model_dump(mode="json") if hasattr(config, "model_dump") else config
    return {
        **{
            key: value[key]
            for key in (
                "mode",
                "model",
                "prompt_version",
                "parser_version",
                "schema_version",
            )
        },
        "input_tokens": value["limits"]["input_tokens"],
        "output_tokens": value["limits"]["output_tokens"],
    }


class BusinessConfigurationV4(BusinessConfiguration):
    extraction: ExtractionConfiguration


class BusinessApplicationRequestV4(BusinessApplicationRequest):
    configuration: BusinessConfigurationV4
    # Shared by all target requests from one explicit owner command. An automatic
    # worker retry cannot manufacture another owner-authorized generation.
    extraction_generation: UUID


class BusinessSubmissionV4(BusinessSubmissionV2):
    transport_version: Literal["durable-business-v4"] = "durable-business-v4"
    mapping_version: Literal["application-source-v4"] = "application-source-v4"
    graph_version: Literal["business-pipeline-v3"] = "business-pipeline-v3"
    request: BusinessApplicationRequestV4
    documents: Annotated[
        list[BusinessDocument | PdfDocument], Field(min_length=1, max_length=16)
    ]

    @model_validator(mode="after")
    def pdf_capacity(self):
        pdfs = [d for d in self.documents if d.profile == "pdf"]
        config = self.request.configuration.extraction
        if not 1 <= len(pdfs) <= config.limits.pdf_documents:
            raise ValueError("pdf_batch_capacity_exceeded")
        if any(d.preparation.parser_version != config.parser_version for d in pdfs):
            raise ValueError("pdf_parser_version_mismatch")
        for doc in pdfs:
            source = doc.source_records[0]["id"]
            members = [
                m for m in self.context.registry if m.get("source_record_id") == source
            ]
            if len(members) != 1:
                raise ValueError("pdf_registry_membership")
            member = members[0]
            lines = member.get("lines", [])
            bindings = [
                b for b in self.line_sources if b["case_id"] == member["case_id"]
            ]
            if (
                len(lines) != doc.preparation.line_count
                or {b["line_id"] for b in bindings}
                != {line["line_id"] for line in lines}
                or len(bindings) != len(lines)
                or {b["source_row_id"] for b in bindings}
                != {r["id"] for r in doc.source_rows}
            ):
                raise ValueError("pdf_line_membership")
        return self


class ExtractionSpan(Closed):
    region: Annotated[str, Field(pattern=r"^r[1-9][0-9]{0,5}$")]
    start: Annotated[int, Field(ge=0, le=100000)]
    end: Annotated[int, Field(ge=1, le=100000)]

    @model_validator(mode="after")
    def bounds(self):
        if self.start >= self.end:
            raise ValueError("invalid_extraction_span")
        return self


class ExtractionField(Closed):
    field_path: Path
    raw: Annotated[str, Field(max_length=100000)] | None
    uncertain: bool
    spans: Annotated[list[ExtractionSpan], Field(max_length=2048)]

    @model_validator(mode="after")
    def citation_shape(self):
        if (self.raw is None) != (not self.spans):
            raise ValueError("invalid_extraction_field_support")
        return self


class ExtractionCall(Closed):
    ordinal: Annotated[int, Field(ge=1, le=2)]
    outcome: Literal[
        "completed",
        "connection",
        "timeout",
        "rate_limit",
        "server",
        "invalid_response",
        "indeterminate",
        "cancelled",
    ]
    requested_model: SafeText
    returned_model: SafeText | None
    input_tokens: Annotated[int, Field(ge=0, le=12000)] | None
    output_tokens: Annotated[int, Field(ge=0, le=8192)] | None
    reserved_usd: Money
    timeout_seconds: (
        Annotated[float, Field(gt=0, le=30, allow_inf_nan=False)] | None
    ) = None
    latency_seconds: (
        Annotated[float, Field(ge=0, le=180, allow_inf_nan=False)] | None
    ) = None

    @model_validator(mode="after")
    def usage(self):
        if (self.input_tokens is None) != (self.output_tokens is None):
            raise ValueError("partial_extraction_usage")
        if Decimal(self.reserved_usd) <= 0:
            raise ValueError("missing_extraction_reservation")
        if self.outcome == "completed" and self.returned_model is None:
            raise ValueError("missing_extraction_model")
        return self


class DocumentExtraction(Closed):
    schema_version: Literal["durable-extraction-v1"] = "durable-extraction-v1"
    id: UUID
    organization_id: UUID
    document_id: UUID
    occurrence_id: UUID
    content_hash: Fingerprint
    preparation_fingerprint: Fingerprint
    configuration_fingerprint: Fingerprint
    generation: UUID
    state: Literal["completed", "transient_failed", "permanent_failed", "indeterminate"]
    failure_code: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")] | None
    fields: Annotated[list[ExtractionField], Field(max_length=100)]
    calls: Annotated[list[ExtractionCall], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def state_output(self):
        complete = self.state == "completed"
        if complete != (self.failure_code is None) or (not complete and self.fields):
            raise ValueError("extraction_record_state_mismatch")
        if [c.ordinal for c in self.calls] != list(range(1, len(self.calls) + 1)):
            raise ValueError("extraction_call_order")
        if complete and (not self.fields or self.calls[-1].outcome != "completed"):
            raise ValueError("incomplete_extraction_record")
        if len({f.field_path for f in self.fields}) != len(self.fields):
            raise ValueError("duplicate_extraction_fields")
        if self.state == "transient_failed" and any(
            c.outcome not in {"connection", "timeout", "rate_limit", "server"}
            for c in self.calls
        ):
            raise ValueError("invalid_transient_extraction_record")
        if self.state == "indeterminate" and not any(
            c.outcome in {"indeterminate", "cancelled"} for c in self.calls
        ):
            raise ValueError("missing_indeterminate_dispatch")
        runtime_only(self.model_dump(mode="json"))
        return self


class BusinessResultV4(BusinessResultV2):
    transport_version: Literal["durable-business-v4"] = "durable-business-v4"
    mapping_version: Literal["application-source-v4"] = "application-source-v4"
    graph_version: Literal["business-pipeline-v3"] = "business-pipeline-v3"
    execution_kind: Literal["live-pdf-extraction"] = "live-pdf-extraction"
    configuration: BusinessConfigurationV4
    extractions: Annotated[list[DocumentExtraction], Field(min_length=1, max_length=3)]
    model_version: SafeText
    prompt_version: Literal["invoice-extraction-v1"] = "invoice-extraction-v1"
    provider_attempts: Annotated[int, Field(ge=0, le=6)]

    @model_validator(mode="after")
    def extraction_identity(self):
        if len({e.document_id for e in self.extractions}) != len(
            self.extractions
        ) or any(e.organization_id != self.organization_id for e in self.extractions):
            raise ValueError("invalid_result_extraction_identity")
        return self


class BusinessStatusV4(BusinessStatusV2):
    transport_version: Literal["durable-business-v4"] = "durable-business-v4"
    result: BusinessResultV4 | None = None


class BusinessCapabilityV4(BusinessCapabilityV2):
    transport_version: Literal["durable-business-v4"] = "durable-business-v4"
    mapping_version: Literal["application-source-v4"] = "application-source-v4"
    graph_version: Literal["business-pipeline-v3"] = "business-pipeline-v3"
    reason: Literal["pdf_extraction_unavailable"] | None
    max_pdf_documents: Literal[3] = 3


class BusinessChildSuccessV4(Closed):
    kind: Literal["completed"] = "completed"
    result: BusinessResultV4


def extraction_check_scope(snapshot_id, extractions):
    """Stable across targets/cache reuse; distinct when recovered evidence changes."""
    return uuid5(
        snapshot_id,
        canonical({"pdf_extraction_set": sorted(str(e.id) for e in extractions)}),
    )


def validate_business_identity(value, envelope):
    """Consumer-local correlation and source authority, independent of the engine."""
    result = BusinessResultV4.model_validate_json(canonical(value))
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
            raise ValueError("business_result_identity_mismatch")
    if (
        result.request_fingerprint != envelope.request_fingerprint
        or result.envelope_fingerprint != fingerprint(envelope)
    ):
        raise ValueError("business_result_fingerprint_mismatch")
    cases = {
        UUID(m["case_id"]): {UUID(line["line_id"]) for line in m["lines"]}
        for m in envelope.context.registry
    }
    if set(result.case_findings) != set(cases):
        raise ValueError("incomplete_result_registry")
    sources = set()
    for doc in envelope.documents:
        rows = {r["id"]: r for r in doc.source_rows}
        for ref in doc.normalization_references:
            row = rows.get(ref.get("source_row_id"))
            ids = (
                {row["id"], row["source_record_id"]}
                if row
                else {r["id"] for r in doc.source_records}
            )
            for identity in ids:
                sources.add(
                    (
                        str(doc.document_id),
                        str(doc.occurrence_id),
                        doc.content_hash,
                        identity,
                        canonical(
                            {k: v for k, v in ref["location"].items() if v is not None}
                        ),
                        ref["text_raw"],
                    )
                )
    pdfs = {d.document_id: d for d in envelope.documents if d.profile == "pdf"}
    if {e.document_id for e in result.extractions} != set(pdfs):
        raise ValueError("incomplete_pdf_extraction_set")
    cfg = req.configuration.extraction
    if (result.model_version, result.prompt_version) != (cfg.model, cfg.prompt_version):
        raise ValueError("pdf_result_configuration_mismatch")
    for e in result.extractions:
        doc = pdfs[e.document_id]
        if (
            e.organization_id,
            e.occurrence_id,
            e.content_hash,
            e.preparation_fingerprint,
            e.configuration_fingerprint,
        ) != (
            req.organization_id,
            doc.occurrence_id,
            doc.content_hash,
            doc.preparation_fingerprint,
            fingerprint(extraction_profile(cfg)),
        ):
            raise ValueError("pdf_extraction_identity_mismatch")
        allowed = {cfg.model}
        if cfg.model == "gpt-4.1-mini":
            allowed.add("gpt-4.1-mini-2025-04-14")
        if any(
            c.requested_model != cfg.model
            or (c.returned_model is not None and c.returned_model not in allowed)
            for c in e.calls
        ):
            raise ValueError("pdf_extraction_model_mismatch")
        if e.state == "completed":
            if {f.field_path for f in e.fields} != set(doc.preparation.field_paths):
                raise ValueError("pdf_extraction_fields_mismatch")
            for field in e.fields:
                regions = [
                    r
                    for r in doc.preparation.regions
                    if r.field_path == field.field_path
                ]
                if field.raw is not None and (
                    field.raw != " ".join(r.text for r in regions)
                    or [(s.region, s.start, s.end) for s in field.spans]
                    != [(r.region, 0, len(r.text)) for r in regions]
                ):
                    raise ValueError("pdf_extraction_support_mismatch")
        for region in doc.preparation.regions:
            sources.add(
                (
                    str(doc.document_id),
                    str(doc.occurrence_id),
                    doc.content_hash,
                    doc.source_records[0]["id"],
                    canonical(
                        dict(
                            kind="pdf",
                            page=1,
                            region=region.region,
                            start=0,
                            end=len(region.text),
                        )
                    ),
                    region.text,
                )
            )
    authorities = {op["id"] for cmd in envelope.corrections for op in cmd["operations"]}
    authorities.update(
        link["id"] for link in envelope.context.links if link["state"] == "confirmed"
    )
    for node in result.provenance:
        if node.kind == "source":
            c = node.citation
            location = {k: v for k, v in c.location.items() if v is not None}
            if (
                str(c.document_id),
                str(c.occurrence_id),
                c.content_hash,
                str(c.source_record_id),
                canonical(location),
                c.text_raw,
            ) not in sources:
                raise ValueError("foreign_business_result_citation")
        elif node.kind in {"correction", "confirmation"}:
            if str(node.authority_id) not in authorities:
                raise ValueError("foreign_business_result_authority")
        elif node.kind == "context" and node.value != req.context_fingerprint:
            raise ValueError("foreign_business_result_context")
    for check in result.checks:
        if check.scope == "po_line" and check.id != shared_check_id(
            extraction_check_scope(req.snapshot_id, result.extractions),
            req.configuration.rule_set_id,
            check.check_type,
            check.subject,
        ):
            raise ValueError("unstable_business_shared_check")
        if any(
            p.case_id not in cases
            or (p.line_id is not None and p.line_id not in cases[p.case_id])
            for p in check.participants
        ):
            raise ValueError("foreign_business_result_participant")
    return result
