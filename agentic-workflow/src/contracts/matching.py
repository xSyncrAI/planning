"""Local matching observations, never production authority or business outcomes."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from src.contracts.business import Attempt, Closed, Id
from src.contracts.extraction import (
    Citation,
    ExtractionRequest,
    ExtractionResult,
    Identity,
)

Token = Annotated[str, Field(min_length=1, max_length=256)]
Relation = Literal["supplier", "po", "po_line"]


class Binding(Closed):
    source_record_id: Id
    record_id: Id


class Confirmation(Closed):
    confirmation_id: Id
    identity: Identity
    relation: Relation
    source: Token
    target_id: Id
    actor_id: Id
    authority_reference: Annotated[
        str, Field(min_length=1, max_length=256, pattern=r"^\S+$")
    ]
    recorded_at: str
    references: Annotated[tuple[Citation, ...], Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def timestamp(self):
        if datetime.fromisoformat(self.recorded_at).tzinfo is None:
            raise ValueError("invalid_confirmation_timestamp")
        return self


class Completeness(Closed):
    identity: Identity
    batch_id: Id
    suppliers: bool
    purchase_orders: bool
    receipts: bool


class MatchingRequest(Closed):
    schema_version: Literal["matching-v1"] = "matching-v1"
    extraction_request: ExtractionRequest
    extraction_result: ExtractionResult
    context: Completeness
    bindings: Annotated[tuple[Binding, ...], Field(max_length=1000)]
    confirmations: Annotated[tuple[Confirmation, ...], Field(max_length=1000)] = ()

    @model_validator(mode="after")
    def membership(self):
        identity = self.extraction_request.identity
        if (
            identity != self.extraction_result.identity
            or identity != self.context.identity
        ):
            raise ValueError("matching_identity_mismatch")
        refs = [
            r
            for d in self.extraction_request.documents
            for r in d.records
            if r.kind in {"supplier", "po", "receipt"}
        ]
        if len(refs) > 1000:
            raise ValueError("reference_limit")
        if {b.source_record_id for b in self.bindings} != {
            r.source_record_id for r in refs
        }:
            raise ValueError("binding_membership")
        if len({b.source_record_id for b in self.bindings}) != len(self.bindings):
            raise ValueError("duplicate_binding")
        if len({b.record_id for b in self.bindings}) != len(self.bindings):
            raise ValueError("duplicate_record_id")
        if len({c.confirmation_id for c in self.confirmations}) != len(
            self.confirmations
        ):
            raise ValueError("duplicate_confirmation")
        seen = set()
        for c in self.confirmations:
            if c.identity != identity or (c.relation, c.source) in seen:
                raise ValueError("invalid_confirmation_scope")
            seen.add((c.relation, c.source))
        return self


class Reference(Closed):
    kind: Literal["supplier", "po", "receipt"]
    key: tuple[Token, ...]
    record_ids: tuple[Id, ...]
    source_record_ids: tuple[Id, ...]
    values: dict[str, str | int | None]
    references: tuple[Citation, ...]
    issues: tuple[Token, ...]
    usable: bool
    # Potential PO targets preserve conflict scope without choosing a winning row.
    po_keys: tuple[tuple[str, ...], ...] = ()


class Link(Closed):
    relation: Relation
    source: Token
    target_id: Id | None
    confirmed: bool
    method: Literal["exact", "reviewer"] | None
    references: tuple[Citation, ...] = ()
    field_paths: tuple[Token, ...] = ()
    correction_ids: tuple[Id, ...] = ()
    confirmation_id: Id | None = None
    issues: tuple[Token, ...] = ()

    @model_validator(mode="after")
    def consistent(self):
        if self.confirmed != (self.target_id is not None and self.method is not None):
            raise ValueError("invalid_link_confirmation")
        if (self.method == "reviewer") != (self.confirmation_id is not None):
            raise ValueError("invalid_confirmation_basis")
        return self


class Candidates(Closed):
    source: Token
    candidate_ids: Annotated[tuple[Id, ...], Field(max_length=1000)]
    complete: bool
    basis: Token
    uncertainty_scope: Literal["none", "candidates", "supplier", "batch"]


class ReceiptAssociation(Closed):
    receipt_id: Id
    po_line_id: Id | None
    usable: bool
    complete: bool
    issues: tuple[Token, ...]


class SuggestedLink(Closed):
    relation: Relation
    source: Token
    target_id: Id
    references: Annotated[tuple[Citation, ...], Field(min_length=1, max_length=10000)]


class Suggestions(Closed):
    links: Annotated[tuple[SuggestedLink, ...], Field(max_length=1000)] = ()


class SuggestionInput(Closed):
    allowed: tuple[SuggestedLink, ...]
    source_references: tuple[Citation, ...] = ()


class MatchingResult(Closed):
    schema_version: Literal["matching-v1"] = "matching-v1"
    identity: Identity
    batch_id: Id
    links: tuple[Link, ...]
    confirmations: tuple[Confirmation, ...] = ()
    candidates: tuple[Candidates, ...]
    references: tuple[Reference, ...]
    receipts: tuple[ReceiptAssociation, ...]
    receipt_context_complete: bool
    blockers: tuple[Token, ...]
    suggestions: Suggestions = Suggestions()
    warnings: tuple[Token, ...] = ()
    attempts: Annotated[tuple[Attempt, ...], Field(max_length=6)] = ()
    steps: tuple[Token, ...] = ()
    production_eligible: Literal[False] = False
