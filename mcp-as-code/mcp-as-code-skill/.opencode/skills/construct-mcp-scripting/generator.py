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
    params.append("sample_response?: boolean = False")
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
    parameters.append("    sample_response: bool = False")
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
    docs.append("        sample_response: Return a compact representative sample of the real JSON MCP response.")
    docs.append("        output_file: Write the resulting textual MCP response here and return a compact receipt.")

    description = "\n    ".join(textwrap.wrap(tool.description or "", width=88))
    parameters_block = ",\n".join(parameters)
    docs_block = "\n".join(docs)
    arguments_block = "\n".join(argument_lines)
    return f'''"""Generated wrapper for MCP tool `{tool.name}`."""

import json

from runtime.sampling import compact_sample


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

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `{tool.name}`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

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

Use the `run-python` launcher beside the currently loaded `SKILL.md` for every MCP orchestration, including a small exploratory probe:

```bash
"<skill-dir>/run-python" "<temporary-orchestration-file>.py"
```

If iteration is needed, edit the same file and run it again. Remove the temporary orchestration file when the task is complete. Do not use `python -c`, nested Python command substitutions, or multiline Python embedded in shell commands for MCP orchestration.

The launcher resolves the runtime, Python executable, and module import path internally. Do not calculate or modify those installation paths in orchestration programs. Import the runtime and generated wrappers directly as shown below.

Wrappers are async. Their common first `session` argument and final `output_file: str | None = None` argument are omitted from the API below. The common `sample_response` option is shown in every API signature.

## Orchestration

Use the wrappers as a composable Python API and follow the user's explicit requirements.

- Open one `connect("{server_name}")` session and reuse it for related calls.
- Combine wrappers with normal Python control flow, data structures, processing, and available libraries.
- Follow the Runtime section's file-based execution rule for every MCP orchestration and exploratory probe.
- Use `sample_response=True` when inspecting only the real response shape or representative values. It performs the real MCP call, preserves every dictionary field, retains the first element of each list, and truncates long strings. Use the normal full response when the data itself is needed; sampling is optional, not a required probe.
- Without `output_file`, wrappers return the resulting full or sampled MCP text. Use `output_file` for durable artifacts, cross-execution reuse, explicit deliverables, or responses too unwieldy to return normally; it writes that same resulting text and returns a compact receipt.

```python
import asyncio

from runtime.connection import connect
from servers.{package}.<tool> import <tool>

async def main():
    async with connect("{server_name}") as session:
        result = await <tool>(session, <arguments>)
        # Process, combine, return, or persist the result as the task requires.

asyncio.run(main())
```

Choose the orchestration approach that fits the task. You may inspect a response, run a small exploratory program, make a reasonable response-shape assumption, combine exploration and processing, or proceed directly to the final orchestration; no probing or discovery workflow is required.

When practical, process large MCP responses inside the orchestration program and return or persist only the information needed for the user's task rather than unnecessarily sending large raw payloads through model context.

For structured artifacts, serialize once, write the exact serialized text, and validate the parse plus relevant deterministic invariants—such as top-level type, count, or required fields—in the same orchestration before reporting success. For JSON, do not manually append escaped newline sequences—a trailing newline is not required—and do not use shell quoting tricks merely to add one:

```python
serialized = json.dumps(data, indent=2)
path.write_text(serialized, encoding="utf-8")
with path.open(encoding="utf-8") as handle:
    json.load(handle)
```

After local validation, return the result or compact status requested by the user.

## API contract

The Selected API is authoritative. Do not inspect wrapper source, wrapper directories, `runtime/connection.py`, `servers.json`, `.env`, authentication, or the virtual environment merely to learn invocation details. Missing metadata is a compiler-quality problem.

`?` marks optional inputs. Types, enums, defaults, and constraints come from live MCP input schemas. Confirm write or destructive operations unless the request already authorizes them.

## Selected API ({len(selected)} tools)

{rendered_api}
'''
    return skill_name, body


def generate_launcher() -> str:
    return '''#!/usr/bin/env bash
set -euo pipefail

launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
package_root="$(cd -- "$launcher_dir/../.." && pwd -P)"
runtime_root="$package_root/mcp-as-code"
python="$runtime_root/.venv/bin/python3"

if [[ ! -f "$python" || ! -x "$python" ]]; then
    printf 'run-python: Python executable not found or not executable: %s\\n' "$python" >&2
    exit 1
fi

if [[ $# -lt 1 ]]; then
    printf 'run-python: expected a Python file\\n' >&2
    exit 2
fi

export PYTHONPATH="$runtime_root"
exec "$python" "$@"
'''


def generate_sampling_runtime() -> str:
    return '''"""Generic compact sampling for structured MCP responses."""


def compact_sample(value, max_string_length=120):
    if isinstance(value, dict):
        return {
            key: compact_sample(item, max_string_length)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return (
            [compact_sample(value[0], max_string_length)]
            if value
            else []
        )

    if isinstance(value, str):
        return (
            value
            if len(value) <= max_string_length
            else value[:max_string_length] + "…"
        )

    return value
'''


def write_generated_capability(
    server_name: str,
    selected: list[Any],
    routing_description: str,
) -> tuple[Path, Path]:
    package = _package_name(server_name)
    package_dir = SERVERS_DIR / package
    skill_name, skill_text = generate_skill(server_name, selected, routing_description)
    skill_dir = SKILLS_DIR / skill_name

    runtime_package_dir = RUNTIME_DIR / "runtime"
    runtime_package_dir.mkdir(parents=True, exist_ok=True)
    (runtime_package_dir / "sampling.py").write_text(generate_sampling_runtime())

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
    launcher = skill_dir / "run-python"
    launcher.write_text(generate_launcher())
    launcher.chmod(0o755)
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
