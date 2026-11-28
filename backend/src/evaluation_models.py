"""Strict public aggregate contract. This module never loads ground truth."""

import json
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_BYTES = 1048576
Count = Annotated[int, Field(strict=True, ge=0, le=10**12)]
Identity = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")]
Value = Annotated[
    str, Field(pattern=r"^(0|[1-9][0-9]*)(\.[0-9]{1,12})?$", max_length=40)
]
Path = Literal["csv", "pdf", "paired"]
Stage = Literal["initial", "correction", "duplicate_rejection", "issue_resolution"]
Suite = Literal["business", "structure", "unsupported", "recovery"]
Category = Literal[
    "all",
    "price",
    "quantity",
    "arithmetic",
    "duplicate",
    "missing_po",
    "supplier",
    "field_validation",
    "structure",
    "unsupported",
    "recovery",
]
Measure = Literal[
    "unsafe_auto_clear_rate",
    "unsafe_review_required_rate",
    "exception_precision",
    "exception_recall",
    "extraction_value_correctness",
    "matching_correctness",
    "evidence_traceability",
    "localization_availability",
    "localization_accuracy",
    "structured_output_validity",
    "latency",
    "retries",
    "failure_isolation",
    "paired_agreement",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Sample(Strict):
    path: Path
    stage: Stage
    suite: Suite
    cases: Count
    families: Count
    batches: Count
    executions: Count
    completed: Count
    extraction_failed: Count
    processing_failed: Count
    abstained: Count

    @model_validator(mode="after")
    def counts(self):
        if self.families > self.cases or self.batches > self.families:
            raise ValueError("invalid_sample_counts")
        if self.cases > self.executions:
            raise ValueError("missing_case_executions")
        if (
            sum(
                (
                    self.completed,
                    self.extraction_failed,
                    self.processing_failed,
                    self.abstained,
                )
            )
            != self.executions
        ):
            raise ValueError("execution_partition_mismatch")
        return self


class Metric(Strict):
    id: Measure
    path: Path
    stage: Stage
    suite: Suite
    category: Category = "all"
    unit: Literal[
        "invoice_case",
        "invoice_line",
        "field",
        "claim",
        "execution",
        "shared_po_line_check",
        "paired_case",
        "milliseconds",
        "attempt",
    ]
    statistic: Literal["ratio", "count", "mean", "p50", "p95"] = "ratio"
    status: Literal["measured", "unmeasured", "undefined"]
    reason: (
        Literal[
            "not_measured", "no_provider_boxes", "zero_denominator", "not_applicable"
        ]
        | None
    ) = None
    value: Value | None = None
    numerator: Count | None = None
    denominator: Count | None = None
    sample_count: Count | None = None

    @model_validator(mode="after")
    def semantics(self):
        if self.status == "unmeasured":
            if self.reason not in {
                "not_measured",
                "no_provider_boxes",
                "not_applicable",
            }:
                raise ValueError("unmeasured_reason_required")
            if any(
                x is not None
                for x in (
                    self.value,
                    self.numerator,
                    self.denominator,
                    self.sample_count,
                )
            ):
                raise ValueError("unmeasured_values_must_be_null")
        elif self.status == "undefined":
            if (
                self.statistic != "ratio"
                or self.reason != "zero_denominator"
                or self.denominator != 0
                or self.numerator != 0
                or self.value is not None
                or self.sample_count is not None
            ):
                raise ValueError("invalid_undefined_ratio")
        else:
            if self.reason is not None or self.value is None:
                raise ValueError("invalid_measured_value")
            value = Decimal(self.value)
            if self.statistic == "ratio":
                if (
                    self.numerator is None
                    or not self.denominator
                    or self.numerator > self.denominator
                    or self.sample_count is not None
                ):
                    raise ValueError("invalid_ratio_counts")
                expected = Decimal(self.numerator) / self.denominator
                if abs(value - expected) > Decimal("0.000000000001"):
                    raise ValueError("ratio_mismatch")
            elif self.statistic == "count":
                if (
                    self.numerator is None
                    or value != self.numerator
                    or self.denominator is not None
                    or self.sample_count is not None
                ):
                    raise ValueError("invalid_count_metric")
            elif (
                not self.sample_count
                or self.numerator is not None
                or self.denominator is not None
            ):
                raise ValueError("invalid_distribution_metric")
        if self.id == "latency" and (
            self.unit != "milliseconds" or self.statistic not in {"mean", "p50", "p95"}
        ):
            raise ValueError("invalid_latency_unit")
        if self.id == "retries" and (
            self.unit != "attempt" or self.statistic != "count"
        ):
            raise ValueError("invalid_retry_unit")
        if self.id not in {"latency", "retries"} and self.statistic != "ratio":
            raise ValueError("ratio_measure_required")
        if self.id == "paired_agreement" and (
            self.path != "paired" or self.unit != "paired_case"
        ):
            raise ValueError("invalid_agreement_scope")
        if self.id in {"exception_precision", "exception_recall"} and (
            self.suite != "business"
            or self.category in {"all", "structure", "unsupported", "recovery"}
        ):
            raise ValueError("business_category_required")
        return self


class Versions(Strict):
    software: Identity
    graph: Identity
    policy: Identity
    provider: Literal["none", "stub", "openai", "anthropic", "mixed"]
    model: Identity


class Aggregate(Strict):
    cases: Count
    families: Count
    batches: Count
    samples: list[Sample] = Field(min_length=1, max_length=500)
    metrics: list[Metric] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def scopes(self):
        if self.families > self.cases or self.batches > self.families:
            raise ValueError("invalid_cohort_counts")
        keys = [(x.path, x.stage, x.suite) for x in self.samples]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate_sample_scope")
        for sample in self.samples:
            if (
                sample.cases > self.cases
                or sample.families > self.families
                or sample.batches > self.batches
            ):
                raise ValueError("sample_exceeds_cohort")
        metric_keys = [
            (x.id, x.path, x.stage, x.suite, x.category, x.statistic)
            for x in self.metrics
        ]
        if len(set(metric_keys)) != len(metric_keys):
            raise ValueError("duplicate_metric_scope")
        for m in self.metrics:
            key = (m.path, m.stage, m.suite)
            if key not in keys:
                raise ValueError("metric_without_sample")
            sample = self.samples[keys.index(key)]
            if m.status == "unmeasured":
                continue
            if m.id in {"structured_output_validity", "failure_isolation"}:
                if m.unit != "execution" or m.denominator != sample.executions:
                    raise ValueError("execution_denominator_mismatch")
            if m.id == "unsafe_review_required_rate" and (
                m.unit != "invoice_case" or m.denominator > sample.cases
            ):
                raise ValueError("invalid_review_required_denominator")
            if m.id == "unsafe_auto_clear_rate" and (
                m.unit != "invoice_case" or m.denominator > sample.cases
            ):
                raise ValueError("invalid_auto_clear_denominator")
        return self


class BatchSlice(Strict):
    batch_id: UUID
    aggregate: Aggregate

    @model_validator(mode="after")
    def one_batch(self):
        if self.aggregate.batches != 1:
            raise ValueError("batch_slice_requires_one_batch")
        return self


class Report(Strict):
    schema_version: Literal["evaluation-v1"] = "evaluation-v1"
    organization_id: UUID
    run_id: UUID
    dataset_version: Identity
    executed_at: datetime
    frozen_at: datetime | None
    cohort: Literal["independent_heldout", "development", "compromised"]
    versions: Versions
    limitations: list[
        Literal[
            "small_synthetic_cohort",
            "known_scenarios_only",
            "dependent_families",
            "development_verification",
            "cohort_compromised",
            "no_layout_generalization",
        ]
    ] = Field(min_length=1, max_length=6)
    aggregate: Aggregate
    batch_slices: list[BatchSlice] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def integrity(self):
        if self.executed_at.tzinfo is None or (
            self.frozen_at is not None and self.frozen_at.tzinfo is None
        ):
            raise ValueError("timezone_required")
        if self.cohort == "independent_heldout" and (
            self.frozen_at is None
            or self.frozen_at > self.executed_at
            or "development_verification" in self.limitations
            or "cohort_compromised" in self.limitations
        ):
            raise ValueError("independent_cohort_not_frozen")
        if "small_synthetic_cohort" not in self.limitations:
            raise ValueError("synthetic_limitation_required")
        if self.cohort == "development" and (
            "development_verification" not in self.limitations
        ):
            raise ValueError("development_label_required")
        if (
            self.cohort == "compromised"
            and "cohort_compromised" not in self.limitations
        ):
            raise ValueError("compromised_label_required")
        ids = [s.batch_id for s in self.batch_slices]
        if len(ids) != len(set(ids)) or len(ids) > self.aggregate.batches:
            raise ValueError("invalid_batch_slice_mapping")
        for s in self.batch_slices:
            if (
                s.aggregate.cases > self.aggregate.cases
                or s.aggregate.families > self.aggregate.families
            ):
                raise ValueError("slice_exceeds_cohort")
        return self


def parse_report(raw: bytes) -> Report:
    if len(raw) > MAX_BYTES:
        raise ValueError("evaluation_report_too_large")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result

    return Report.model_validate(json.loads(raw, object_pairs_hook=unique))


def canonical(report: Report) -> bytes:
    raw = json.dumps(
        report.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode()
    if len(raw) > MAX_BYTES:
        raise ValueError("evaluation_report_too_large")
    return raw
