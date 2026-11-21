"""Pure snapshot evidence tools and replayable, non-authoritative hypotheses."""

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import (
    MatchingDecision,
    MatchingToolArguments,
    MatchingToolObservation,
)
from src.workflows.matching_links import suggestion_input


class EvidenceTools:
    def __init__(self, request, matched):
        self.identity = request.context.identity
        allowed = suggestion_input(
            matched.links,
            matched.candidates,
            matched.references,
            request.extraction_result.fields,
        )
        refs = {r.record_ids[0]: r for r in matched.references}
        self.relations = {}
        # Include unresolved relations even when there is no candidate, so an
        # explicit abstention remains possible and no candidate is invented.
        for link in matched.links:
            if not link.confirmed:
                self.relations[link.relation, link.source] = {}
        for choice in allowed.allowed:
            self.relations[choice.relation, choice.source][choice.target_id] = refs[
                choice.target_id
            ]
        source_references = set(allowed.source_references)
        source_references.update(
            c
            for field in request.extraction_result.fields
            if field.field_path.rsplit(".", 1)[-1] == "supplier_name"
            for c in field.original.references
        )
        self.source = {
            fingerprint(c): c.model_dump(mode="json", exclude_none=True)
            for c in sorted(source_references, key=lambda c: canonical(c))
        }
        self.view = dict(
            case_id=self.identity.case_id,
            input_revision=self.identity.input_revision,
            unresolved=[
                dict(relation=r, source_id=s) for r, s in sorted(self.relations)
            ],
            source_evidence=self.source,
            candidates=[
                dict(
                    relation=r,
                    source_id=s,
                    entries=[
                        dict(
                            candidate_id=key,
                            values=ref.values,
                            evidence=[
                                c.model_dump(mode="json", exclude_none=True)
                                for c in ref.references
                            ],
                        )
                        for key, ref in sorted(pool.items())
                    ],
                )
                for (r, s), pool in sorted(self.relations.items())
            ],
            candidate_completeness=[
                c.model_dump(mode="json") for c in matched.candidates
            ],
        )
        if len(canonical(self.view).encode()) > 65536:
            raise ValueError("matching_view_capacity_exceeded")
        self.fingerprint = fingerprint(self.view)
        self.calls = []
        self.seen = set()

    def summary(self):
        # Candidate evidence is obtained only by model-selected tools, not all
        # included in the initial prompt. No answer labels or task metadata.
        return {
            k: self.view[k]
            for k in (
                "case_id",
                "input_revision",
                "unresolved",
                "source_evidence",
                "candidate_completeness",
            )
        }

    def execute(self, name, arguments, call_id):
        args = MatchingToolArguments.model_validate_json(canonical(arguments))
        if call_id in self.seen or len(self.calls) >= 6:
            raise ValueError("matching_tool_budget_or_duplicate")
        if name not in {"list_match_candidates", "inspect_candidate_evidence"}:
            raise ValueError("matching_unsupported_tool")
        pool = self.relations.get((args.relation, args.source_id))
        if pool is None:
            raise ValueError("matching_foreign_relation")
        if name == "list_match_candidates":
            if args.candidate_id is not None:
                raise ValueError("matching_tool_arguments")
            value = dict(candidate_ids=sorted(pool))
        else:
            ref = pool.get(str(args.candidate_id))
            if ref is None:
                raise ValueError("matching_foreign_candidate")
            value = dict(
                candidate_id=str(args.candidate_id),
                values=ref.values,
                evidence={
                    fingerprint(c): c.model_dump(mode="json", exclude_none=True)
                    for c in ref.references
                },
            )
        raw = canonical(value)
        if len(raw.encode()) > 16384:
            raise ValueError("matching_tool_capacity_exceeded")
        observation = MatchingToolObservation.model_validate_json(
            canonical(
                dict(
                    call_id=call_id,
                    name=name,
                    arguments=args.model_dump(mode="json"),
                    result_json=raw,
                    result_fingerprint=fingerprint(value),
                )
            )
        )
        self.calls.append(observation)
        self.seen.add(call_id)
        return value

    def validate_decisions(self, value):
        if not isinstance(value, list) or len(value) != len(self.relations):
            raise ValueError("matching_incomplete_decisions")
        decisions = [MatchingDecision.model_validate_json(canonical(d)) for d in value]
        if {(d.relation, d.source) for d in decisions} != set(self.relations):
            raise ValueError("matching_decision_scope")
        for decision in decisions:
            if decision.disposition == "abstention":
                pass
            else:
                ref = self.relations[decision.relation, decision.source].get(
                    str(decision.target_id)
                )
                if ref is None:
                    raise ValueError("matching_foreign_target")
                inspected = any(
                    t.name == "inspect_candidate_evidence"
                    and t.arguments.relation == decision.relation
                    and t.arguments.source_id == decision.source
                    and t.arguments.candidate_id == decision.target_id
                    for t in self.calls
                )
                # Normalize optional nulls across the two independent citation types.
                cited = {
                    fingerprint(c.model_dump(mode="json", exclude_none=True))
                    for c in decision.evidence
                }
                candidate = {
                    fingerprint(c.model_dump(mode="json", exclude_none=True))
                    for c in ref.references
                }
                source = {fingerprint(c) for c in self.source.values()}
                columns = {
                    "supplier": {"supplier_name", "remit_to_address"},
                    "po": {"po_number", "supplier_id"},
                    "po_line": {"item_code", "po_line_number", "description"},
                }[decision.relation]
                meaningful = {
                    fingerprint(c.model_dump(mode="json", exclude_none=True))
                    for c in decision.evidence
                    if c.text_raw.strip() and c.location.get("column") in columns
                }
                if (
                    not inspected
                    or not meaningful & candidate
                    or not meaningful & source
                ):
                    raise ValueError("matching_uninspected_or_missing_support")
                permitted = candidate | source
            cited = {
                fingerprint(c.model_dump(mode="json", exclude_none=True))
                for c in decision.evidence
            }
            if decision.disposition == "abstention":
                permitted = {fingerprint(c) for c in self.source.values()}
                for ref in self.relations[decision.relation, decision.source].values():
                    permitted.update(
                        fingerprint(c.model_dump(mode="json", exclude_none=True))
                        for c in ref.references
                    )
            if not cited <= permitted:
                raise ValueError("matching_forged_citation")
        return decisions

    def replay(self, observations):
        if self.calls:
            raise ValueError("matching_replay_requires_fresh_view")
        for expected in observations:
            self.execute(
                expected.name,
                expected.arguments.model_dump(mode="json"),
                expected.call_id,
            )
            if self.calls[-1] != expected:
                raise ValueError("matching_tool_replay_mismatch")


def rationale(decision):
    """Render facts from exact validated quotes; never echo unconstrained prose."""
    labels = {
        "possible_supplier_alias": "Model hypothesis: possible supplier alias.",
        "possible_po_reference": "Model hypothesis: possible purchase-order reference.",
        "possible_line_description": "Model hypothesis: possible line correspondence.",
        "insufficient_evidence": "Insufficient evidence to recommend a match.",
    }
    return dict(
        hypothesis=labels[decision.hypothesis],
        evidence_quotes=[c.text_raw for c in decision.evidence],
        uncertainty=decision.uncertainty,
    )
