"""Project one globally verified CSV result into application-owned case policy.

No workflow implementation imports, provider calls, or database authority.
"""

import json
from uuid import UUID, uuid5

from src.business_sentences import render
from src.contracts.business_transport import canonical, fingerprint, shared_check_id
from src.contracts.business_v2 import BusinessCheckV2
from src.contracts.csv_result import CsvCaseResult


def project(outcome, envelope):
    parent, req = envelope.parent, envelope.request
    if (
        outcome.snapshot_fingerprint != envelope.parent_fingerprint
        or outcome.organization_id != req.organization_id
        or outcome.batch_id != req.batch_id
        or outcome.snapshot_id != req.snapshot_id
        or set(outcome.case_ids) != {r.case_id for r in parent.requests}
    ):
        raise ValueError("csv_projection_parent_mismatch")
    core = json.loads(outcome.result_json)
    if (
        core.get("schema_version") != "csv-reconciliation-result-v2"
        or core.get("organization_id") != str(req.organization_id)
        or core.get("batch_id") != str(req.batch_id)
        or core.get("snapshot_id") != str(req.snapshot_id)
        or core.get("context_generation") != req.context_generation
        or set(core.get("case_ids", [])) != {str(r.case_id) for r in parent.requests}
        or core.get("production_eligible") is not False
    ):
        raise ValueError("csv_projection_context_mismatch")
    rows = {
        (m["case_id"], "records." + m["source_row_id"]): m["line_id"]
        for m in parent.line_sources
    }
    authorities = {
        link["id"]: link["id"]
        for link in parent.context.links
        if link["state"] == "confirmed"
    }
    # Corrections on an invoice header apply separately to each original row.
    for command in parent.corrections:
        for op in command["operations"]:
            for (case, path), line in rows.items():
                if case != command["case_id"]:
                    continue
                target = op["target"]
                if target.startswith("lines["):
                    if not target.startswith("lines[" + line + "]."):
                        continue
                    name = target.split("].", 1)[1]
                elif target == "links":
                    continue
                else:
                    name = target
                authorities[str(uuid5(UUID(op["id"]), path + "." + name))] = op["id"]
    checks, findings = [], []
    for check in core["checks"]:
        participants = []
        for p in check["participants"]:
            line = rows.get((p["case_id"], p["line"])) if p["line"] else None
            if p["line"] and line is None:
                raise ValueError("csv_projection_foreign_line")
            participants.append(
                dict(case_id=p["case_id"], line_id=line, role=p["role"])
            )
        identity = (
            shared_check_id(
                req.snapshot_id,
                req.configuration.rule_set_id,
                check["check_type"],
                check["subject"],
            )
            if check["scope"] == "po_line"
            else uuid5(
                req.snapshot_id,
                canonical(
                    dict(
                        rule=str(req.configuration.rule_set_id),
                        scope=check["scope"],
                        subject=check["subject"],
                        type=check["check_type"],
                    )
                ),
            )
        )
        data = {
            k: check[k]
            for k in (
                "check_type",
                "scope",
                "subject",
                "execution_state",
                "result",
                "issue_category",
                "compared",
                "codes",
                "applicability",
                "tolerance",
            )
        }
        data.update(
            id=str(identity),
            participants=participants,
            provenance_ids=check["references"],
        )
        typed = BusinessCheckV2.model_validate_json(canonical(data))
        checks.append(typed.model_dump(mode="json"))
        findings.append(
            dict(
                check_id=str(identity),
                sentence=render(typed),
                provenance_ids=check["references"],
            )
        )
    provenance = []
    for node in core["provenance"]:
        node = dict(node)
        if node["kind"] == "context":
            node["value"] = req.context_fingerprint
        elif node["kind"] in {"correction", "confirmation"}:
            node["authority_id"] = authorities[node["authority_id"]]
        provenance.append(node)
    cfg = req.configuration.matching
    data = {
        k: str(getattr(req, k))
        for k in (
            "request_id",
            "organization_id",
            "batch_id",
            "case_id",
            "case_revision_id",
            "input_revision",
            "expected_case_version",
            "snapshot_id",
            "context_generation",
        )
    }
    data.update(
        request_fingerprint=envelope.request_fingerprint,
        envelope_fingerprint=fingerprint(envelope),
        parent_fingerprint=envelope.parent_fingerprint,
        reconciliation_fingerprint=fingerprint(core),
        configuration=req.configuration.model_dump(mode="json"),
        checks=checks,
        provenance=provenance,
        explanations=findings,
        notices=[
            dict(
                origin="matching",
                case_id=record["case_id"],
                code=record["failure_code"],
                sentence=(
                    "AI matching could not finish for this invoice. "
                    "Review its unresolved supplier or purchase order links."
                ),
            )
            for record in core["investigations"]
            if record["state"] in {"failed", "unavailable"}
        ],
        selected_ids=[
            c["id"]
            for c in sorted(
                checks,
                key=lambda c: (
                    {"fail": 0, "unable_to_evaluate": 1, "pass": 2}[c["result"]],
                    c["id"],
                ),
            )
        ],
        case_findings={
            str(case): [
                c["id"]
                for c in checks
                if any(p["case_id"] == str(case) for p in c["participants"])
            ]
            for case in outcome.case_ids
        },
        blockers=core["case_blockers"],
        investigations=core["investigations"],
        model_version=cfg.model,
        prompt_version=cfg.prompt_version if cfg.mode == "openai" else None,
        provider_attempts=outcome.provider_attempts,
    )
    return CsvCaseResult.model_validate_json(canonical(data))
