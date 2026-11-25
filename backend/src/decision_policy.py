"""Semantic evidence scope and full-analysis decision eligibility.

This representation excludes execution IDs; it never treats missing lineage as
an equivalent scope. The caller must supply a verified accepted result/envelope.
"""

import json

from src.contracts.business_transport import fingerprint

BASIS_VERSION = "decision-scope-v1"


def semantic_basis(check, payload, envelope):
    nodes = {n["id"]: n for n in payload["provenance"]}
    visiting = set()
    cache = {}

    def lineage(key):
        if key in visiting or key not in nodes:
            raise ValueError("unprovable_decision_basis")
        if key in cache:
            return cache[key]
        visiting.add(key)
        node = nodes[key]
        value = {k: node.get(k) for k in ("kind", "citation", "authority_id", "value")}
        value["parents"] = sorted(
            (lineage(p) for p in node.get("parents", [])),
            key=lambda p: json.dumps(p, sort_keys=True),
        )
        visiting.remove(key)
        cache[key] = value
        return value

    basis = {
        "version": BASIS_VERSION,
        "rule": envelope["request"]["configuration"]["definition_fingerprint"],
        "rule_version": payload["versions"]["rule"],
        "check": {
            k: check.get(k)
            for k in (
                "scope",
                "subject",
                "check_type",
                "compared",
                "issue_category",
                "tolerance",
            )
        },
        "codes": sorted(check.get("codes", [])),
        "participants": sorted(
            check["participants"], key=lambda p: json.dumps(p, sort_keys=True)
        ),
        "lineage": sorted(
            (lineage(p) for p in check["provenance_ids"]),
            key=lambda p: json.dumps(p, sort_keys=True),
        ),
    }
    if not basis["lineage"]:
        raise ValueError("unprovable_decision_basis")
    return basis


def basis_fingerprint(check, payload, envelope):
    return fingerprint(semantic_basis(check, payload, envelope))


def eligibility(payload, case_id, resolved_ids=()):
    """Evaluate all relevant checks; unknown blocker codes cannot be discharged."""
    involved = [
        c
        for c in payload["checks"]
        if any(str(p["case_id"]) == str(case_id) for p in c["participants"])
    ]
    if not involved:
        raise ValueError("missing_required_business_checks")
    resolved_ids = set(resolved_ids)
    eligible, blocked, discharged_codes = [], [], set()
    for check in involved:
        if check["execution_state"] == "completed" and check["result"] == "pass":
            continue
        business = (
            check["execution_state"] == "completed"
            and check["result"] == "fail"
            and check.get("issue_category") == "business"
        )
        if business and check["id"] in resolved_ids:
            discharged_codes.add(check["check_type"] + ":" + check["subject"])
        else:
            blocked.append(check["id"])
            if business:
                eligible.append(check["id"])
    remaining_codes = set(payload["blockers"][str(case_id)]) - discharged_codes
    return dict(
        eligible=eligible,
        blocked=blocked,
        blocker_codes=sorted(remaining_codes),
        can_close=not blocked and not remaining_codes,
    )
