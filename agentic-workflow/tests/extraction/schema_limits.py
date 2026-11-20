"""Documented Claude structured-output schema constraints (test-only, xSyncrAI-070).

Ported from the reference-only Anthropic branch
(`plan/xsyncrai-046-source-aware-extraction`, tests/test_extraction_provider.py) and
re-reviewed here. Source: https://platform.claude.com/docs/en/build-with-claude/
structured-outputs, sections "JSON Schema limitations" and "Schema complexity limits"
> "Explicit limits" (read 2026-11-18 on the reference branch). Each rule quotes the
documented constraint it enforces.

This is NOT proof of provider acceptance. An empty result means only that a schema
violates none of the documented constraints inspected here; schema-size and grammar
compilation limits are undocumented, and the reference branch once received an HTTP
400 for a schema that passed every one of these checks.
"""

DOC_SUPPORTED_KEYWORDS = {
    # "All basic types: object, array, string, integer, number, boolean, null"
    "type",
    "properties",
    "items",
    # "`required` and `additionalProperties` (must be set to `false` for objects)"
    "required",
    "additionalProperties",
    # "`enum` and `const` (strings, numbers, booleans, or nulls only)"
    "enum",
    "const",
    # "`anyOf` and `allOf`, except the uses listed under 'Not supported'"
    "anyOf",
    "allOf",
    # "`$ref`, `$defs`, and `definitions`"
    "$ref",
    "$defs",
    "definitions",
    # "`default` property for all supported types"
    "default",
    # "String formats: ..." and "Array `minItems` (only values 0 and 1 supported)"
    "format",
    "minItems",
    # "Pattern support (regex)"
    "pattern",
    # Annotations used throughout the page's examples.
    "description",
    "title",
}
DOC_FORMATS = {
    # "String formats: `date-time`, `time`, `date`, `duration`, `email`, `hostname`,
    # `uri`, `ipv4`, `ipv6`, `uuid`"
    "date-time",
    "time",
    "date",
    "duration",
    "email",
    "hostname",
    "uri",
    "ipv4",
    "ipv6",
    "uuid",
}
# "Explicit limits" table: "Strict tools per request | 20", "Optional parameters | 24"
# ("Each parameter not listed in `required` counts toward this limit"), "Parameters with
# union types | 16" ("Total parameters that use `anyOf` or type arrays"). "These limits
# apply to the combined total across all strict schemas in a single request."
DOC_MAX_STRICT_TOOLS = 20
DOC_MAX_OPTIONAL = 24
DOC_MAX_UNIONS = 16
# Pattern support: "Not supported: backreferences (`\1`, `\2`), lookahead/lookbehind,
# `\b`/`\B`".
DOC_UNSUPPORTED_PATTERN_TOKENS = (
    "\\1",
    "\\2",
    "(?=",
    "(?!",
    "(?<=",
    "(?<!",
    "\\b",
    "\\B",
)


def documented_schema_violations(schema, strict_tools=0):
    """Every documented-constraint violation found in `schema` (empty list: none)."""
    problems, totals = [], {"optional": 0, "unions": 0}
    defs = {**schema.get("$defs", {}), **schema.get("definitions", {})}

    def ref_target(ref, path):
        if not ref.startswith("#/"):
            problems.append(
                f"{path}: external $ref ('External `$ref`' is not supported)"
            )
            return None
        return ref.rsplit("/", 1)[-1]

    def walk(node, path, active_refs):
        if not isinstance(node, dict):
            return
        for key in node:
            if key not in DOC_SUPPORTED_KEYWORDS:
                problems.append(
                    f"{path}: keyword {key!r} is not documented as supported"
                )
        kind = node.get("type")
        if isinstance(kind, list) or "anyOf" in node:
            totals["unions"] += 1
        if "anyOf" in node and ({"type", "properties"} & set(node)):
            problems.append(
                f"{path}: `anyOf` in the same object as `type`/`properties`"
            )
        for key in ("enum", "const"):
            values = (
                node.get(key, []) if key == "enum" else [node.get(key)] * (key in node)
            )
            if any(isinstance(v, dict | list) for v in values):
                problems.append(f"{path}: 'Complex types within enums'")
        if kind == "object" or "properties" in node:
            if node.get("additionalProperties") is not False:
                problems.append(f"{path}: additionalProperties must be false")
            properties = node.get("properties", {})
            totals["optional"] += len(set(properties) - set(node.get("required", [])))
            for name, child in properties.items():
                walk(child, f"{path}.{name}", active_refs)
        if "minItems" in node and node["minItems"] not in (0, 1):
            problems.append(f"{path}: minItems other than 0 or 1")
        if "format" in node and node["format"] not in DOC_FORMATS:
            problems.append(f"{path}: format {node['format']!r} is not documented")
        if any(
            token in node.get("pattern", "") for token in DOC_UNSUPPORTED_PATTERN_TOKENS
        ):
            problems.append(f"{path}: unsupported regex construct")
        for key in ("items",):
            walk(node.get(key), f"{path}[]", active_refs)
        for key in ("anyOf", "allOf"):
            for index, child in enumerate(node.get(key, [])):
                walk(child, f"{path}.{key}[{index}]", active_refs)
        if "$ref" in node:
            target = ref_target(node["$ref"], path)
            if target in active_refs:
                problems.append(f"{path}: 'Recursive schemas' are not supported")
            elif target is not None and target in defs:
                walk(defs[target], f"{path}->{target}", active_refs | {target})

    walk(schema, "$", frozenset())
    if totals["optional"] > DOC_MAX_OPTIONAL:
        problems.append(
            f"{totals['optional']} optional parameters > {DOC_MAX_OPTIONAL}"
        )
    if totals["unions"] > DOC_MAX_UNIONS:
        problems.append(f"{totals['unions']} union-type parameters > {DOC_MAX_UNIONS}")
    if strict_tools > DOC_MAX_STRICT_TOOLS:
        problems.append(f"{strict_tools} strict tools > {DOC_MAX_STRICT_TOOLS}")
    return problems
