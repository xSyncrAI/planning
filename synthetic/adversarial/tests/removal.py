"""The email-removal comparison of design D4.

`compare` returns every difference that falls outside the allow-list. Business semantics are never
normalized: labels lose only citations that point at the removed message.
"""

import copy
import json

from synthetic.render.v02 import NOTICE_TARGETS

CITATION_TARGETS = {message: target for target, message in NOTICE_TARGETS.items()}


def without_messages(cat, messages):
    """A catalogue variant with the messages, their pending citations and their control records removed."""
    targets = {CITATION_TARGETS[m] for m in messages if m in CITATION_TARGETS}

    def mutate(variant):
        for batch in variant["batches"]:
            batch["messages"] = [m for m in batch.get("messages", []) if m["ref"] not in messages]
            if not batch["messages"]:
                del batch["messages"]
            for case in batch["cases"]:
                kept = [c for c in case.get("citations_pending", []) if c["target"] not in targets]
                if "citations_pending" in case:
                    case["citations_pending"] = kept
        controls = variant["controls"]
        for message in messages:
            controls["messages"].pop(message, None)
        grouping = controls["grouping"]
        if grouping.get("notice") in messages:
            del grouping["notice"]
        grouping["exclusions"] = {
            plan: entry for plan, entry in grouping["exclusions"].items() if entry.get("basis_message") not in messages
        }

    variant = copy.deepcopy(cat)
    mutate(variant)
    return variant


def removed_keys(structured, rendered, messages):
    """Every key that identifies a removed message, in both trees."""
    keys = set()
    plan_map = json.loads(structured["evaluation/plan-map.json"])
    keys |= {ref for ref, meta in plan_map["messages"].items() if meta["message"] in messages}
    runs = json.loads(rendered["evaluation/plan-map.json"])["messages"]
    for message in messages:
        keys |= {entry["document_key"] for entry in runs.get(message, [])}
    return keys


def _strip_citations(value, keys, targets):
    """Remove only citations pointing at a removed message; an emptied list goes too."""
    if isinstance(value, list):
        return [_strip_citations(v, keys, targets) for v in value]
    if not isinstance(value, dict):
        return value
    out = {}
    for key, item in value.items():
        if key == "citations":
            kept = [
                _strip_citations(c, keys, targets)
                for c in item
                if c.get("document_key") not in keys and c.get("target") not in targets
            ]
            if kept:
                out[key] = kept
        else:
            out[key] = _strip_citations(item, keys, targets)
    return out


def _message_documents(plan_map, keys):
    """Remove removed documents from run listings. A CSV run with no evidence left is only the 017 plan."""
    out = copy.deepcopy(plan_map)
    out["messages"] = {m: v for m, v in out["messages"].items() if not {e["document_key"] for e in v} & keys}
    for batch in out["batches"].values():
        for name in list(batch["runs"]):
            run = batch["runs"][name]
            for occurrence in run["occurrences"]:
                occurrence["documents"] = [d for d in occurrence["documents"] if d["document_key"] not in keys]
                for document in occurrence["documents"]:
                    if document["file_name"].startswith("message-"):
                        del document["file_name"]  # positional, so it shifts when an earlier message goes
            has_evidence = any(
                "message" in document for occurrence in run["occurrences"] for document in occurrence["documents"]
            )
            if name == "csv" and not has_evidence:
                del batch["runs"][name]
    out["batches"] = {name: batch for name, batch in out["batches"].items() if batch["runs"]}
    return out


def _plan(value, keys):
    """A plan without removed entries, or None for a CSV plan that holds no evidence any more."""
    out = {"occurrences": []}
    evidence = False
    for occurrence in value["occurrences"]:
        files = [dict(f) for f in occurrence["files"] if f["document_key"] not in keys]
        for entry in files:
            evidence = evidence or entry["file_name"].endswith((".eml", ".txt"))
            if entry["file_name"].startswith("message-"):
                del entry["file_name"]
        out["occurrences"].append({**occurrence, "files": files})
    return out, evidence


def _normalize_structured(tree, keys, targets, messages):
    out = {}
    for path, data in tree.items():
        if path == "dataset.json":
            value = json.loads(data)
            for field in ("catalogue_digest", "files"):
                value.pop(field)
            out[path] = value
        elif path == "evaluation/plan-map.json":
            value = json.loads(data)
            value["messages"] = {k: v for k, v in value["messages"].items() if k not in keys}
            out[path] = value
        elif path == "evaluation/adversarial-controls.json":
            value = json.loads(data)
            for message in messages:
                value["messages"].pop(message, None)
            grouping = value["grouping"]
            if grouping.get("notice") in messages:
                del grouping["notice"]
            grouping["exclusions"] = {
                p: e for p, e in grouping["exclusions"].items() if e.get("basis_message") not in messages
            }
            out[path] = value
        elif path.startswith("render/") and path.endswith("documents.json"):
            value = json.loads(data)
            value["messages"] = [m for m in value["messages"] if m["render_ref"] not in keys]
            if value["documents"] or value["messages"]:
                out[path] = value
        elif path.startswith(("evaluation/labels/", "evaluation/batches/")):
            out[path] = _strip_citations(json.loads(data), keys, targets)
        else:
            out[path] = data
    return out


