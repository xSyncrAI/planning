"""Evaluator-only tooling. Never imported by application or workflow services."""

SCORING_VERSION = "evaluation-064-v1"


class EvaluationError(Exception):
    """Redacted public error code; no private values in the message."""
