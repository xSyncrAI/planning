"""One server-side capacity selection for readiness and transactional admission.

The large-CSV capability is deliberately not enabled by changing legacy limits.
New admission must negotiate its versioned executor before selecting that lane.
"""


def limits(settings, *, pdf=False, csv=None):
    caps = dict(
        cases=settings.analysis_max_cases,
        lines=settings.analysis_max_lines,
        snapshot_bytes=settings.analysis_max_snapshot_bytes,
        request_bytes=settings.analysis_max_request_bytes,
    )
    matching = settings.matching_configuration
    large_csv = getattr(settings, "large_csv_enabled", False) if csv is None else csv
    if pdf:
        caps["extraction"] = settings.extraction_configuration.model_dump(mode="json")
        caps["cases"] = min(caps["cases"], 100)
        caps["lines"] = min(caps["lines"], 1000)
    elif large_csv:
        caps["matching"] = matching.model_dump(mode="json")
        caps["cases"] = min(caps["cases"], 100)
        caps["lines"] = min(caps["lines"], 1000)
    elif matching.mode == "openai":
        caps["matching"] = matching.model_dump(mode="json")
        caps["cases"] = min(caps["cases"], matching.limits.registry_cases)
    return caps


def apply_readiness(value, caps):
    """Add capacity without weakening any provenance or owner checks."""
    value = {**value, "reason_codes": list(value["reason_codes"])}
    value["invoice_limit"] = caps["cases"]
    if value["invoice_count"] > caps["cases"]:
        value["allowed"] = False
        if "analysis_capacity_exceeded" not in value["reason_codes"]:
            value["reason_codes"].append("analysis_capacity_exceeded")
    return value
