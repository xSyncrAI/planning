"""Development conformance; labels enter only the post-execution comparator."""

import json
import sys
from pathlib import Path

import pytest

from src.workflows.reconciliation import ReconciliationRunner
from tests.reconciliation.fixtures import (
    compare_batch,
    compare_candidates,
    compare_shared,
    runtime_batches,
)

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from synthetic import datasets  # noqa: E402
from synthetic.build import Generator, load_catalogue  # noqa: E402


@pytest.mark.parametrize("version", ["v0.1", "v0.2"])
def test_generated_development(version):
    files = Generator(
        load_catalogue(datasets.catalogue_root(version)),
        **datasets.generator_kwargs(version),
    ).generate()
    observations = []
    # Adapter sees no evaluation, render metadata, catalogue or generator state.
    runtime = {p: data for p, data in files.items() if p.startswith("runtime/")}
    for token, keys, request in runtime_batches(runtime):
        observations.append((token, keys, request, ReconciliationRunner()(request)))
    mapping = json.loads(files["evaluation/plan-map.json"])
    count = 0
    for token, keys, request, result in observations:
        name = next(k for k, v in mapping["batches"].items() if v["token"] == token)
        labels = []
        for plan, entry in mapping["cases"].items():
            if entry["batch"] == name:
                label = json.loads(files["evaluation/labels/" + plan + ".json"])
                label["source_invoice_record_id"] = entry["source_invoice_record_id"]
                labels.append(label)
        count += compare_batch(result, request, keys, labels)
        plan_cases = {
            plan: request.entries[
                keys.index(entry["source_invoice_record_id"])
            ].matching_result.identity.case_id
            for plan, entry in mapping["cases"].items()
            if entry["batch"] == name and entry["source_invoice_record_id"] in keys
        }
        count += compare_candidates(request, keys, labels, plan_cases)
        count += compare_shared(
            result,
            request,
            json.loads(files["evaluation/batches/" + name + ".json"]),
            plan_cases,
        )
    entries = sum(len(r.entries) for _, _, r, _ in observations)
    print(f"{version}: {len(observations)} batches, {entries} entries, {count} checks")
    assert count > 100
