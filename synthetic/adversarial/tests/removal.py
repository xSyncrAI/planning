"""The email-removal comparison of design D4.

`compare` returns every difference that falls outside the allow-list. Business semantics are never
normalized: labels lose only citations that point at the removed message.
"""

import copy
import json
import re

from synthetic.render.build import PENDING, pending_entries, resolve
from synthetic.render.v02 import NOTICE_TARGETS

CITATION_TARGETS = {message: target for target, message in NOTICE_TARGETS.items()}
CITATION_POINTER = re.compile(r"^(?P<citations>.*/citations)/(?P<index>\d+)$")
MESSAGE_FILE = re.compile(r"^message-\d+\.eml$")
EVIDENCE_COUNTS = ("eml_files", "eml_messages", "txt")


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
                    if MESSAGE_FILE.match(document["file_name"]):
                        del document["file_name"]  # positional; _message_file_problems verifies the mapping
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
            if MESSAGE_FILE.match(entry["file_name"]):
                del entry["file_name"]  # positional; _message_file_problems verifies the mapping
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
    out = {}
    for path, data in tree.items():
        if path.startswith("runtime/") and path.endswith((".eml", ".txt")):
            continue  # compared by identity through _message_file_problems
        elif path == "render-dataset.json":
            value = json.loads(data)
            value["source"].pop("catalogue_digest")
            for field in EVIDENCE_COUNTS:  # validated before normalization by _count_problems
                value["counts"].pop(field, None)
            value["counts"].pop("ledger_entries")  # validated by _ledger_consistency_problems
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
            value.pop("entries")  # compared entry by entry through _ledger_problems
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
    return out


def _message_files(tree):
    """Evidence files by stable identity, (batch, run, occurrence key, document key), in plan-map order."""
    plan_map = json.loads(tree["evaluation/plan-map.json"])
    files = {}
    for name, batch in plan_map["batches"].items():
        for run_name, run in batch["runs"].items():
            for occurrence in run["occurrences"]:
                okey = occurrence["occurrence_key"]
                for document in occurrence["documents"]:
                    if document["file_name"].endswith((".eml", ".txt")):
                        path = f"runtime/{batch['token']}/{okey}/{document['file_name']}"
                        files[(name, run_name, okey, document["document_key"])] = (document["file_name"], path)
    return files


def _expected_message_names(base_files, keys):
    """Retained files keep their names, except that `message-N.eml` renumbers in order within its occurrence."""
    expected = {}
    positions = {}
    for identity, (name, _) in base_files.items():
        if identity[3] in keys:
            continue
        if MESSAGE_FILE.match(name):
            position = positions[identity[:3]] = positions.get(identity[:3], 0) + 1
            name = f"message-{position}.eml"
        expected[identity] = name
    return expected


def _label(identity):
    return "/".join(identity)


def _plan_mapping_problems(side, tree, files):
    """Each run's plan must name the same file for a document as the plan map, and the file must exist."""
    problems = []
    plan_map = json.loads(tree["evaluation/plan-map.json"])
    for identity, (name, path) in files.items():
        batch, run, okey, dkey = identity
        if path not in tree:
            problems.append(f"{side} message {_label(identity)}: mapped file {name} does not exist")
        plan_path = f"runtime/{plan_map['batches'][batch]['token']}/plans/{run}.json"
        if plan_path not in tree:
            problems.append(f"{side} message {_label(identity)}: run plan is missing")
            continue
        listed = [
            entry["file_name"]
            for occurrence in json.loads(tree[plan_path])["occurrences"]
            if occurrence["occurrence_key"] == okey
            for entry in occurrence["files"]
            if entry["document_key"] == dkey
        ]
        if listed != [name]:
            problems.append(f"{side} message {_label(identity)}: plan names {listed}, plan map names {name}")
    return problems


def _unmapped_file_problems(side, tree, files):
    mapped = [path for _, path in files.values()]
    problems = [
        f"{side} message file {p}: mapped more than once" for p in sorted({p for p in mapped if mapped.count(p) > 1})
    ]
    runtime = {p for p in tree if p.startswith("runtime/") and p.endswith((".eml", ".txt"))}
    return problems + [f"{side} message file {p}: not in the plan map" for p in sorted(runtime - set(mapped))]


