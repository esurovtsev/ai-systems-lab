---
name: construct-mcp-scripting
description: Discover a configured live MCP server, help the user choose a semantic capability surface, and compile the exact selection into Python wrappers plus a dedicated project-local OpenCode skill.
---

# Construct an MCP-as-Code Capability

Use this skill as the semantic and conversational orchestration layer. `generator.py` is deterministic: it discovers metadata or compiles exact MCP tool names. It does not group tools or decide what is relevant.

## Paths

Treat this skill directory as `<compiler-dir>`. Resolve:

- `<opencode-dir>` = `<compiler-dir>/../..`
- `<runtime-dir>` = `<opencode-dir>/mcp-as-code`
- `<python>` = `<runtime-dir>/.venv/bin/python3`
- `<generator>` = `<compiler-dir>/generator.py`
- server configuration = `<runtime-dir>/servers.json`

The shared runtime, server configuration, environment, authentication, and dependencies are prepared separately. Do not inspect or expose `.env`, authentication tokens, stored OAuth credentials, or configuration values.

Generated wrappers belong under `<runtime-dir>/servers/`. Each generated model-facing skill belongs under `<opencode-dir>/skills/<server-skill-name>/` and contains `SKILL.md` plus the executable `run-python` launcher.

## Conversational compilation flow

Follow these steps in order.

### 1. Choose a configured server

Read only the top-level server IDs from `servers.json`. Do not print configuration values:

```bash
<python> -c 'import json, pathlib; p=pathlib.Path("<runtime-dir>/servers.json"); print("\n".join(json.loads(p.read_text()).keys()))'
```

If the user's intended server is unambiguous, use it. Otherwise, show the configured IDs and ask which one to compile. Do not add or configure servers as part of this workflow.

### 2. Discover the live tool surface

Run:

```bash
<python> <generator> <server-name> --discover
```

This reconnects to the server and prints compact live metadata for every tool: its exact MCP name, description, compact input signature, important parameter details, and relevant annotations. It does not write generated artifacts.

### 3. Interpret and group semantically

Use your own reasoning over the discovered live metadata. Propose meaningful groups for this particular server and show every group with its exact included tool names.

Semantic grouping is the LLM's responsibility. Never rely on fixed domain categories or assume concepts such as issues, pull requests, traces, tables, or repositories. For unfamiliar or private MCP servers, infer groups only from that server's tool names, descriptions, schemas, and annotations.

Call out ambiguous tools or tools that plausibly belong to multiple groups. Groups are a conversational aid, not compiler input.

### 4. Resolve the user's exact selection

Let the user:

- select whole proposed groups;
- include individual tools;
- exclude individual tools;
- ask for regrouping or clarification.

Expand the final decision into one non-empty list of exact MCP tool names. Show that final list before generation. Do not pass group names, inferred categories, wildcard patterns, or approximate names to the generator.

### 5. Derive the routing description

From the confirmed selected tools and their live metadata, write one concise frontmatter description that answers: **When should an agent load this skill?**

The description must:

- start with `Use`;
- name the server or capability domain when the metadata supports it;
- summarize only the selected capability surface;
- use concrete tasks or concepts likely to appear in a request;
- omit implementation details such as Python wrappers, generated code, MCP-as-Code, or the shared runtime;
- remain at most 320 characters.

This description is semantic generation input owned by the LLM. The deterministic generator validates its form but does not infer domain meaning.

### 6. Generate exactly those tools

After the user confirms the capability surface, run:

```bash
<python> <generator> <server-name> \
  --tools "tool_a,tool_b,tool_c" \
  --description "<routing-description>" \
  --yes
```

Pass the routing description as one safely quoted argument. The generator reconnects, validates every exact name against live discovery, replaces that server's generated wrapper package, and replaces its dedicated generated skill. It generates no unrequested wrappers.

### 7. Review generated skill quality

Read the newly generated dedicated `SKILL.md` before declaring success. Review it critically against all of these checks.

**Routing quality**

- Frontmatter explains when to load the skill, not how it is implemented.
- It matches only the selected capability surface.
- It contains useful request-facing domain language.

**Orchestration quality**

- It presents wrappers as a composable Python API.
- It encourages one self-contained orchestration program when appropriate.
- It permits multiple calls, loops, pagination, branching, retries, parsing, filtering, sorting, deduplication, joins, and aggregation.
- It tells the agent to reuse one connection session for related calls.
- It requires a temporary physical `.py` file for every MCP orchestration, including small exploratory probes.
- It tells the agent to execute that file with `<skill-dir>/run-python`, edit and rerun the same file when iterating, and remove it when complete.
- It prohibits `python -c`, nested Python command substitutions, and multiline Python embedded in shell commands for MCP orchestration.

**Reasoning freedom**

- It tells the agent to follow the user's explicit requirements without adding a special semantic framework.
- It does not mandate probing, grounding, response-contract discovery, representative sampling, field-sufficiency checkpoints, or a fixed problem-solving order.
- It permits optional exploration as well as proceeding directly or combining exploration with the final program.

**Runtime path quality**

