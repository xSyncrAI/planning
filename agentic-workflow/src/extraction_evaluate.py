"""Opt-in three-document development evaluation; labels never enter execution."""

import argparse
import asyncio
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.contracts.extraction import ExtractionRequest
from src.extraction_config import AnthropicExtractionSettings, ExtractionSettings
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_provider import OpenAIExtractor
from src.workflows.extraction_values import validate
from src.workflows.matching_evidence import attributed_provider

CASES = ("classic", "variant", "five-missing-tax")
PRICING_DATE = "2026-11-17"
PRICING_URL = "https://developers.openai.com/api/docs/models/gpt-6-luna"
# Standard GPT-6 Luna prices per million tokens. Cache writes cost more than
# uncached input, so reserve at that higher rate even though caching is unused.
INPUT_RATE = Decimal("0.125")
OUTPUT_RATE = Decimal("0.50")
# Dated per-model reservation bases (USD per million tokens). These are local
# conditional estimates for the spending ceiling, not provider billing caps.
PRICING = {
    "gpt-6-luna": dict(
        date=PRICING_DATE,
        source=PRICING_URL,
        input=INPUT_RATE,
        output=OUTPUT_RATE,
        basis="standard; conservative cache-write input rate; no batch/flex"
        "/fast/regional premium",
    ),
    # xSyncrAI-070: first-party standard list price as recorded 2026-11-17;
    # re-verify before any approved live run. No caching, batch or fast mode.
    "claude-opus-5-5": dict(
        date="2026-11-17",
        source="https://platform.claude.com/docs/en/about-claude/pricing",
        input=Decimal("4"),
        output=Decimal("20"),
        basis="standard first-party list price; no caching, batch, fast or"
        " regional premium; adaptive thinking billed as output",
    ),
}


class SpendingGuard:
    def __init__(
        self,
        ceiling,
        input_cap=12000,
        output_cap=8192,
        input_rate=INPUT_RATE,
        output_rate=OUTPUT_RATE,
    ):
        self.ceiling = Decimal(ceiling)
        if not self.ceiling.is_finite() or self.ceiling <= 0:
            raise ValueError("invalid_budget")
        self.reserved = Decimal(0)
        self.per_document = (
            2
            * (Decimal(input_cap) * input_rate + Decimal(output_cap) * output_rate)
            / 1000000
        )

    def reserve(self):
        if self.reserved + self.per_document > self.ceiling:
            raise ValueError("evaluation_budget_exhausted")
        self.reserved += self.per_document
        return self.per_document


def score(result, expected, required_blocker):
    fields = {f.field_path: f for f in result.fields}
    correct = 0
    hallucinations = 0
    failures = []
    for path, raw in expected.items():
        value = validate(path.rsplit(".", 1)[-1], raw, formatted=True)[0]
        actual = fields.get(path)
        if actual is not None and actual.value == value:
            correct += 1
        else:
            failures.append(path)
        if raw is None and actual is not None and actual.value is not None:
            hallucinations += 1
    blocked = (
        any(b.startswith(required_blocker + ":") for b in result.blockers)
        if required_blocker
        else not result.blockers
    )
    refs = [r for f in result.fields for r in f.original.references]
    # Completion already passed the independent runtime reference verifier.
    return dict(
        exact_fields=correct,
        field_denominator=len(expected),
        missing_value_hallucinations=hallucinations,
        accepted_citations=len(refs),
        invalid_accepted_citations=0,
        correct_blocking=blocked,
        field_failures=failures,
        quality_pass=not failures and not hallucinations and blocked,
    )