def _message_file_problems(base_rendered, variant_rendered, keys):
    """Retained bytes are compared per document, run and occurrence. A new name is accepted only if it is the
    verified position of that same document, so bytes or names exchanged between messages cannot pass."""
    base_files = _message_files(base_rendered)
    variant_files = _message_files(variant_rendered)
    expected = _expected_message_names(base_files, keys)
    problems = _plan_mapping_problems("base", base_rendered, base_files)
    problems += _plan_mapping_problems("variant", variant_rendered, variant_files)
    problems += _unmapped_file_problems("base", base_rendered, base_files)
    problems += _unmapped_file_problems("variant", variant_rendered, variant_files)
    for identity in sorted(set(base_files) | set(variant_files)):
        if identity not in expected:
            if identity in variant_files:
                problems.append(f"variant message {_label(identity)}: not an expected retained document")
            continue
        if identity not in variant_files:
            problems.append(f"variant message {_label(identity)}: retained document is missing")
            continue
        name, path = variant_files[identity]
        if name != expected[identity]:
            problems.append(f"variant message {_label(identity)}: named {name}, expected {expected[identity]}")
        base_path = base_files[identity][1]
        if base_path in base_rendered and base_rendered[base_path] != variant_rendered.get(path):
            problems.append(f"variant message {_label(identity)}: bytes differ from the same document in the base")
    return problems


def _ledger_entries(rendered):
    return json.loads(rendered["evaluation/ledger.json"])["entries"]


def _at(tree, path, pointer):
    """The value at a pointer into a JSON file, or None when the file or pointer does not exist."""
    if path not in tree:
        return None
    try:
        return resolve(json.loads(tree[path]), pointer)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _expected_ledger(base, keys, targets):
    """The base ledger less entries attributable to a removed message, with later citations' indexes shifted.

    An entry is attributable only if its source citation names a removed target and its completed citation
    resolves to a removed document. Returns [(base entry, expected entry)], plus any attribution problems.
    """
    expected, problems = [], []
    for entry in _ledger_entries(base[1]):
        match = CITATION_POINTER.match(entry["pointer"])
        cited = _at(base[0], entry["source"], entry["pointer"]) if match else None
        if cited is None:
            expected.append((entry, entry))  # not a citation, or unresolved: the consistency check names it
            continue
        citations = _at(base[0], entry["source"], match["citations"])
        index = int(match["index"])
        named = cited.get("target") in targets
        completed = _at(base[1], entry.get("completed_in"), entry["pointer"]) or {}
        if named != (completed.get("document_key") in keys):
            problems.append(f"base ledger {entry['source']}{entry['pointer']}: target and completed document disagree")
        if named:
            continue
        shift = sum(1 for c in citations[:index] if c.get("target") in targets)
        expected.append((entry, {**entry, "pointer": f"{match['citations']}/{index - shift}"}))
    return expected, problems


def _ledger_consistency_problems(side, structured, rendered):
    """Every pending source entry has one ledger entry that resolves, and the recorded count is right."""
    problems = []
    entries = _ledger_entries(rendered)
    counted = json.loads(rendered["render-dataset.json"])["counts"]["ledger_entries"]
    if counted != len(entries):
        problems.append(f"{side} ledger: render-dataset counts {counted} entries, ledger has {len(entries)}")
    pending = set()
    for path, data in structured.items():
        if path.startswith(("evaluation/labels/", "evaluation/batches/")):
            pending |= {(path, pointer) for pointer, _ in pending_entries(json.loads(data))}
    listed = [(e["source"], e["pointer"]) for e in entries]
    problems += [
        f"{side} ledger {s}{p}: listed more than once" for s, p in sorted({x for x in listed if listed.count(x) > 1})
    ]
    problems += [f"{side} ledger {s}{p}: pending in the source, not listed" for s, p in sorted(pending - set(listed))]
    problems += [f"{side} ledger {s}{p}: listed, not pending in the source" for s, p in sorted(set(listed) - pending)]
    for entry in entries:
        if "completed_in" not in entry:
            continue
        completed = _at(rendered, entry["completed_in"], entry["pointer"])
        if completed is None or (isinstance(completed, dict) and completed.get("status") == PENDING):
            problems.append(f"{side} ledger {entry['source']}{entry['pointer']}: unresolved in {entry['completed_in']}")
    return problems


def _ledger_problems(base, variant, keys, targets):
    """Only attributable entries may go and only their successors' indexes may shift. Everything else is exact."""
    expected, problems = _expected_ledger(base, keys, targets)
    problems += _ledger_consistency_problems("base", *base)
    problems += _ledger_consistency_problems("variant", *variant)
    actual = _ledger_entries(variant[1])
    wanted = [entry for _, entry in expected]
    by_identity = {(entry["source"], entry["pointer"]): entry for entry in actual}
    for original, entry in expected:
        where = f"evaluation/ledger.json {entry['source']}{entry['pointer']}"
        other = by_identity.get((entry["source"], entry["pointer"]))
        if other is None:
            problems.append(f"{where}: expected entry is missing")
            continue
        problems += _difference(where, entry, other)
        problems += _difference(
            f"{where} source",
            _at(base[0], original["source"], original["pointer"]),
            _at(variant[0], entry["source"], entry["pointer"]),
        )
        if "completed_in" in entry:
            problems += _difference(
                f"{where} completed",
                _at(base[1], original["completed_in"], original["pointer"]),
                _at(variant[1], entry["completed_in"], entry["pointer"]),
            )
    known = {(entry["source"], entry["pointer"]) for entry in wanted}
    problems += [f"evaluation/ledger.json {s}{p}: unexpected entry" for s, p in sorted(set(by_identity) - known)]
    if not problems and actual != wanted:
        problems.append("evaluation/ledger.json: entries are out of order")
    return problems


