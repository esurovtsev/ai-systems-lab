#!/usr/bin/env python3
"""Discover an MCP server and compile a selected MCP-as-Code capability."""

from __future__ import annotations

import argparse
import asyncio
import json
import keyword
import re
import shutil
import sys
import textwrap
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
OPENCODE_DIR = SCRIPT_DIR.parent.parent
RUNTIME_DIR = OPENCODE_DIR / "mcp-as-code"
SKILLS_DIR = OPENCODE_DIR / "skills"
SERVERS_DIR = RUNTIME_DIR / "servers"
sys.path.insert(0, str(RUNTIME_DIR))

from runtime.connection import connect


PYTHON_TYPE_MAP = {
    "string": "str",
    "number": "float",
    "integer": "int",
    "boolean": "bool",
    "object": "dict",
}

MCP_TYPE_MAP = {
    "string": "string",
    "number": "number",
    "integer": "integer",
    "boolean": "boolean",
    "object": "object",
}


def _python_identifier(name: str) -> str:
    safe = re.sub(r"[^0-9A-Za-z_]", "_", name)
    if safe[:1].isdigit():
        safe = "_" + safe
    if keyword.iskeyword(safe):
        safe += "_"
    return safe


def _package_name(server_name: str) -> str:
    return _python_identifier(server_name.replace("-", "_"))


def _skill_name(server_name: str) -> str:
    base = server_name.lower().replace("_", "-")
    for suffix in ("-mcp-server", "-server", "-mcp"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    base = re.sub(r"[^a-z0-9-]+", "-", base).strip("-") or "generated"
    return f"{base}-mcp"


def _schema_type(schema: dict[str, Any], *, model_facing: bool = False) -> str:
    type_map = MCP_TYPE_MAP if model_facing else PYTHON_TYPE_MAP
    unknown = "any" if model_facing else "Any"
    if model_facing and "const" in schema:
        return str(schema["const"])
    choices = schema.get("anyOf") or schema.get("oneOf")
    if choices:
        rendered = []
        for choice in choices:
            if choice.get("type") == "null":
                continue
            value = _schema_type(choice, model_facing=model_facing)
            if value not in rendered:
                rendered.append(value)
        return " | ".join(rendered) or unknown

    enum = schema.get("enum")
    if model_facing and enum:
        return " | ".join(str(value) for value in enum)

    schema_type = schema.get("type")
    if isinstance(schema_type, list):
        rendered = []
        for value in schema_type:
            if value == "null":
                continue
            item = type_map.get(value, unknown)
            if item not in rendered:
                rendered.append(item)
        return " | ".join(rendered) or unknown
    if schema_type == "array":
        item_type = _schema_type(schema.get("items", {}), model_facing=model_facing)
        container = "array" if model_facing else "list"
        return f"{container}[{item_type}]"
    if schema_type == "object" and model_facing:
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))
        if properties and len(properties) <= 5:
            fields = []
            for name, child in properties.items():
                marker = "" if name in required else "?"
                fields.append(f"{name}{marker}: {_schema_type(child, model_facing=True)}")
            return "{" + ", ".join(fields) + "}"
        additional = schema.get("additionalProperties")
        if isinstance(additional, dict):
            return f"object[string, {_schema_type(additional, model_facing=True)}]"
    return type_map.get(schema_type, unknown)


def _constraint_suffix(schema: dict[str, Any]) -> str:
    constraints = []
    for key, label in (
        ("minimum", "min"), ("maximum", "max"),
        ("exclusiveMinimum", "exclusive_min"), ("exclusiveMaximum", "exclusive_max"),
        ("minLength", "min_len"), ("maxLength", "max_len"),
        ("minItems", "min_items"), ("maxItems", "max_items"),
        ("pattern", "pattern"), ("format", "format"),
    ):
        if key in schema:
            constraints.append(f"{label}={schema[key]}")
    return f" [{', '.join(constraints)}]" if constraints else ""


