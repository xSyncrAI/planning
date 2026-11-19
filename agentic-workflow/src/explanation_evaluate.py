"""Explicit small development evaluation; labels join only after runtime execution."""

import argparse
import asyncio
import json
import time
from decimal import Decimal
from pathlib import Path

from src.contracts.explanation import MAX_BYTES, ExplanationAttempt, ExplanationRequest
from src.workflows.business_budget import Budget
from src.workflows.explanation import ExplanationRunner, validate_result


def score(result, verified, labels=None):
    """Post-run comparator: labels are never passed into the graph or adapter."""
    valid = True
    try:
        validate_result(result, verified, Budget())
    except (ValueError, TypeError):
        valid = False
    required = {c.id for c in verified.checks if c.result != "pass"}
    selected = set(result.selected_ids)
    nodes = {p.id: p for p in verified.provenance}
    references_valid = all(
        key in nodes for f in result.findings for key in f.check.references
    )
    observed = {c.id: c for c in result.reconciliation.checks}
    label_errors = []
    for key, expected in (labels or {}).items():
        check = observed.get(key)
        if check is None or any(
            check.model_dump(mode="json").get(k) != v for k, v in expected.items()
        ):
            label_errors.append(key)
    return dict(
        claim_validity=1.0 if valid else 0.0,
        reference_validity=1.0 if valid and references_valid else 0.0,
        required_coverage=len(required & selected) / len(required) if required else 1.0,
        label_errors=label_errors,
        selected_passing=sum(
            f.check.result == "pass" and f.check.id in selected for f in result.findings
        ),
        available_passing=sum(f.check.result == "pass" for f in result.findings),
    )


async def evaluate(
    requests,
    *,
    provider_factory=None,
    labels=None,
    max_cases=10,
    ceiling=Decimal("0"),
    input_rate=Decimal("0"),
    output_rate=Decimal("0"),
    input_tokens=12000,
    output_tokens=8192,
):
    if not 1 <= len(requests) <= max_cases <= 10:
        raise ValueError("evaluation_case_limit")
    if any(not x.is_finite() or x < 0 for x in (ceiling, input_rate, output_rate)):
        raise ValueError("invalid_spending_configuration")
    if provider_factory and (ceiling <= 0 or input_rate <= 0 or output_rate <= 0):
        raise ValueError("explicit_spending_basis_required")
    # Reserve both allowed attempts at full configured token bounds, even when
    # a failed call supplies no usage. Never use missing usage as free capacity.
    per_case = (
        2
        * (Decimal(input_tokens) * input_rate + Decimal(output_tokens) * output_rate)
        / 1000000
    )
    if provider_factory and per_case * len(requests) > ceiling:
        raise ValueError("evaluation_spending_limit")
    reports = []
    for name, request in requests:
        provider = provider_factory() if provider_factory else None
        start = time.monotonic()
        try:
            result = await ExplanationRunner(provider).run(
                request, budget=Budget(attempt_factory=ExplanationAttempt)
            )
        finally:
            if provider is not None and hasattr(provider, "close"):
                await provider.close()
        metrics = score(result, request.reconciliation_result, (labels or {}).get(name))
        reports.append(
            dict(
                case=name,
                **metrics,
                method=result.method,
                fallback=result.method == "deterministic_fallback",
                latency_seconds=time.monotonic() - start,
                attempts=len(result.attempts),
                model_version=result.model_version,
                prompt_version=result.prompt_version,
                provider_records=[
                    r.model_dump(mode="json") for r in result.provider_records
                ],
            )
        )
    return dict(
        cases=reports,
        case_count=len(reports),
        claim_validity=sum(r["claim_validity"] for r in reports) / len(reports),
        reference_validity=sum(r["reference_validity"] for r in reports) / len(reports),
        required_coverage=sum(r["required_coverage"] for r in reports) / len(reports),
        fallback_rate=sum(r["fallback"] for r in reports) / len(reports),
        attempts=sum(r["attempts"] for r in reports),
        reserved_cost_usd=str(
            per_case * len(reports) if provider_factory else Decimal("0")
        ),
        spending_ceiling_usd=str(ceiling),
        pricing_basis={
            "input_usd_per_million": str(input_rate),
            "output_usd_per_million": str(output_rate),
        },
        heldout_acceptance=False,
        selection_utility=(
            "Inspect selected_passing/available_passing; no quality score inferred"
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("requests", nargs="+", type=Path)
    p.add_argument(
        "--provider", choices=["deterministic", "openai"], default="deterministic"
    )
    p.add_argument("--labels", type=Path)
    p.add_argument("--max-cost-usd", type=Decimal, default=Decimal("0"))
    p.add_argument("--input-usd-per-million", type=Decimal, default=Decimal("0"))
    p.add_argument("--output-usd-per-million", type=Decimal, default=Decimal("0"))
    args = p.parse_args()
    try:
        if not 1 <= len(args.requests) <= 10 or len(
            {f.stem for f in args.requests}
        ) != len(args.requests):
            raise ValueError("evaluation_case_limit")
        requests = []
        for file in args.requests:
            with file.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("evaluation_input_limit")
            requests.append((file.stem, ExplanationRequest.model_validate_json(raw)))
        labels = None
        if args.labels:
            if args.labels.stat().st_size > MAX_BYTES:
                raise ValueError("evaluation_label_limit")
            labels = json.loads(args.labels.read_bytes())
        factory = None
        caps = {}
        if args.provider == "openai":
            from src.explanation_config import ExplanationSettings
            from src.workflows.explanation_provider import OpenAIPresenter

            settings = ExplanationSettings.load()

            def factory():
                return OpenAIPresenter(settings)

            caps = dict(
                input_tokens=settings.input_tokens, output_tokens=settings.output_tokens
            )
        report = asyncio.run(
            evaluate(
                requests,
                provider_factory=factory,
                labels=labels,
                ceiling=args.max_cost_usd,
                input_rate=args.input_usd_per_million,
                output_rate=args.output_usd_per_million,
                **caps,
            )
        )
    except Exception:
        print('{"error":"explanation_evaluation_failed"}')
        return 1
    print(json.dumps(report))
    return int(
        any(
            r["claim_validity"] != 1
            or r["reference_validity"] != 1
            or r["required_coverage"] != 1
            or r["label_errors"]
            for r in report["cases"]
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
