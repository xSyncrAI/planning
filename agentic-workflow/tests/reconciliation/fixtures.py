"""Test-only runtime adapter and separate authored-label comparator.

Only the caller may read evaluation files. runtime_batches consumes runtime paths only.
"""

import csv
import io
import json
from collections import defaultdict
from decimal import Decimal

from tests.reconciliation.helpers import batch


def runtime_batches(files):
    tables = defaultdict(lambda: defaultdict(list))
    deferred = {
        (path.split("/")[1], o["occurrence_key"])
        for path, raw in files.items()
        if path.startswith("runtime/") and path.endswith("/ingestion.json")
        for o in json.loads(raw)["occurrences"]
        if o["deferred"]
    }
    for path, content in sorted(files.items()):
        parts = path.split("/")
        if len(parts) != 4 or parts[0] != "runtime" or not path.endswith(".csv"):
            continue
        if (parts[1], parts[2]) in deferred:
            continue
        tables[parts[1]][parts[-1][:-4]].extend(
            csv.DictReader(io.StringIO(content.decode(), newline=""))
        )
    for token, rows in sorted(tables.items()):
        groups = defaultdict(list)
        for row in rows["invoices"]:
            groups[row["source_invoice_record_id"]].append(row)
        if not groups:
            continue
        # Assign UUIDs and preserve raw values, including malformed inputs.
        keys = sorted(groups)
        request = batch(
            [groups[k] for k in keys],
            pos=rows["purchase_orders"],
            receipts=rows["receipts"],
            suppliers=rows["suppliers"],
        )
        yield token, keys, request


def compare_observation(actual, expected, provenance=None):
    assert actual.result == expected["result"], (
        actual.check_type,
        actual.subject,
        actual.result,
        expected["result"],
    )
    aliases = {
        "expected_line_amount": "expected",
        "stated_line_amount": "stated",
        "invoice_price": "invoice_unit_price",
        "po_price": "po_unit_price",
    }
    wanted = expected.get("compared", {})
    for key, raw in actual.compared.items():
        label = wanted.get(key, wanted.get(aliases.get(key, "")))
        if (
            label is not None
            and isinstance(label, dict)
            and label.get("exact") is not None
        ):
            assert raw is not None and Decimal(raw) == Decimal(label["exact"]), (
                key,
                raw,
                label,
            )

    if provenance is not None:
        nodes = {node.id: node for node in provenance}
        actual_sources = {
            (nodes[key].citation.location.column, nodes[key].citation.text_raw)
            for key in actual.references
            if nodes[key].kind == "source"
        }
        expected_sources = {
            (ref["column"], ref["text_raw"])
            for ref in expected.get("citations", [])
            if "column" in ref and "text_raw" in ref
        }
        assert expected_sources <= actual_sources


def compare_batch(result, request, keys, labels):
    by_source = {label["source_invoice_record_id"]: label for label in labels}
    case_by_plan = {
        label["identity"]["plan_id"]: request.entries[
            keys.index(label["source_invoice_record_id"])
        ].matching_result.identity.case_id
        for label in labels
        if label["source_invoice_record_id"] in keys
    }
    count = 0
    for n, entry in enumerate(request.entries):
        label = by_source.get(keys[n])
        if label is None:
            continue
        case = entry.matching_result.identity.case_id
        for actual in result.checks:
            if actual.scope == "invoice" and actual.subject == case:
                expected = label["checks"]["invoice"].get(actual.check_type)
                if expected and expected.get("execution_state") == "completed":
                    compare_observation(actual, expected, result.provenance)
                    if (
                        actual.check_type == "duplicate_detection"
                        and "candidates" in expected
                    ):
                        candidates = {
                            case_by_plan[plan] for plan in expected["candidates"]
                        }
                        actual_candidates = set(
                            filter(
                                None, actual.compared["candidate_case_ids"].split(",")
                            )
                        )
                        assert actual_candidates == candidates
                    count += 1
            elif actual.scope == "line" and actual.subject.startswith(case + ":"):
                source = actual.subject[len(case) + 1 :]
                fields = {
                    f.field_path: f
                    for f in entry.matching_request.extraction_result.fields
                }
                number = fields.get(source + ".line_number")
                row = (
                    label["checks"]["lines"].get(str(number.value), {})
                    if number
                    else {}
                )
                expected = row.get(actual.check_type)
                if expected and expected.get("execution_state") == "completed":
                    compare_observation(actual, expected, result.provenance)
                    count += 1
    return count


def compare_shared(result, request, expected, plan_cases):
    refs = {
        r.record_ids[0]: r
        for r in request.entries[0].matching_result.references
        if r.kind == "po"
    }
    count = 0
    for label in expected["po_lines"].values():
        key = tuple(label["po_line_key"].split("/"))
        # PO identifiers permit slashes; split only the final line component.
        key = tuple(label["po_line_key"].rsplit("/", 1))
        target = next(r for r in refs.values() if r.key == key)
        for typ in ("receipt_coverage", "po_quantity_ceiling"):
            wanted = label[typ]
            if wanted.get("execution_state") != "completed":
                continue
            actual = next(
                c
                for c in result.checks
                if c.scope == "po_line"
                and c.subject == target.record_ids[0]
                and c.check_type == typ
            )
            compare_observation(actual, wanted, result.provenance)
            expected_cases = {
                plan_cases[p["case"]]
                for p in label.get("participants", [])
                if p["case"] in plan_cases
            }
            actual_cases = {p.case_id for p in actual.participants}
            assert expected_cases <= actual_cases, (key, expected_cases, actual_cases)
            count += 1
    return count


def compare_candidates(request, keys, labels, plan_cases):
    by_source = {label["source_invoice_record_id"]: label for label in labels}
    count = 0
    for n, entry in enumerate(request.entries):
        label = by_source.get(keys[n])
        if label is None:
            continue
        refs = {r.record_ids[0]: r for r in entry.matching_result.references}
        fields = {
            f.field_path: f for f in entry.matching_request.extraction_result.fields
        }
        for candidate in entry.matching_result.candidates:
            number = fields.get(candidate.source + ".line_number")
            if not number:
                continue
            wanted = label["links"]["lines"].get(str(number.value), {})
            if "candidates" in wanted and wanted["candidates"] is None:
                assert not candidate.complete
                count += 1
            elif "candidates" in wanted:
                actual = {"/".join(refs[key].key) for key in candidate.candidate_ids}
                assert actual == set(wanted["candidates"])
                count += 1
    return count