- No machine-specific absolute path is embedded in generated reusable files.
- The generated skill directs the agent only to the `run-python` launcher beside the loaded `SKILL.md`.
- The launcher resolves its own physical directory, then the runtime at `../../mcp-as-code`, then `.venv/bin/python3`.
- The launcher verifies that the resolved Python executable exists and is executable, with a concise error containing the resolved path.
- The launcher supplies the runtime as the child Python import root and preserves the caller's working directory.
- Generated orchestration code imports runtime and wrapper modules directly without calculating paths or modifying `sys.path`.
- Generated orchestration examples include those direct runtime and wrapper imports.
- Moving or installing the skill and its associated runtime together does not require regenerating the dedicated skill solely because their absolute paths changed.

**Context and data flow**

- It gives a short preference for processing large MCP responses inside orchestration code and returning or persisting only task-needed information.
- That context-efficiency preference does not impose sampling limits, probe budgets, response-shape checkpoints, or a discovery sequence.
- It allows the agent to inspect responses or samples when useful but neither requires nor prohibits probing.
- It documents `sample_response=True` as optional post-processing of a real JSON MCP response for shape or representative-value inspection.
- It states that sampling preserves every dictionary key, retains the first element of each list, truncates long strings, and does not change MCP request arguments or pagination.
- It tells the agent to use the normal full response when the data itself is needed and does not make sampling mandatory.
- It presents `output_file` as persistence/artifact support, not mandatory transport.
- It keeps `sample_response` independent from `output_file`, with output handling applied after the full-or-sampled result is determined.
- It tells orchestration programs to serialize requested structured artifacts safely and validate them locally.
- For JSON, it discourages manually appended escaped newlines and shell quoting tricks.
- Response guidance contains no server-specific fields or assumptions.

**API fidelity**

- Every generated wrapper and generated API signature exposes the common optional `sample_response: bool = False` capability.
- Every generated wrapper retains the common optional `output_file: str | None = None` capability.
- Model-facing signatures preserve MCP vocabulary such as `string`, `number`, `integer`, `boolean`, `array`, and `object`.
- Required/optional markers, enums, defaults, and constraints are preserved.
- No description contains an incomplete numbered or list fragment.
- Tool descriptions add selection, invocation, behavior, scope, limit, or efficiency information instead of restating the tool name.
- Parameter descriptions add information not already obvious from the name, type, enum, default, constraints, or nested shape.
- Invocation-critical conditional, pagination, format, interaction, performance, and server-behavior semantics are retained.
- No response fields are invented when the server provides no output schema.
- Every API entry is consistent with the selected live MCP schema.
- The Selected API is clearly authoritative.

**Boundaries and genericity**

- Normal use does not require inspecting wrappers, runtime code, configuration, authentication, or secrets.
- The skill contains no capabilities unrelated to the selected tools.
- The dedicated skill directory contains only `SKILL.md` and executable `run-python`.
- Generic sampling is implemented once in generated shared runtime module `runtime/sampling.py`, not duplicated across wrappers.
- No server-specific taxonomy has entered the generic compiler.
- Generic Runtime, Orchestration, artifact, and API-contract instructions are not duplicated.

If a material issue is systematic, correct the compiler rule or generation input and regenerate once. If it is a one-off routing-description problem, supply corrected semantic metadata and regenerate through `generator.py`; do not leave a manual edit in the generated skill.

After that one corrective regeneration, perform one final review. If material problems remain, stop and report them instead of starting another improvement loop.

### 8. Verify the final result

Verify without running a business workflow:

- the generator-reported wrapper count equals the confirmed tool count;
- wrapper filenames match the exact selection plus `__init__.py`;
- the dedicated skill directory contains only `SKILL.md` and executable `run-python`;
- its Selected API contains exactly the confirmed tools;
- runtime files remain under `<runtime-dir>`;
- `runtime/sampling.py` exactly matches the generator's sampling-runtime source and `compact_sample()` satisfies the documented recursive semantics;
- `run-python` self-resolves the existing runtime and executable, fails deterministically when the executable is unavailable, supplies the runtime import root, and preserves caller cwd;
- every MCP orchestration and exploratory probe uses a temporary physical `.py` file executed with `<skill-dir>/run-python`, reuses that file for iteration, and removes it when complete;
- no generated MCP orchestration guidance uses `python -c`, nested Python command substitutions, or multiline Python embedded in shell commands;
- a temporary validation program run through the launcher can import `runtime.connection` and one generated wrapper module, and is removed afterward;
- generated `SKILL.md` contains no instruction for the agent to calculate runtime, Python executable, import-root, or `sys.path` values;
- every generated wrapper exposes `sample_response: bool = False` and retains `output_file: str | None = None`;
- sampling occurs only after the complete real MCP response text is obtained, parses JSON, returns valid sampled JSON text, and fails deterministically for non-JSON responses;
- full and sampled results both pass through the same existing output-file handling;
- generated guidance documents sampling as optional and does not prescribe a mandatory probe;
- no machine-specific checkout path is embedded and no alternate runtime path is suggested;
- generated instructions contain no secrets;
- `opencode debug skill` run from the project can discover the generated skill.

Do not inspect generated wrapper source, runtime internals, configuration values, secrets, or the virtual environment during normal verification. Wrapper source inspection is appropriate only when diagnosing a compiler defect.

## Compiler boundary

`generator.py` may deterministically render live schemas, validate exact names and routing-description form, and write wrappers and the dedicated skill. It must not invent semantic groups, write semantic routing language, perform user interaction, infer domain concepts, or choose tools on the user's behalf.
