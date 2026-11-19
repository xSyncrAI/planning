"""Closed, bounded owner correction commands and exact effective values."""

import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.structured_evidence import field_value

HEADER_FIELDS = frozenset(
    "invoice_number supplier_id supplier_name remit_to_address po_number "
    "invoice_date currency tax shipping discount invoice_total".split()
)
LINE_FIELDS = frozenset(
    "line_number po_line_number item_code quantity unit unit_price line_amount".split()
)
BODY_LIMIT = 128 * 1024
Revision = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
CitationIds = Annotated[list[UUID], Field(min_length=1, max_length=32)]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class FieldReplacement(Closed):
    line_id: UUID | None = None
    field: str
    replacement_raw: Annotated[str, Field(max_length=4096)] | None
    citation_ids: CitationIds

    @model_validator(mode="after")
    def target(self):
        allowed = HEADER_FIELDS if self.line_id is None else LINE_FIELDS
        if self.field not in allowed:
            raise ValueError("invalid_field_target")
        if len(set(self.citation_ids)) != len(self.citation_ids):
            raise ValueError("duplicate_citation")
        self.effective()
        return self

    def effective(self):
        raw = self.replacement_raw
        if raw is None:
            return None, "missing"
        if not raw or "\x00" in raw:
            raise ValueError("invalid_replacement")
        value, classification, codes = field_value(self.field, raw)
        if codes:
            raise ValueError("invalid_replacement")
        return value, classification


class LinkOperation(Closed):
    action: Literal["candidate", "confirm", "reject", "remove"]
    relation: Literal["supplier", "po", "po_line", "receipt", "email"]
    line_id: UUID | None = None
    target_id: UUID
    link_id: UUID | None = None
    citation_ids: CitationIds

    @model_validator(mode="after")
    def target(self):
        if self.relation in {"supplier", "po", "email"} and self.line_id:
            raise ValueError("invalid_link_scope")
        if self.relation in {"po_line", "receipt"} and self.line_id is None:
            raise ValueError("invalid_link_scope")
        if (self.action in {"reject", "remove"}) != (self.link_id is not None):
            raise ValueError("invalid_link_identity")
        if len(set(self.citation_ids)) != len(self.citation_ids):
            raise ValueError("duplicate_citation")
        return self


class CorrectionCommand(Closed):
    expected_case_version: Revision
    idempotency_key: Annotated[
        str, Field(min_length=1, max_length=256, pattern=r"^[!-~]+$")
    ]
    rationale: Annotated[str, Field(min_length=1, max_length=4096)]
    fields: Annotated[list[FieldReplacement], Field(max_length=100)] = Field(
        default_factory=list
    )
    links: Annotated[list[LinkOperation], Field(max_length=100)] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def operations(self):
        if not 1 <= len(self.fields) + len(self.links) <= 100:
            raise ValueError("invalid_operation_count")
        if not self.rationale.strip() or "\x00" in self.rationale:
            raise ValueError("invalid_rationale")
        if int(self.expected_case_version) > 9223372036854775807:
            raise ValueError("invalid_version")
        targets = [(f.line_id, f.field) for f in self.fields]
        if len(set(targets)) != len(targets):
            raise ValueError("duplicate_field_target")
        links = [(o.relation, o.line_id, o.target_id) for o in self.links]
        if len(set(links)) != len(links):
            raise ValueError("duplicate_link_target")
        singletons = [
            (o.relation, o.line_id)
            for o in self.links
            if o.action == "confirm" and o.relation in {"supplier", "po", "po_line"}
        ]
        if len(set(singletons)) != len(singletons):
            raise ValueError("conflicting_confirmation")
        return self


class CorrectionReceipt(Closed):
    model_config = ConfigDict(extra="forbid", strict=False)

    command_id: UUID
    changed: bool
    input_revision: Revision
    case_version: Revision
    batch_context_generation: Revision
    correction_url: Annotated[str, Field(max_length=4096)]
    case_url: Annotated[str, Field(max_length=4096)]


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_member")
        result[key] = value
    return result


def parse_command(body: bytes) -> CorrectionCommand:
    """Reject noncanonical JSON shapes before Pydantic can discard duplicates."""
    if len(body) > BODY_LIMIT:
        raise ValueError("body_limit")
    value = json.loads(body, object_pairs_hook=unique_object)
    # JSON-mode strict validation permits UUID strings, without Python coercions.
    return CorrectionCommand.model_validate_json(json.dumps(value, allow_nan=False))
