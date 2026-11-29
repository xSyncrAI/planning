"""Operational application client; receives no expected labels or outcomes."""

from urllib.parse import urlparse

from synthetic.evaluation import EvaluationError


class OwnerClient:
    def __init__(self, api, origin, *, store=None):
        import httpx

        parsed = urlparse(api)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1":
            raise EvaluationError("local_harness_api_required")
        self.api, self.origin, self.store = api, origin, store
        self.client = httpx.Client(base_url=api, timeout=30, trust_env=False, follow_redirects=False)

    def close(self):
        self.client.close()

    def get(self, path):
        import time
        from uuid import uuid4

        import httpx

        self._path(path)
        for attempt in range(1, 4):
            try:
                response = self.client.get(path)
            except httpx.RequestError as exc:
                if self.store is not None:
                    self.store.write(
                        "application-read-error-" + uuid4().hex + ".json",
                        dict(path=path, attempt=attempt, type=type(exc).__name__),
                    )
                if attempt == 3:
                    raise EvaluationError("application_read_transport_failed") from None
            else:
                if response.status_code == 200:
                    return response.json()
                if self.store is not None:
                    self.store.write(
                        "application-read-error-" + uuid4().hex + ".json",
                        dict(path=path, attempt=attempt, status=response.status_code, body=response.text[:16384]),
                    )
                if response.status_code not in {404, 502, 503, 504} or attempt == 3:
                    raise EvaluationError("application_read_failed_" + str(response.status_code))
            time.sleep(1)

    @staticmethod
    def _path(path):
        if not path.startswith("/api/v1/") or path.startswith("//") or "://" in path:
            raise EvaluationError("unsafe_application_path")

    def post(self, path, data=None, *, key=None, files=None, expected=(200, 201, 202)):
        self._path(path)
        proof = self.client.post("/api/v1/auth/csrf", headers={"Origin": self.origin})
        if proof.status_code != 200:
            raise EvaluationError("csrf_failed")
        headers = {"Origin": self.origin, "X-CSRF-Token": proof.json()["csrf_token"]}
        if key:
            headers["Idempotency-Key"] = key
        response = self.client.post(path, json=data, files=files, headers=headers)
        if response.status_code not in expected:
            import re

            try:
                code = response.json().get("error", {}).get("code", "unknown")
            except ValueError:
                code = "non_json"
            if not isinstance(code, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", code):
                code = "unknown"
            raise EvaluationError(f"application_command_failed_{response.status_code}_{code}")
        return response.json()


def all_items(client, path, first=None):
    """Follow bounded server pagination without accepting a foreign next URL."""
    from urllib.parse import parse_qsl, urlencode, urlsplit

    rows, seen = [], set()
    page = first
    while True:
        if page is None:
            if path in seen or len(seen) >= 10000:
                raise EvaluationError("pagination_cycle")
            seen.add(path)
            page = client.get(path)
        rows.extend(page["items"])
        next_path = page.get("next_url")
        if next_path is None and page.get("next_cursor"):
            parts = urlsplit(path)
            query = [(k, v) for k, v in parse_qsl(parts.query) if k != "cursor"]
            query.append(("cursor", page["next_cursor"]))
            next_path = parts.path + "?" + urlencode(query)
        if not next_path:
            return rows
        OwnerClient._path(next_path)
        path, page = next_path, None


def fragment(client, path):
    text, seen = [], set()
    while path:
        if path in seen or len(seen) >= 10000:
            raise EvaluationError("fragment_cycle")
        seen.add(path)
        value = client.get(path)
        text.append(value["text"])
        path = value.get("next_url")
    return "".join(text)


def wait_for(callback, timeout):
    import time

    deadline = time.monotonic() + timeout
    while True:
        value = callback()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise EvaluationError("execution_timeout")
        time.sleep(0.5)


def operational_batch(cohort_root, token, path):
    """Read and hash-check only runtime inputs; no evaluator data is returned."""
    import hashlib
    import json
    from pathlib import Path

    root = (Path(cohort_root) / "runtime-inputs").resolve()
    relative = Path(token) / "plans" / (path + ".json")
    plan_path = (root / relative).resolve()
    if not plan_path.is_relative_to(root):
        raise EvaluationError("unsafe_runtime_plan")
    plan = json.loads(plan_path.read_bytes())
    occurrences = []
    for occurrence in plan["occurrences"]:
        if occurrence["deferred"]:
            continue  # approved unavailable dependency; not silently admitted early
        files = []
        for entry in occurrence["files"]:
            file = (root / token / occurrence["occurrence_key"] / entry["file_name"]).resolve()
            if not file.is_relative_to(root):
                raise EvaluationError("unsafe_runtime_file")
            data = file.read_bytes()
            if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise EvaluationError("runtime_file_digest_mismatch")
            files.append(
                dict(
                    document_key=entry["document_key"],
                    name=entry["file_name"],
                    media_type=entry["media_type"],
                    data=data,
                )
            )
        occurrences.append(dict(occurrence_key=occurrence["occurrence_key"], files=files))
    return occurrences


class BatchRunner:
    def __init__(self, client, store, organization_id, timeout):
        self.client, self.store, self.org, self.timeout = client, store, organization_id, timeout
        self.base = f"/api/v1/organizations/{organization_id}"
        self.admission_clock = {}

    def checkpoint(self, key, action):
        """Persist idempotent command receipts. Uncertain replay uses the identical key/body."""
        name = "checkpoint-" + key + ".json"
        if (self.store.root / name).exists():
            return self.store.read(name)
        value = action()
        self.store.write(name, value)
        return value

    def create_batch(self, group):
        name = "Evaluation " + group

        def create():
            matches = [b for b in all_items(self.client, self.base + "/batches") if b["name"] == name]
            if len(matches) > 1:
                raise EvaluationError("ambiguous_batch_recovery")
            if matches:
                return matches[0]
            return self.client.post(self.base + "/batches", dict(name=name))

        return self.checkpoint(group + "-batch", create)["id"]

    def intake(self, group, occurrences):
        batch = self.create_batch(group)
        url = self.base + "/batches/" + batch
        documents = {}
        for index, occurrence in enumerate(occurrences):
            files = [("files", (f["name"], f["data"], f["media_type"])) for f in occurrence["files"]]
            key = group + "-upload-" + str(index)
            receipt = self.checkpoint(
                key, lambda key=key, files=files: self.client.post(url + "/documents", key=key, files=files)
            )
            if len(receipt["document_ids"]) != len(files):
                raise EvaluationError("admission_mapping_mismatch")
            documents.update(
                {f["document_key"]: doc for f, doc in zip(occurrence["files"], receipt["document_ids"], strict=True)}
            )

        def terminal():
            value = self.client.get(url)
            rows = [d for op in value["intakes"] for d in op["documents"]]
            if len(rows) != len(documents):
                return None
            for doc in rows:
                security = (doc.get("validation") or {}).get("state")
                normalization = (doc.get("normalization") or {}).get("state")
                if security not in {"succeeded", "failed", "quarantined"}:
                    return None
                if security == "succeeded" and normalization not in {"succeeded", "failed", "deferred"}:
                    return None
            return rows

        rows = wait_for(terminal, self.timeout)
        excluded = [d["id"] for d in rows if (d.get("validation") or {}).get("state") != "succeeded"]
        included = [d["id"] for d in rows if d["id"] not in excluded]
        self.last_intake = dict(batch_id=batch, documents=documents, document_statuses=rows)
        final = self.checkpoint(
            group + "-finalize",
            lambda: self.client.post(
                url + "/finalize",
                dict(included_document_ids=included, excluded_document_ids=excluded),
                key=group + "-finalize",
            ),
        )
        return dict(batch_id=batch, documents=documents, document_statuses=rows, finalization=final)

    def start(self, group, batch_id, case_id=None, *, before_dispatch=None):
        url = self.base + ("/cases/" + case_id if case_id else "/batches/" + batch_id)

        def allowed():
            value = self.client.get(url + "/analysis-readiness")
            if not value["allowed"] and any("capacity" in code for code in value["reason_codes"]):
                raise EvaluationError("analysis_capacity_exceeded")
            if not value["allowed"] and "interpretation_not_ready" in value["reason_codes"]:
                state = self.client.get(self.base + "/batches/" + batch_id)
                if any(
                    (d.get("normalization") or {}).get("state") == "failed"
                    for op in state["intakes"]
                    for d in op["documents"]
                ):
                    raise EvaluationError("normalization_failed")
                return None
            if not value["allowed"] and set(value["reason_codes"]) & {"no_supported_invoices", "unmapped_source_rows"}:
                raise EvaluationError("unsupported_batch_inputs")
            return value if value["allowed"] else None

        ready = self.checkpoint(group + "-readiness", lambda: wait_for(allowed, self.timeout))
        if not ready["allowed"]:
            raise EvaluationError("analysis_not_ready")
        body = {**ready["configuration"], "expected_context_generation": ready["expected_context_generation"]}
        if case_id:
            body["expected_case_version"] = ready["expected_case_version"]
        import time

        recovered = (self.store.root / ("checkpoint-" + group + "-analysis.json")).exists()
        if not recovered and before_dispatch is not None:
            before_dispatch()
        self.admission_clock[group] = None if recovered else time.monotonic()
        receipt = self.checkpoint(
            group + "-analysis", lambda: self.client.post(url + "/analysis", body, key=group + "-analysis")
        )
        self.admission_clock[receipt["id"]] = self.admission_clock[group]
        return receipt

    def completed(self, receipt):
        url = self.base + f"/batches/{receipt['batch_id']}/analysis-submissions/{receipt['id']}/execution/requests"

        import time
        from datetime import UTC, datetime

        terminal_times = {}
        latest = []

        def terminal():
            rows = all_items(self.client, url)
            latest[:] = rows
            for row in rows:
                if row["processing"] in {"completed", "failed"} and (
                    row["processing"] == "failed" or row["disposition"] in {"accepted", "historical", "invalid"}
                ):
                    if row["id"] not in terminal_times:
                        started = self.admission_clock.get(receipt["id"])
                        elapsed = (
                            (time.monotonic() - started)
                            if started is not None
                            else (
                                datetime.now(UTC) - datetime.fromisoformat(receipt["created_at"].replace("Z", "+00:00"))
                            ).total_seconds()
                        )
                        if elapsed < 0:
                            raise EvaluationError("invalid_observation_clock")
                        terminal_times[row["id"]] = round(elapsed * 1000, 3)
                    row["latency_basis"] = (
                        "monotonic_observation"
                        if self.admission_clock.get(receipt["id"]) is not None
                        else "recovered_wall_observation"
                    )
                    row["terminal_observation_ms"] = terminal_times[row["id"]]
                    row["terminal_observed_at"] = datetime.now(UTC).isoformat()
            if len(rows) != receipt["request_count"]:
                return None
            if any(r["processing"] not in {"completed", "failed"} for r in rows):
                return None
            if any(
                r["processing"] == "completed" and r["disposition"] not in {"accepted", "historical", "invalid"}
                for r in rows
            ):
                return None
            return rows

        try:
            return wait_for(terminal, self.timeout)
        except EvaluationError as exc:
            if str(exc) != "execution_timeout" or not latest:
                raise
            started = self.admission_clock.get(receipt["id"])
            elapsed = (
                (time.monotonic() - started)
                if started is not None
                else (
                    datetime.now(UTC) - datetime.fromisoformat(receipt["created_at"].replace("Z", "+00:00"))
                ).total_seconds()
            )
            for row in latest:
                if "terminal_observation_ms" not in row:
                    row.update(censored=True, terminal_observation_ms=round(elapsed * 1000, 3))
            return latest

    def collect(self, request, *, detailed=True):
        cid = request["case_id"]
        base = self.base + "/cases/" + cid
        detail = self.client.get(base)
        if (
            detail.get("id") != cid
            or detail.get("organization_id") != self.org
            or detail.get("batch_id") != request["batch_id"]
        ):
            raise EvaluationError("case_observation_identity_mismatch")
        accepted = detail.get("accepted_analysis")
        if request["processing"] == "completed" and (
            not accepted or accepted["request_id"] != request["id"] or not accepted["current"]
        ):
            raise EvaluationError("accepted_run_identity_mismatch")
        collections = {}
        for kind in ("lines", "checks", "evidence", "citations", "participations", "history") if detailed else ():
            collections[kind] = all_items(self.client, base + "/" + kind)
        for check in collections.get("checks", []):
            check["compared_values"] = fragment(self.client, check["compared_values_url"])
            check["citations"] = all_items(self.client, check["citations_url"])
        for citation in collections.get("citations", []):
            citation["text"] = fragment(self.client, citation["text_url"])
        pinned = self.client.get(base + "/runs/" + request["id"])
        if pinned["run"]["snapshot_id"] != request["snapshot_id"]:
            raise EvaluationError("snapshot_identity_mismatch")
        after = self.client.get(base)
        if after["version"] != detail["version"] or after["accepted_analysis"] != accepted:
            raise EvaluationError("observation_version_changed")
        return dict(detail=detail, collections=collections, request=request, pinned_run=pinned)