def _normalize_rendered(tree, keys, targets, messages):
    out = {"message-bytes": None}
    removed_bytes = _removed_message_bytes(tree, keys)
    remaining = {}
    for path, data in tree.items():
        if path.startswith("runtime/") and path.endswith((".eml", ".txt")):
            if path in removed_bytes:
                continue
            remaining.setdefault(path.rsplit("/", 1)[0], []).append(data)
        elif path == "render-dataset.json":
            value = json.loads(data)
            value["source"].pop("catalogue_digest")
            for field in ("eml_files", "eml_messages", "txt", "ledger_entries"):
                value["counts"].pop(field)
            out[path] = value
        elif path == "evaluation/plan-map.json":
            out[path] = _message_documents(json.loads(data), keys)
        elif path == "evaluation/targets.json":
            value = json.loads(data)
            value["documents"] = {k: v for k, v in value["documents"].items() if k not in keys}
            out[path] = value
        elif path == "evaluation/registry.json":
            value = json.loads(data)
            value["render_keys"] = sorted(set(value["render_keys"]) - keys)
            out[path] = value
        elif path == "evaluation/ledger.json":
            value = json.loads(data)
            value["entries"] = [e for e in value["entries"] if "/citations/" not in e["pointer"]]
            out[path] = value
        elif path.startswith("runtime/") and "/plans/" in path:
            value, evidence = _plan(json.loads(data), keys)
            if path.endswith("csv.json") and not evidence:
                continue  # no evidence left: the 017 plan already states this ingestion
            out[path] = value
        elif path.startswith("evaluation/labels/csv/"):
            continue  # compared through _csv_completion_problems
        elif path.startswith(("evaluation/labels/", "evaluation/batches/")):
            out[path] = _strip_citations(json.loads(data), keys, targets)
        else:
            out[path] = data
    out["message-bytes"] = {k: sorted(v) for k, v in remaining.items()}
    return out


def _removed_message_bytes(tree, keys):
    plan_map = json.loads(tree["evaluation/plan-map.json"])
    paths = set()
    for batch in plan_map["batches"].values():
        for run in batch["runs"].values():
            for occurrence in run["occurrences"]:
                for document in occurrence["documents"]:
                    if document["document_key"] in keys:
                        paths.add(f"runtime/{batch['token']}/{occurrence['occurrence_key']}/{document['file_name']}")
    return paths


def _difference(path, base, variant, trail=""):
    if isinstance(base, dict) and isinstance(variant, dict):
        found = []
        for key in sorted(set(base) | set(variant)):
            if key not in base or key not in variant:
                found.append(f"{path}{trail}/{key}: present on one side only")
            else:
                found += _difference(path, base[key], variant[key], f"{trail}/{key}")
        return found
    if isinstance(base, list) and isinstance(variant, list) and len(base) == len(variant):
        found = []
        for index, (left, right) in enumerate(zip(base, variant, strict=True)):
            found += _difference(path, left, right, f"{trail}/{index}")
        return found
    return [] if base == variant else [f"{path}{trail}: differs"]


def _csv_completion_problems(base_rendered, variant_rendered, variant_structured, keys, targets):
    """A completed CSV label exists only while it has a citation to complete, so compare through the source."""
    problems = []
    prefix = "evaluation/labels/csv/"
    for path in sorted(p for p in base_rendered if p.startswith(prefix)):
        base = _strip_citations(json.loads(base_rendered[path]), keys, targets)
        if path in variant_rendered:
            other = _strip_citations(json.loads(variant_rendered[path]), keys, targets)
        else:
            plan = path[len(prefix) : -5]
            other = {**json.loads(variant_structured[f"evaluation/labels/{plan}.json"]), "path": "csv"}
        problems += _difference(path, base, other)
    problems += [
        f"{p}: exists only after removal" for p in variant_rendered if p.startswith(prefix) and p not in base_rendered
    ]
    return problems


def _without_csv_copies(structured, rendered, problems):
    """A CSV plan copies 017 files, and exists only while a message joins it. Copies must stay byte-equal."""
    out = {}
    for path, data in rendered.items():
        if path.endswith(".csv") and path in structured:
            if structured[path] != data:
                problems.append(f"{path}: rendered copy differs from its source")
            continue
        out[path] = data
    return out


def compare(base, variant, messages):
    """`base` and `variant` are (structured, rendered). Returns differences outside the allow-list."""
    keys = removed_keys(base[0], base[1], messages)
    targets = {CITATION_TARGETS[m] for m in messages if m in CITATION_TARGETS}
    problems = []
    base = (base[0], _without_csv_copies(base[0], base[1], problems))
    variant = (variant[0], _without_csv_copies(variant[0], variant[1], problems))
    for side, normalize in ((0, _normalize_structured), (1, _normalize_rendered)):
        left = normalize(base[side], keys, targets, messages)
        right = normalize(variant[side], keys, targets, messages)
        for path in sorted(set(left) | set(right)):
            if path not in left or path not in right:
                problems.append(f"{path}: present on one side only")
            else:
                problems += _difference(path, left[path], right[path])
    problems += _csv_completion_problems(base[1], variant[1], variant[0], keys, targets)
    return problems