def _compact_signature(tool: Any) -> str:
    schema = tool.inputSchema or {}
    required = set(schema.get("required", []))
    params = []
    for name, prop in schema.get("properties", {}).items():
        marker = "" if name in required else "?"
        rendered = f"{name}{marker}: {_schema_type(prop, model_facing=True)}"
        if "default" in prop:
            rendered += f" = {prop['default']!r}"
        rendered += _constraint_suffix(prop)
        params.append(rendered)
    return f"{_python_identifier(tool.name)}({', '.join(params)})"


def _csv(values: list[str]) -> set[str]:
    result: set[str] = set()
    for value in values:
        result.update(part.strip() for part in value.split(",") if part.strip())
    return result


def select_exact_tools(tools: list[Any], requested_values: list[str]) -> list[Any]:
    available = {tool.name: tool for tool in tools}
    requested = _csv(requested_values)
    if not requested:
        raise ValueError("No tools requested. Pass exact MCP tool names with --tools.")
    unknown = sorted(requested - available.keys())
    if unknown:
        raise ValueError(f"Unknown tool(s): {', '.join(unknown)}")
    ordered = [tool for tool in tools if tool.name in requested]
    print(f"\nFinal selected tool set ({len(ordered)}):")
    for tool in ordered:
        print(f"  {tool.name}")
    return ordered


def _parameter_line(name: str, schema: dict[str, Any], required: bool) -> str:
    safe = _python_identifier(name)
    py_type = _schema_type(schema)
    if "default" in schema:
        return f"    {safe}: {py_type} = {schema['default']!r}"
    if not required:
        return f"    {safe}: {py_type} | None = None"
    return f"    {safe}: {py_type}"


def generate_wrapper(tool: Any, server_name: str) -> str:
    schema = tool.inputSchema or {}
    properties = schema.get("properties", {})
    required_names = set(schema.get("required", []))
    required = [(name, value) for name, value in properties.items() if name in required_names and "default" not in value]
    optional = [(name, value) for name, value in properties.items() if (name, value) not in required]
    ordered = required + optional

    parameters = ["    session"]
    parameters.extend(_parameter_line(name, value, name in required_names) for name, value in ordered)
    parameters.append("    output_file: str | None = None")

    argument_lines = ["    args = {}"]
    for name, value in ordered:
        safe = _python_identifier(name)
        if name in required_names and "default" not in value:
            argument_lines.append(f'    args["{name}"] = {safe}')
        else:
            argument_lines.append(f'    if {safe} is not None: args["{name}"] = {safe}')

    docs = []
    for name, value in ordered:
        description = " ".join((value.get("description") or "").split())
        extra = []
        if value.get("enum"):
            extra.append("values: " + ", ".join(map(str, value["enum"])))
        constraints = _constraint_suffix(value).strip(" []")
        if constraints:
            extra.append(constraints)
        suffix = f" ({'; '.join(extra)})" if extra else ""
        docs.append(f"        {_python_identifier(name)}: {description}{suffix}".rstrip())
    docs.append("        output_file: Write the complete textual MCP result here and return a compact receipt.")

    description = "\n    ".join(textwrap.wrap(tool.description or "", width=88))
    parameters_block = ",\n".join(parameters)
    docs_block = "\n".join(docs)
    arguments_block = "\n".join(argument_lines)
    return f'''"""Generated wrapper for MCP tool `{tool.name}`."""


async def {_python_identifier(tool.name)}(
{parameters_block},
):
    """
    {description}

    Args:
{docs_block}

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
{arguments_block}

    result = await session.call_tool("{tool.name}", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\\n".join(texts)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\\n") + (1 if full_text else 0)
        return f"Wrote {{len(full_text)}} chars ({{line_count}} lines) to {{output_file}}"
    return full_text
'''


SEMANTIC_DESCRIPTION_PATTERNS = (
    r"\bif\b", r"\bwhen\b", r"\bunless\b", r"\bexcept\b",
    r"\bmust\b", r"\brequired\b", r"\bcannot\b", r"\bdo not\b", r"\bdon't\b",
    r"\bignored\b", r"\binstead\b", r"\bonly\b", r"\bnever\b", r"\bavoid\b",
    r"\bcursor\b", r"\bpaginat", r"\bformat\b", r"\bscope", r"\bdefault branch\b",
    r"\bcoerc", r"\blook(?:s)? up\b", r"\breduce(?:s)? response size\b",
    r"\blarge(?:st)?\b", r"\braw\b", r"\bsemantic\b", r"\bnatural-language\b",
    r"\bbest for\b", r"\bnot the same\b", r"\bat least one\b",
)


