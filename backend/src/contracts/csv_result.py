"""Application consumer for the additive CSV lane; legacy limits stay intact."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from src.contracts.business_transport import Fingerprint
from src.contracts.business_v2 import (
    BusinessCheckV2,
    BusinessFindingV2,
    BusinessProvenanceV2,
    BusinessVersionsV2,
)
from src.contracts.business_v3 import BusinessResultV3, MatchingInvestigation


class CsvVersions(BusinessVersionsV2):
    extraction: Literal["csv-extraction-v2"] = "csv-extraction-v2"
    matching: Literal["csv-matching-v2"] = "csv-matching-v2"
    reconciliation: Literal["csv-reconciliation-v2"] = "csv-reconciliation-v2"
    explanation: Literal["csv-explanation-v1"] = "csv-explanation-v1"


class CsvProvenance(BusinessProvenanceV2):
    # One DAG node can retain all original dependencies for 19,000 CSV fields.
    parents: Annotated[list[str], Field(max_length=25000)] = []


class CsvCaseResult(BusinessResultV3):
    transport_version: Literal["durable-csv-case-result-v1"] = (
        "durable-csv-case-result-v1"
    )
    mapping_version: Literal["application-csv-source-v1"] = "application-csv-source-v1"
    graph_version: Literal["csv-batch-pipeline-v1"] = "csv-batch-pipeline-v1"
    execution_kind: Literal["csv-batch-business"] = "csv-batch-business"
    parent_fingerprint: Fingerprint
    reconciliation_fingerprint: Fingerprint
    versions: CsvVersions = CsvVersions()
    investigations: Annotated[
        list[MatchingInvestigation], Field(min_length=1, max_length=100)
    ]
    checks: Annotated[list[BusinessCheckV2], Field(min_length=1, max_length=50000)]
    provenance: Annotated[list[CsvProvenance], Field(max_length=100000)]
    explanations: Annotated[list[BusinessFindingV2], Field(max_length=50000)]
    selected_ids: Annotated[list[UUID], Field(max_length=50000)]
