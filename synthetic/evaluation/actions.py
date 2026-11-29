"""Versioned operational action translation. Expected states never enter commands."""

from urllib.parse import urlencode

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.runner import all_items

CODE_TO_CHECK = {
    "possible_duplicate": "duplicate_detection",
    "price_mismatch": "unit_price_vs_po",
    "unsupported_currency": "currency_supported",
}


class ActionRunner:
    def __init__(self, runner, *, before_dispatch=None):
        self.runner = runner
        self.client = runner.client
        self.before_dispatch = before_dispatch

    def command(self, case_id, key, operation, data):
        self.active_key = key
        command_file = "checkpoint-" + key + "-command.json"
        if (self.runner.store.root / command_file).exists():
            saved = self.runner.store.read(command_file)
            return self.client.post(saved["path"], saved["payload"], expected=tuple(saved["expected"]))
        base = self.runner.base + "/cases/" + case_id
        current = self.client.get(base)
        version = current["version"]
        rationale = "Synthetic reviewer command supported by the supplied operational evidence."
        if operation in {"rerun", "analyze"}:
            receipt = self.runner.start(key, current["batch_id"], case_id, before_dispatch=self.before_dispatch)
            requests = self.runner.completed(receipt)
            if len(requests) != 1 or requests[0]["case_id"] != case_id:
                raise EvaluationError("rerun_identity_mismatch")
            if (
                requests[0].get("censored")
                or requests[0]["processing"] != "completed"
                or requests[0]["disposition"] != "accepted"
            ):
                return dict(
                    receipt=receipt,
                    observation=dict(
                        request=requests[0],
                        censored=bool(requests[0].get("censored")),
                        elapsed_ms=requests[0]["terminal_observation_ms"],
                    ),
                )
            return dict(receipt=receipt, observation=self.runner.collect(requests[0]))
        if operation == "correct_field":
            field = data["field"]
            sources = self.client.get(base + "/correction-sources?" + urlencode(dict(field=field)))
            if sources["context"]["case_version"] != version or sources["has_more"]:
                raise EvaluationError("correction_source_context_unavailable")
            citations = [s["id"] for s in sources["items"] if not s["truncated"]]
            if not citations:
                raise EvaluationError("correction_source_missing")
            payload = dict(
                expected_case_version=version,
                idempotency_key=key,
                rationale=rationale,
                fields=[dict(field=field, replacement_raw=str(data["to"][field]), citation_ids=citations)],
            )
            return self.dispatch(base + "/corrections", payload)
        if operation == "confirm_supplier":
            targets = all_items(
                self.client, base + "/link-targets?" + urlencode(dict(relation="supplier", q=data["supplier_id"]))
            )
            targets = [t for t in targets if t["can_confirm"] and data["supplier_id"] in t["label"]]
            if len(targets) != 1:
                raise EvaluationError("supplier_target_missing_or_ambiguous")
            target = targets[0]
            citations = all_items(self.client, base + f"/link-targets/supplier/{target['id']}/citations")
            if not citations:
                raise EvaluationError("supplier_citations_missing")
            return self.dispatch(
                base + "/corrections",
                dict(
                    expected_case_version=version,
                    idempotency_key=key,
                    rationale=rationale,
                    links=[
                        dict(
                            action="confirm",
                            relation="supplier",
                            target_id=target["id"],
                            citation_ids=[c["id"] for c in citations[:32]],
                        )
                    ],
                ),
            )
        if operation not in {"reject", "resolve_issue", "attempt_resolution"}:
            raise EvaluationError("unsupported_action")
        context = self.client.get(base + "/decision-context")
        if context["case_version"] != version or context.get("next_cursor"):
            raise EvaluationError("decision_context_unavailable")
        scopes = []
        if operation != "reject":
            check_type = CODE_TO_CHECK.get(data["code"])
            if check_type is None:
                raise EvaluationError("unknown_action_issue")
            matches = [i for i in context["items"] if i["check_type"] == check_type and not i["resolved"]]
            if operation == "resolve_issue":
                matches = [i for i in matches if i["eligible"]]
            if not matches:
                raise EvaluationError("action_issue_missing")
            scopes = [dict(issue_id=i["issue_id"], observation_id=i["observation_id"]) for i in matches]
        payload = dict(
            kind="reject" if operation == "reject" else "resolve",
            expected_case_version=version,
            idempotency_key=key,
            rationale=rationale,
            authority_basis="Synthetic fixture reviewer authority.",
            scopes=scopes,
            provenance_ids=[],
        )
        return self.dispatch(
            base + "/decisions", payload, expected=(409, 422) if operation == "attempt_resolution" else (200, 201)
        )

    def dispatch(self, path, payload, expected=(200, 201)):
        saved = self.runner.checkpoint(
            self.active_key + "-command", lambda: dict(path=path, payload=payload, expected=list(expected))
        )
        return self.client.post(saved["path"], saved["payload"], expected=tuple(saved["expected"]))

    def execute(self, case_id, key, operation, data, affected_case_ids):
        # Freeze exact request bytes/key before a possibly uncertain write. The
        # coordinator stores the input command; receipt retries use that version.
        from synthetic.evaluation.preparation import digest

        identity = dict(case_id=case_id, operation=operation, data=data, affected_case_ids=sorted(affected_case_ids))
        saved_identity = self.runner.checkpoint(key + "-identity", lambda: identity)
        if digest(saved_identity) != digest(identity):
            raise EvaluationError("action_identity_conflict")

        def perform():
            before = self.runner.checkpoint(
                key + "-before",
                lambda: {cid: self.client.get(self.runner.base + "/cases/" + cid) for cid in affected_case_ids},
            )
            result = self.command(case_id, key, operation, data)
            after = {cid: self.client.get(self.runner.base + "/cases/" + cid) for cid in affected_case_ids}
            return dict(before=before, receipt=result, after=after)

        return self.runner.checkpoint(key + "-action", perform)