def _without_list_enumeration(value: str) -> str:
    compact = " ".join(value.split())
    numbered = list(re.finditer(r"(?:^|\s)\d+\.\s+", compact))
    list_lead = re.search(
        r"\b(?:possible\s+)?(?:options|values|methods)(?:\s+are)?\s*:\s*\d+\.\s+",
        compact,
        flags=re.IGNORECASE,
    )
    if list_lead or len(numbered) >= 2:
        start = list_lead.start() if list_lead else numbered[0].start()
        compact = compact[:start].rstrip()
    compact = re.sub(
        r"\s*(?:possible\s+)?(?:options|values|methods)(?:\s+are)?\s*:?\s*$",
        "",
        compact,
        flags=re.IGNORECASE,
    )
    return compact.strip()


def _sentences(value: str) -> list[str]:
    protected = re.sub(
        r"\b(e\.g|i\.e)\.",
        lambda match: match.group(0).replace(".", "<DOT>"),
        value,
        flags=re.IGNORECASE,
    )
    return [
        sentence.replace("<DOT>", ".").strip()
        for sentence in re.split(r"(?<=[.!?])\s+", protected)
        if sentence.strip()
    ]


def _coherent_description(value: str, limit: int) -> str:
    compact = " ".join(value.split())
    compact = _without_list_enumeration(compact)
    if len(compact) <= limit:
        return compact

    selected = []
    selected_length = 0
    for sentence in _sentences(compact):
        if len(sentence) > limit:
            break
        separator = 1 if selected else 0
        if selected_length + separator + len(sentence) > limit:
            break
        selected.append(sentence)
        selected_length += separator + len(sentence)
    return " ".join(selected)


def _semantic_description(value: str, limit: int) -> str:
    compact = _without_list_enumeration(value)
    selected = []
    selected_length = 0
    for sentence in _sentences(compact):
        if not any(re.search(pattern, sentence, re.IGNORECASE) for pattern in SEMANTIC_DESCRIPTION_PATTERNS):
            continue
        if len(sentence) > limit:
            continue
        separator = 1 if selected else 0
        if selected_length + separator + len(sentence) > limit:
            break
        selected.append(sentence)
        selected_length += separator + len(sentence)
    return " ".join(selected)


DESCRIPTION_STOP_WORDS = {
    "a", "an", "the", "for", "of", "to", "is", "are", "be", "by", "with",
    "input", "parameter", "field", "value", "values", "result", "results",
    "item", "items", "number", "string", "integer", "boolean", "array", "object",
    "optional", "page", "pagination", "per", "min", "max", "minimum", "maximum",
    "at", "least", "most",
}


def _identifier_words(value: str) -> set[str]:
    separated = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    return set(re.findall(r"[a-z0-9]+", separated.lower().replace("_", " ")))


def _description_tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", value.lower())) - DESCRIPTION_STOP_WORDS


def _parameter_description_is_redundant(
    name: str,
    schema: dict[str, Any],
    description: str,
) -> bool:
    represented = _identifier_words(name)
    represented.update(_identifier_words(str(schema.get("type", ""))))
    represented.update(_identifier_words(str(schema.get("default", ""))))
    for value in schema.get("enum", []):
        represented.update(_identifier_words(str(value)))
    for key in (
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
        "minLength", "maxLength", "minItems", "maxItems",
    ):
        if key in schema:
            represented.add(str(schema[key]).lower())
    return not (_description_tokens(description) - represented)


def _description_repeats_notes(description: str, notes: list[str]) -> bool:
    description_tokens = _description_tokens(description)
    if not description_tokens:
        return True
    note_tokens = _description_tokens(" ".join(notes))
    return description_tokens <= note_tokens


