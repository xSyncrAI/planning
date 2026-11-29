"""Explicit frozen settings; never discovers provider credentials from the environment."""

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID

from synthetic.evaluation import SCORING_VERSION, EvaluationError


def exact_keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise EvaluationError("invalid_config_keys")


def positive(value):
    if type(value) is not int or not 0 < value <= 10**9:
        raise EvaluationError("invalid_positive_integer")


def money(value):
    try:
        if not isinstance(value, str) or len(value) > 40:
            raise ValueError
        result = Decimal(value)
        if not result.is_finite() or result < 0:
            raise ValueError
        return result
    except (InvalidOperation, ValueError):
        raise EvaluationError("invalid_money") from None


@dataclass(frozen=True)
class Provider:
    stage: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    max_attempts: int
    reserve_per_attempt_usd: str

    @classmethod
    def parse(cls, raw):
        exact_keys(raw, cls.__dataclass_fields__)
        item = cls(**raw)
        if item.stage not in {"extraction", "matching", "explanation"}:
            raise EvaluationError("invalid_provider_stage")
        if item.provider not in {"none", "stub", "openai", "anthropic"}:
            raise EvaluationError("invalid_provider_mode")
        if not isinstance(item.model, str) or not item.model or len(item.model) > 80:
            raise EvaluationError("invalid_model")
        for value in (item.input_tokens, item.output_tokens, item.max_attempts):
            positive(value)
        if item.max_attempts > 6 or item.input_tokens > 12000 or item.output_tokens > 8192:
            raise EvaluationError("provider_limit_exceeded")
        reservation = money(item.reserve_per_attempt_usd)
        if item.provider in {"openai", "anthropic"} and reservation == 0:
            raise EvaluationError("paid_reservation_required")
        return item


@dataclass(frozen=True)
class Configuration:
    dataset_version: str
    cohort: str
    organization_id: str
    versions: dict
    providers: tuple[Provider, ...]
    timeout_seconds: int
    spend_ceiling_usd: str
    repetitions: int
    scoring_version: str
    independence_attested: bool
    rehearsal_digest: str | None

    @classmethod
    def parse(cls, raw):
        exact_keys(raw, cls.__dataclass_fields__)
        try:
            UUID(raw["organization_id"])
        except (ValueError, TypeError, AttributeError):
            raise EvaluationError("invalid_organization") from None
        if raw["cohort"] not in {"development", "independent_heldout", "compromised"}:
            raise EvaluationError("invalid_cohort")
        if not isinstance(raw["dataset_version"], str) or not raw["dataset_version"]:
            raise EvaluationError("invalid_dataset")
        exact_keys(raw["versions"], {"software", "graph", "policy", "parser", "prompt"})
        if any(not isinstance(v, str) or not v or len(v) > 128 for v in raw["versions"].values()):
            raise EvaluationError("invalid_version")
        if not isinstance(raw["providers"], list):
            raise EvaluationError("invalid_providers")
        providers = tuple(Provider.parse(p) for p in raw["providers"])
        if {p.stage for p in providers} != {"extraction", "matching", "explanation"} or len(providers) != 3:
            raise EvaluationError("provider_stages_required")
        positive(raw["timeout_seconds"])
        positive(raw["repetitions"])
        if raw["repetitions"] > 100:
            raise EvaluationError("repetition_limit_exceeded")
        ceiling = money(raw["spend_ceiling_usd"])
        if raw["scoring_version"] != SCORING_VERSION:
            raise EvaluationError("unsupported_scoring_version")
        if type(raw["independence_attested"]) is not bool:
            raise EvaluationError("invalid_attestation")
        digest = raw["rehearsal_digest"]
        if digest is not None and (
            not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise EvaluationError("invalid_rehearsal_digest")
        if raw["cohort"] == "independent_heldout":
            if not raw["independence_attested"] or digest is None:
                raise EvaluationError("heldout_preflight_required")
            if (
                next(p for p in providers if p.stage == "extraction").provider not in {"openai", "anthropic"}
                or ceiling <= 0
            ):
                raise EvaluationError("heldout_provider_required")
        if any(p.provider in {"openai", "anthropic"} for p in providers) and ceiling <= 0:
            raise EvaluationError("paid_ceiling_required")
        return cls(**{**raw, "providers": providers})

    def as_dict(self):
        result = asdict(self)
        result["providers"] = [asdict(p) for p in self.providers]
        return result


def deployment_matches(config, manifest):
    extraction = next(p for p in config.providers if p.stage == "extraction")
    profile = manifest.get("extraction_configuration")
    if any(p.provider != "none" for p in config.providers if p.stage != "extraction"):
        raise EvaluationError("unsupported_integrated_provider_stage")
    if extraction.provider == "stub":
        if not manifest.get("offline_pdf") or config.cohort == "independent_heldout":
            raise EvaluationError("provider_mode_mismatch")
    elif extraction.provider == "openai":
        if manifest.get("offline_pdf") or not profile or profile["model"] != extraction.model:
            raise EvaluationError("provider_mode_mismatch")
        if (
            profile["limits"]["input_tokens"],
            profile["limits"]["output_tokens"],
            profile["limits"]["document_requests"],
        ) != (extraction.input_tokens, extraction.output_tokens, extraction.max_attempts):
            raise EvaluationError("provider_limits_mismatch")
        required = (
            Decimal(profile["input_usd_per_million"]) * extraction.input_tokens
            + Decimal(profile["output_usd_per_million"]) * extraction.output_tokens
        ) / 1000000
        if money(extraction.reserve_per_attempt_usd) < required:
            raise EvaluationError("insufficient_attempt_reservation")
    elif extraction.provider != "none":
        raise EvaluationError("unsupported_integrated_provider_stage")