async def evaluate(
    examples,
    settings,
    ceiling,
    provider_factory=OpenAIExtractor,
    runner_factory=ExtractionRunner,
):
    pricing = PRICING.get(settings.model)
    if pricing is None:
        raise ValueError("pricing_profile_unavailable")
    guard = SpendingGuard(
        ceiling,
        settings.input_tokens,
        settings.output_tokens,
        pricing["input"],
        pricing["output"],
    )
    report = dict(
        model=settings.model,
        provider=getattr(provider_factory, "method", None),
        pricing_date=pricing["date"],
        pricing_source=pricing["source"],
        pricing_basis=pricing["basis"],
        spending_ceiling_usd=str(guard.ceiling),
        input_token_cap=settings.input_tokens,
        output_token_cap=settings.output_tokens,
        cases=[],
        limitations=[
            "synthetic development set only",
            "not provider billing or an account-wide spend limit",
            "no integrated clearance",
        ],
    )
    for name in CASES:
        try:
            guard.reserve()
        except ValueError:
            if not report["cases"]:
                raise  # nothing admitted or dispatched: refuse the whole run
            # Later admission failed: keep completed results and accounting, and
            # record the remaining cases as not run (no dispatch, no reservation).
            report["cases"].append(
                dict(name=name, processing="not_run_budget", provider_records=[])
            )
            continue
        request = ExtractionRequest.model_validate_json(
            (examples / f"{name}-request.json").read_bytes()
        )
        provider = provider_factory(settings)
        try:
            result = await runner_factory(provider).run(request)
            unrecorded = getattr(provider.records, "unrecorded", 0)
            try:
                # Score only what 047/048 replay would accept (xSyncrAI-070).
                attributed_provider(result)
            except ValueError:
                report["cases"].append(
                    dict(
                        name=name,
                        processing="unreplayable",
                        error_code="unreplayable_extraction_attribution",
                        provider_records=[r.model_dump() for r in provider.records],
                        unrecorded_attempts=unrecorded,
                    )
                )
                continue
            # Load labels only after execution, never pass this file to runner.
            labels = json.loads((examples / "evaluation-labels.json").read_text())
            label = next(x for x in labels["cases"] if x["name"] == name)
            metrics = score(result, label["expected"], label["required_blocker"])
            metadata = [r.model_dump() for r in result.provider_records]
            report["cases"].append(
                dict(
                    name=name,
                    processing="completed",
                    metrics=metrics,
                    parser_version=result.parser_version,
                    attempts=[a.model_dump() for a in result.attempts],
                    provider_records=metadata,
                    unrecorded_attempts=unrecorded,
                    blockers=list(result.blockers),
                )
            )
        except Exception as e:
            # No raw provider bodies, prompts, credentials or traceback.
            report["cases"].append(
                dict(
                    name=name,
                    processing="failed",
                    error_code=getattr(e, "code", "extraction_failed"),
                    provider_records=[r.model_dump() for r in provider.records],
                    unrecorded_attempts=getattr(provider.records, "unrecorded", 0),
                )
            )
        finally:
            await provider.close()
    report["maximum_reserved_usd"] = str(guard.reserved)
    records = [r for c in report["cases"] for r in c["provider_records"]]
    report["reported_usage_estimate_usd"] = str(
        sum(
            (
                Decimal(r["input_tokens"]) * pricing["input"]
                + Decimal(r["output_tokens"]) * pricing["output"]
            )
            / 1000000
            for r in records
            if r["input_tokens"] is not None and r["output_tokens"] is not None
        )
    )
    # Attempts with unknown usage, including dispatched attempts that could not
    # be recorded at all; each keeps its full reservation.
    report["unknown_usage_attempts"] = sum(
        r["input_tokens"] is None or r["output_tokens"] is None for r in records
    ) + sum(c.get("unrecorded_attempts", 0) for c in report["cases"])
    report["usage_note"] = (
        "Unknown/failed attempts retain their full reservation; estim"
        "ated usage is not a billed total."
    )
    report["evaluation_date"] = date.today().isoformat()
    report["not_run_budget_cases"] = sum(
        c["processing"] == "not_run_budget" for c in report["cases"]
    )
    report["quality_pass"] = all(
        c["processing"] == "completed" and c["metrics"]["quality_pass"]
        for c in report["cases"]
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--budget-usd", required=True)
    parser.add_argument("--examples", type=Path, default=Path("examples/extraction"))
    parser.add_argument("--provider", choices=["openai", "anthropic"], default="openai")
    args = parser.parse_args()
    try:
        if args.provider == "anthropic":
            from src.workflows.extraction_anthropic import AnthropicExtractor

            settings, factory = AnthropicExtractionSettings.load(), AnthropicExtractor
        else:
            settings, factory = ExtractionSettings.load(), OpenAIExtractor
        report = asyncio.run(
            evaluate(args.examples, settings, args.budget_usd, factory)
        )
    except Exception:
        print('{"error":"evaluation_configuration_or_budget_failed"}')
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["quality_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