def _schema_notes(tool: Any) -> list[str]:
    notes = []
    schema = tool.inputSchema or {}
    for name, value in schema.get("properties", {}).items():
        description = value.get("description") or ""
        excerpt = _semantic_description(description, 320)
        if excerpt and not _parameter_description_is_redundant(name, value, excerpt):
            notes.append(f"  - `{name}`: {excerpt}")
    return notes


def _render_api_tool(tool: Any) -> str:
    lines = [f"- `{_compact_signature(tool)}`"]
    notes = _schema_notes(tool)
    annotations = tool.annotations
    if annotations and annotations.destructiveHint:
        lines.append("  - Destructive operation.")
    elif annotations and annotations.readOnlyHint is False:
        lines.append("  - Write operation.")
    if tool.description:
        description = _semantic_description(tool.description, 420)
        if description and not _description_repeats_notes(description, notes):
            lines.append(f"  - {description}")
    lines.extend(notes)
    return "\n".join(lines)


def _annotation_labels(tool: Any) -> list[str]:
    annotations = tool.annotations
    if not annotations:
        return []
    labels = []
    if annotations.readOnlyHint is True:
        labels.append("read-only")
    elif annotations.readOnlyHint is False:
        labels.append("write")
    if annotations.destructiveHint is True:
        labels.append("destructive")
    if annotations.idempotentHint is True:
        labels.append("idempotent")
    return labels


def render_discovery(server_name: str, tools: list[Any]) -> str:
    lines = [
        f"# Live MCP discovery: {server_name}",
        "",
        f"Tools: {len(tools)}",
        "",
        "Exact tool names, compact live input signatures, descriptions, and relevant annotations follow.",
    ]
    for tool in tools:
        lines.extend(["", f"## {tool.name}", "", f"`{_compact_signature(tool)}`"])
        labels = _annotation_labels(tool)
        if labels:
            lines.append(f"Annotations: {', '.join(labels)}")
        if tool.description:
            description = _coherent_description(tool.description, 620)
            if description:
                lines.append(f"Description: {description}")
        notes = _schema_notes(tool)
        if notes:
            lines.append("Important input details:")
            lines.extend(notes)
    return "\n".join(lines)


def _validate_routing_description(value: str) -> str:
    description = " ".join(value.split())
    if not description.lower().startswith("use "):
        raise ValueError("Routing description must start with 'Use' and explain when to load the skill.")
    if len(description) > 320:
        raise ValueError("Routing description must be at most 320 characters.")
    implementation_terms = (
        "python wrapper", "generated wrapper", "mcp-as-code", "shared runtime",
        "runtime implementation",
    )
    found = [term for term in implementation_terms if term in description.lower()]
    if found:
        raise ValueError(
            "Routing description must describe selected use cases, not implementation details: "
            + ", ".join(found)
        )
    return description


