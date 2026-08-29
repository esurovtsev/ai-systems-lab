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

Generated wrappers belong under `<runtime-dir>/servers/`. Each generated model-facing skill belongs under `<opencode-dir>/skills/<server-skill-name>/` and contains only `SKILL.md`.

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
- It uses proper multiline Python for non-trivial or async orchestration and reserves `python -c` for trivial statements.

**Task-semantics quality**

- Explicit user-defined terms, classifications, categories, inclusion or exclusion rules, filters, matching rules, and success criteria are authoritative for the task and are not replaced by external or platform-specific definitions.
- Required fields are derived from the user's stated criterion; the skill does not demand extra metadata solely because an alternative semantic definition would use it.
- The skill does not permit declaring a task impossible when available fields are sufficient to evaluate the user's explicit criterion; additional data is sought only when that criterion itself requires unavailable information.

Treat failure of any task-semantics requirement above as a generated-skill quality defect.

**Runtime path quality**

- No machine-specific absolute project checkout path is embedded in the generated skill.
- The project root supplied as OpenCode's working directory is the single documented stable anchor.
- Runtime root and Python import root resolve deterministically to `<project-root>/.opencode/mcp-as-code`.
- Python executable resolves deterministically to `<project-root>/.opencode/mcp-as-code/.venv/bin/python3`.
- The `.opencode/mcp-as-code` path cannot be shortened to `mcp-as-code`, relocated, searched for, or reconstructed from another anchor.
- Execution and import examples use the same documented project-root-relative contract.
- Moving or cloning the repository to another checkout root does not require regenerating the dedicated skill solely because its absolute path changed.
- Standard external absolute executable paths are not rejected merely for being outside the project; this check concerns compiler-machine checkout paths.

**Context and data flow**

- Intermediate raw MCP responses remain in Python for deterministic processing.
- Only compact results or evidence are returned when model reasoning is needed.
- It distinguishes deterministic Python work from semantic model judgment.
- It explains in-memory processing as the normal choice for ephemeral data.
- It presents `output_file` as persistence/artifact support, not mandatory transport.
- It tells orchestration programs to serialize structured artifacts safely and validate them locally before reporting success.
- For JSON, it discourages manually appended escaped newlines and shell quoting tricks.
- It permits direct use of a sufficient documented output contract without unnecessary probing.
- It explicitly prohibits assuming undocumented response fields from prior knowledge, service familiarity, naming conventions, common API patterns, or guesses.
- When a required response contract is undocumented, it requires discovery from an actual generated-wrapper result using one compact bounded grounding probe inside Python.
- The grounding probe starts from the user's task and returns only relevant top-level type/count, path presence, types, nullability, nested structure, pagination evidence, and deliberately selected bounded representative values that add useful runtime format or semantic grounding.
- Text containing JSON is parsed inside Python, including any generic recovery, before a new compact representation is constructed; the original text is not printed.
- Relevant numbers, booleans, and null may be preserved directly. Strings are limited to 64 characters, with longer values represented by a bounded prefix plus explicit truncation and original-length metadata.
- The default is one representative value per relevant path; at most two are allowed only when the task genuinely depends on variation. Arrays report count and at most one bounded transformed element by default, or two under that same variation rule.
- Nested expansion is limited to two container levels; deeper required leaves are represented as dotted paths rather than by recursively serializing parent objects.
- The complete rendered probe has a 1,200-character hard ceiling and normally targets hundreds of characters or low hundreds of tokens. Required structure and pagination evidence take priority over representative values when reducing output.
- Full raw responses, complete or partial raw records, representative full records, raw prefixes such as `result[:N]`, unbounded values, arbitrary irrelevant fields, and untransformed nested data remain prohibited.
- Representative values are explicitly described as examples rather than a universal domain contract or exhaustive value set; they cannot override user-defined classification, filtering, matching, or success rules.
- Semantic-value inspection beyond bounded grounding remains separate and permits only the smallest relevant values when the user task genuinely requires model interpretation.
- Raw intermediate MCP data remains inside Python, and equivalent grounding probes are not repeated unnecessarily.
- Bounded grounding uses the generated wrapper API, authoritative runtime paths, and shared MCP connection without falling back to direct service clients, command-line tools, outer MCP tools, or OpenCode storage.
- It prefers one program and connection when practical but permits one small separate probe when response shape and runtime form must be learned before field-specific orchestration can be written correctly.
- Response-shape guidance contains no server-specific fields or assumptions.
- A sufficiently validated artifact is not reread wholesale into model context merely to reconfirm it.

Treat failure of any response-shape requirement above as a generated-skill quality defect.

**API fidelity**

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
- The dedicated skill directory contains only `SKILL.md`.
- No server-specific taxonomy has entered the generic compiler.
- Generic Runtime, Orchestration, artifact, and API-contract instructions are not duplicated.

If a material issue is systematic, correct the compiler rule or generation input and regenerate once. If it is a one-off routing-description problem, supply corrected semantic metadata and regenerate through `generator.py`; do not leave a manual edit in the generated skill.

After that one corrective regeneration, perform one final review. If material problems remain, stop and report them instead of starting another improvement loop.

### 8. Verify the final result

Verify without running a business workflow:

- the generator-reported wrapper count equals the confirmed tool count;
- wrapper filenames match the exact selection plus `__init__.py`;
- the dedicated skill directory contains only `SKILL.md`;
- its Selected API contains exactly the confirmed tools;
- runtime files remain under `<runtime-dir>`;
- from the project-root working directory, the generated Runtime section resolves runtime root and Python import root to `<runtime-dir>` and Python executable to `<python>`;
- those resolved paths exist, the Python executable is executable, no machine-specific checkout path is embedded, and no alternate runtime path is suggested;
- generated instructions contain no secrets;
- `opencode debug skill` run from the project can discover the generated skill.

Do not inspect generated wrapper source, runtime internals, configuration values, secrets, or the virtual environment during normal verification. Wrapper source inspection is appropriate only when diagnosing a compiler defect.

## Compiler boundary

`generator.py` may deterministically render live schemas, validate exact names and routing-description form, and write wrappers and the dedicated skill. It must not invent semantic groups, write semantic routing language, perform user interaction, infer domain concepts, or choose tools on the user's behalf.
