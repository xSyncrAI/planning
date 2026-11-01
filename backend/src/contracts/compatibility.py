"""Conservative wire comparison. Unsupported constructs require human review."""

import json
import re

DOCUMENTATION = {
    "title",
    "description",
    "summary",
    "examples",
    "example",
    "externalDocs",
    "tags",
}
NAME_MAPS = {
    "properties",
    "schemas",
    "paths",
    "responses",
    "headers",
    "securitySchemes",
    "$defs",
}
UNSUPPORTED = {
    "$dynamicRef",
    "$dynamicAnchor",
    "unevaluatedProperties",
    "unevaluatedItems",
    "if",
    "then",
    "else",
    "dependentSchemas",
    "patternProperties",
}


class ReviewRequired(ValueError):
    pass


def normalize(node, document, *, names=False, stack=()):
    if isinstance(node, list):
        return [normalize(x, document, stack=stack) for x in node]
    if not isinstance(node, dict):
        return node
    if not names and UNSUPPORTED.intersection(node):
        raise ReviewRequired("Unsupported schema comparison")
    if not names and "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/") or ref in stack:
            raise ReviewRequired("External, recursive or unsupported reference")
        target = document
        try:
            for key in ref[2:].split("/"):
                target = target[key.replace("~1", "/").replace("~0", "~")]
        except (KeyError, TypeError):
            raise ReviewRequired("Unresolved reference") from None
        expanded = normalize(target, document, stack=(*stack, ref))
        siblings = normalize(
            {k: v for k, v in node.items() if k != "$ref"}, document, stack=stack
        )
        if siblings:
            return {"allOf": [expanded, siblings]}
        return expanded
    output = {}
    for key, value in node.items():
        if not names and key in DOCUMENTATION:
            continue
        v = normalize(value, document, names=key in NAME_MAPS, stack=stack)
        if key in ("required", "enum") and isinstance(v, list):
            v = sorted(v, key=lambda x: json.dumps(x, sort_keys=True))
        if key == "parameters" and isinstance(v, list):
            v = sorted(v, key=lambda x: json.dumps(x, sort_keys=True))
        output[key] = v
    return output


def compare(old, new):
    """Return breaking/additive paths; no claim of arbitrary schema subtyping."""
    a, b = normalize(old, old), normalize(new, new)
    for doc in (a, b):
        doc.get("info", {}).pop("version", None)
    breaking, additive = [], []
    for key in set(a) | set(b):
        if key == "paths":
            for path, methods in a.get(key, {}).items():
                if path not in b.get(key, {}):
                    breaking.append("paths/" + path)
                    continue
                for method, operation in methods.items():
                    if b[key][path].get(method) != operation:
                        breaking.append("paths/" + path + "/" + method)
                additive.extend(
                    "paths/" + path + "/" + m for m in b[key][path] if m not in methods
                )
            additive.extend(
                "paths/" + p for p in b.get(key, {}) if p not in a.get(key, {})
            )
        elif key == "components":
            for section in set(a.get(key, {})) | set(b.get(key, {})):
                before, after = (
                    a.get(key, {}).get(section, {}),
                    b.get(key, {}).get(section, {}),
                )
                for name, value in before.items():
                    if after.get(name) != value:
                        breaking.append(f"components/{section}/{name}")
                additive.extend(
                    f"components/{section}/{n}" for n in after if n not in before
                )
        elif a.get(key) != b.get(key):
            breaking.append(key)
    return {"breaking": sorted(breaking), "additive": sorted(additive)}


def version_tuple(value):
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value):
        raise ValueError("Expected a three-part release version")
    return tuple(map(int, value.split(".")))


def enforce_version(old_version, new_version, results, migration_plan=False):
    old, new = version_tuple(old_version), version_tuple(new_version)
    if new <= old:
        raise ValueError("Releases are immutable; use a higher version")
    if any(r["breaking"] for r in results) and (new[0] <= old[0] or not migration_plan):
        raise ValueError("Breaking contracts require a new major and migration plan")
    if any(r["additive"] for r in results) and new[:2] <= old[:2]:
        raise ValueError("Additive contracts require a new minor or major")