def generate_skill(
    server_name: str,
    selected: list[Any],
    routing_description: str,
) -> tuple[str, str]:
    skill_name = _skill_name(server_name)
    package = _package_name(server_name)
    plain_name = skill_name.removesuffix("-mcp").replace("-", " ")
    base_name = plain_name.title()
    rendered_api = "\n".join(_render_api_tool(tool) for tool in selected)
    yaml_description = json.dumps(_validate_routing_description(routing_description))

    body = f'''---
name: {skill_name}
description: {yaml_description}
---

# {base_name}

Selected API: {len(selected)} tools from `{server_name}`.

## Runtime

OpenCode for this experiment is launched with the project root as its working directory. Treat that working directory as `<project-root>` for the entire orchestration; it is the single authoritative path anchor.

- Runtime root: `<project-root>/.opencode/mcp-as-code`
- Python executable: `<project-root>/.opencode/mcp-as-code/.venv/bin/python3`
- Python import root: `<project-root>/.opencode/mcp-as-code`

Resolve these values only from `<project-root>`. Preserve the `.opencode/mcp-as-code` components exactly: never shorten the runtime to `mcp-as-code`, relocate it, search for alternatives, or reconstruct it from the script or skill location. Run orchestration commands from `<project-root>`.

Execute orchestration programs from `<project-root>` with the documented Python executable:

```bash
.opencode/mcp-as-code/.venv/bin/python3 orchestration.py
```

Derive the documented Python import root from the same anchor:

```python
import sys
from pathlib import Path

project_root = Path.cwd()
runtime_root = project_root / ".opencode" / "mcp-as-code"
sys.path.insert(0, str(runtime_root))

from runtime.connection import connect
from servers.{package}.<tool> import <tool>
```

Wrappers are async. Their common first `session` argument and final `output_file: str | None = None` argument are omitted from the API below.

## Orchestration

Use the wrappers as a composable Python API. For multi-call or data-processing tasks, prefer one self-contained orchestration program when practical:

- Open one `connect("{server_name}")` session and reuse it for related calls.
- Combine wrappers with loops, pagination, branching, reasonable retries, parsing, filtering, sorting, deduplication, joins, aggregation, local data structures, and available Python libraries.
- User-defined task semantics are authoritative. When the user explicitly defines a term, classification, category, inclusion or exclusion rule, filter, match, or success criterion, apply that definition exactly for the task; do not replace it with platform or domain conventions, prior knowledge, or a preferred alternative interpretation.
- Determine required data from the user's stated criterion. If available fields are sufficient, proceed without demanding extra metadata or declaring the task impossible merely because another definition would require more. Seek additional data or report insufficiency only when the user's criterion itself requires unavailable information.
- Keep raw intermediate MCP responses inside Python for deterministic work. Return only compact results or evidence needed for semantic interpretation, classification, judgment, explanation, or comparison.
- Use response structure documented by the Selected API directly; do not probe merely to reconfirm a sufficient authoritative output contract.
- Never assume undocumented response fields from prior knowledge, service familiarity, naming conventions, common API patterns, or guesses. When field-level access is required but not documented by the Selected API, first establish it from an actual wrapper result using one compact bounded grounding probe inside Python.
- A bounded grounding probe starts from the user's task: identify the fields and semantics the final orchestration actually requires, parse any JSON text inside Python, and construct a new compact representation. Return the top-level type and count plus only task-relevant path presence, field types, observed nullability, required nested structure, and pagination metadata. Supplement that structure with deliberately selected representative values only when they add useful runtime format or semantic grounding beyond the type. Do not return unrelated fields merely because they exist.
- Bound representative values deterministically. Preserve relevant numbers, booleans, and null directly. Preserve strings up to 64 characters; for longer strings return at most the first 64 characters together with explicit truncation and original-character-count metadata, never the complete value. Default to one representative value per relevant field path. Use at most two only when the user's task genuinely depends on observed variation. For arrays, report the count and include at most one bounded transformed element by default, or two only under that same variation rule. Expand at most two nested container levels; represent deeper required leaves as dotted paths rather than recursively serializing their parent objects.
- Keep the complete rendered grounding result at or below 1,200 characters and normally target hundreds of characters or low hundreds of tokens. If the budget would be exceeded, retain required structure and pagination evidence first, shorten formatting, then omit the least useful representative values; never satisfy the limit by slicing raw or serialized output. Representative values are examples of observed runtime form, not a complete domain contract or exhaustive value set. Do not derive universal categories or override the user's classifications, filters, or other explicit rules from a sample.
- Never expose raw response text, full or partial raw records, representative full records, arbitrary raw prefixes, unbounded values, or untransformed nested data. Prohibited techniques include `print(result)`, `print(result[:N])`, `repr(result)`, `pprint(raw_response)`, returning a raw record, `json.dumps(full_record)`, and equivalents. The probe must print or return only the newly constructed bounded representation, normally in one small call, and must not repeat an equivalent probe unnecessarily.
- Semantic-value inspection beyond this bounded grounding probe remains a separate operation: return the smallest relevant values only when the user task genuinely requires model interpretation of content, such as meaning, wording, sentiment, or an undocumented textual convention.
- Run bounded grounding only through this generated wrapper API using the authoritative runtime paths and shared MCP connection; never substitute direct service or network APIs, command-line clients, outer MCP tools, or OpenCode storage. Prefer one program and connection when the response can be handled generically; a small separate grounding probe before field-specific orchestration is appropriate when correctness requires learning the shape and runtime form first.
- Without `output_file`, wrappers return MCP content joined as text for in-memory processing. Use `output_file` only for durable artifacts, cross-execution reuse, explicit user deliverables, or responses too unwieldy to return normally; it writes full text and returns a compact receipt.
- Use `python -c` only for genuinely trivial statements. Run non-trivial or async orchestration as a proper multiline Python program; do not compress compound statements such as `async def`, `def`, loops, or `try` into semicolon-separated one-liners. Keep shell quoting and escaping simple.

Compact relevant evidence may be returned whenever model reasoning is required; keeping raw intermediates in Python is not a prohibition on semantic use of MCP data.

For structured artifacts, serialize once, write the exact serialized text, and validate the parse plus relevant deterministic invariants—such as top-level type, count, or required fields—in the same orchestration before reporting success. For JSON, do not manually append escaped newline sequences—a trailing newline is not required—and do not use shell quoting tricks merely to add one:

```python
serialized = json.dumps(data, indent=2)
path.write_text(serialized, encoding="utf-8")
with path.open(encoding="utf-8") as handle:
    json.load(handle)
```

After sufficient same-program validation, return compact status; do not reread the whole artifact into model context merely to reconfirm existence or validity. Read it only when the user requests inspection, semantic reasoning needs selected contents, or validation cannot reasonably happen in the producing program.

## API contract

The Selected API is authoritative. Do not inspect wrapper source, wrapper directories, `runtime/connection.py`, `servers.json`, `.env`, authentication, or the virtual environment merely to learn invocation details. Missing metadata is a compiler-quality problem.

`?` marks optional inputs. Types, enums, defaults, and constraints come from live MCP input schemas. Do not invent unpublished response fields. Confirm write or destructive operations unless the request already authorizes them.

## Selected API ({len(selected)} tools)

{rendered_api}
'''
    return skill_name, body