def _residue_problems(variant, keys, targets):
    """A removed message's keys and citation targets must be gone: normalizing both sides would hide them."""
    needles = sorted(keys | targets)
    return [
        f"{path}: still names a removed message"
        for tree in variant
        for path, data in tree.items()
        if any(needle.encode() in data for needle in needles)
    ]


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


def _run_messages(tree):
    """Every message copy the run listings map: (message, batch, run, occurrence key, document key), with file name."""
    plan_map = json.loads(tree["evaluation/plan-map.json"])
    copies = {}
    for name, batch in plan_map["batches"].items():
        for run_name, run in batch["runs"].items():
            for occurrence in run["occurrences"]:
                for document in occurrence["documents"]:
                    if "message" in document:
                        copy_id = (
                            document["message"],
                            name,
                            run_name,
                            occurrence["occurrence_key"],
                            document["document_key"],
                        )
                        copies[copy_id] = (batch["token"], document["file_name"])
    return copies


def _derived_counts(tree):
    """Counted here from the tree, not from the renderer: an EML or TXT file is one copy per run, while
    `eml_messages` counts a message once, however many runs ingest it, and only if a mapped file exists."""
    held = set()
    for (message, _, _, okey, _), (token, name) in _run_messages(tree).items():
        if name.endswith(".eml") and f"runtime/{token}/{okey}/{name}" in tree:
            held.add(message)
    return {
        "eml_files": sum(1 for path in tree if path.endswith(".eml")),
        "eml_messages": len(held),
        "txt": sum(1 for path in tree if path.endswith(".txt")),
    }


def _justified_counts(base_rendered, keys):
    """The variant's counts as the base's mapped copies predict them, once the removed documents are gone."""
    kept = [(copy_id[0], file[1]) for copy_id, file in _run_messages(base_rendered).items() if copy_id[4] not in keys]
    return {
        "eml_files": sum(1 for _, name in kept if name.endswith(".eml")),
        "eml_messages": len({message for message, name in kept if name.endswith(".eml")}),
        "txt": sum(1 for _, name in kept if name.endswith(".txt")),
    }


def _mapping_agreement_problems(side, tree):
    """The two plan-map views of a message, its `messages` entries and the run listings, must agree."""
    plan_map = json.loads(tree["evaluation/plan-map.json"])
    declared = {
        (message, entry["batch"], entry["run"], entry["occurrence_key"], entry["document_key"])
        for message, entries in plan_map["messages"].items()
        for entry in entries
    }
    listed = set(_run_messages(tree))
    return [f"{side} message map {'/'.join(item)}: not in the run listings" for item in sorted(declared - listed)] + [
        f"{side} run listing {'/'.join(item)}: not in the message map" for item in sorted(listed - declared)
    ]


def _count_problems(base_rendered, variant_rendered, keys):
    """Each side's recorded counts must equal its own files and mappings, and the variant's own counts may differ
    from the base's only by what the removed documents justify."""
    problems = []
    derived = {}
    for side, tree in (("base", base_rendered), ("variant", variant_rendered)):
        problems += _mapping_agreement_problems(side, tree)
        derived[side] = _derived_counts(tree)
        recorded = json.loads(tree["render-dataset.json"])["counts"]
        for field in EVIDENCE_COUNTS:
            if recorded.get(field) != derived[side][field]:
                problems.append(
                    f"{side} render-dataset counts/{field}: records {recorded.get(field)}, "
                    f"files and mappings give {derived[side][field]}"
                )
    justified = _justified_counts(base_rendered, keys)
    for field in EVIDENCE_COUNTS:
        if derived["variant"][field] != justified[field]:
            problems.append(
                f"variant counts/{field}: files and mappings give {derived['variant'][field]}, "
                f"removal justifies {justified[field]}"
            )
    return problems


def compare(base, variant, messages):
    """`base` and `variant` are (structured, rendered). Returns differences outside the allow-list."""
    keys = removed_keys(base[0], base[1], messages)
    targets = {CITATION_TARGETS[m] for m in messages if m in CITATION_TARGETS}
    problems = _count_problems(base[1], variant[1], keys)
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
    problems += _message_file_problems(base[1], variant[1], keys)
    problems += _ledger_problems(base, variant, keys, targets)
    problems += _residue_problems(variant, keys, targets)
    return problems