def write_generated_capability(
    server_name: str,
    selected: list[Any],
    routing_description: str,
) -> tuple[Path, Path]:
    package = _package_name(server_name)
    package_dir = SERVERS_DIR / package
    skill_name, skill_text = generate_skill(server_name, selected, routing_description)
    skill_dir = SKILLS_DIR / skill_name

    if package_dir.exists():
        shutil.rmtree(package_dir)
    package_dir.mkdir(parents=True)
    (package_dir / "__init__.py").write_text("")
    for tool in selected:
        path = package_dir / f"{_python_identifier(tool.name)}.py"
        path.write_text(generate_wrapper(tool, server_name))

    if skill_dir.exists():
        shutil.rmtree(skill_dir)
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(skill_text)
    return package_dir, skill_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server_name", help="Key from .opencode/mcp-as-code/servers.json")
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument(
        "--discover",
        action="store_true",
        help="Print compact live tool metadata without writing artifacts",
    )
    operation.add_argument(
        "--tools",
        action="append",
        help="Generate exactly these MCP tool names (comma-separated; may be repeated)",
    )
    parser.add_argument(
        "--description",
        help="Capability-oriented 'when to use' description for the selected tool surface",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm replacement of the generated server package and dedicated skill",
    )
    args = parser.parse_args()
    if args.tools and not args.yes:
        parser.error("exact generation requires --yes")
    if args.tools and not args.description:
        parser.error("exact generation requires --description")
    if args.discover and (args.yes or args.description):
        parser.error("--yes and --description are only valid with --tools")
    if args.description:
        try:
            args.description = _validate_routing_description(args.description)
        except ValueError as error:
            parser.error(str(error))
    return args


async def main() -> None:
    args = parse_args()
    print(f"Discovering live tools from `{args.server_name}`...")
    async with connect(args.server_name) as session:
        result = await session.list_tools()
    tools = list(result.tools)
    if args.discover:
        print(render_discovery(args.server_name, tools))
        return

    print(f"Discovered {len(tools)} tools.")
    selected = select_exact_tools(tools, args.tools)
    package_dir, skill_dir = write_generated_capability(
        args.server_name,
        selected,
        args.description,
    )
    print(f"\nGenerated {len(selected)} wrappers in {package_dir}")
    print(f"Generated dedicated skill in {skill_dir}")


if __name__ == "__main__":
    asyncio.run(main())
