# MCP-as-Code Experiment

This project explores a practical limitation of LLM agents working with large external tool surfaces and real-world data.

The experiment compares three ways of giving an LLM access to the same GitHub MCP server:

1. Classical MCP
2. OpenCode Code Mode
3. MCP-as-Code

The goal is not to benchmark model intelligence.

The goal is to understand how different tool-access architectures affect:

- model context consumption;
- movement of large external payloads through model context;
- ability to process complete datasets;
- deterministic local computation;
- execution time;
- tool-call overhead;
- correctness of the final result.

The project is also used as the technical foundation for a GrabDuck YouTube video about practical limitations of LLM agents on real data.

## Core Question

A traditional MCP workflow exposes tools directly to the model.

This works well for many tasks, but large tool schemas and large tool results can consume substantial model context. Data may repeatedly cross the model boundary even when the required processing is deterministic.

The experiment asks:

> Can we keep MCP access and model reasoning while moving deterministic data processing outside the model context?

MCP-as-Code explores one possible answer.

Instead of exposing the original MCP server directly as model tools, selected MCP operations are compiled into a small Python API described by a generated skill.

The model can then write one orchestration program that:

- opens an MCP connection;
- calls MCP operations;
- paginates through results;
- loops and branches;
- filters and transforms data;
- joins and aggregates records;
- validates results;
- writes artifacts;

while keeping large intermediate payloads inside the Python process whenever possible.

The model should receive only the information it actually needs for semantic reasoning.

## Compared Architectures

### 1. Classical MCP

The GitHub MCP server is exposed directly to the model.

The model invokes MCP tools individually and receives their results through the normal model/tool interaction.

Conceptually:

    Model
      ↓
    MCP tool
      ↓
    MCP server
      ↓
    tool result
      ↓
    Model context

This is the baseline.

### 2. OpenCode Code Mode

The GitHub MCP server is accessed through OpenCode Code Mode.

Instead of exposing every MCP operation as a normal outer tool, Code Mode exposes an execution interface and allows code to invoke MCP operations and process results programmatically.

Conceptually:

    Model
      ↓
    Code Mode
      ↓
    programmatic MCP calls
      ↓
    local processing
      ↓
    compact result
      ↓
    Model context

This tests OpenCode's existing approach to reducing direct tool interaction and moving deterministic work into code.

### 3. MCP-as-Code

The original GitHub MCP server is not exposed directly to the model during the benchmark.

A generated GitHub skill describes a selected Python API backed by MCP wrappers.

The model writes normal Python orchestration using that API.

Conceptually:

    Model
      ↓
    generated skill
      ↓
    Python orchestration
      ↓
    generated MCP wrappers
      ↓
    MCP server
      ↓
    local processing
      ↓
    compact result
      ↓
    Model context

The wrappers and skill are produced by the generic `construct-mcp-scripting` compiler.

The compiler itself is not the benchmark target. It is infrastructure used to create the MCP-as-Code surface.

## Project Layout

The project contains three independent benchmark environments:

    mcp-as-code/
    ├── classical-mcp/
    ├── opencode-code-mode/
    ├── mcp-as-code-skill/
    ├── benchmark-prompt.txt
    ├── benchmark-session.py
    ├── benchmark-results/
    └── README.md

The benchmark environments should remain independent enough that one mode does not accidentally receive capabilities belonging to another mode.

Each experiment directory contains two executable entry points:

- `run.sh` prepares only that mode and starts OpenCode from the correct directory;
- `analyze.sh` invokes the shared root analyzer with that experiment's fixed mode label.

All analysis logic remains in `benchmark-session.py`.

### classical-mcp

OpenCode configuration for the normal GitHub MCP workflow.

### opencode-code-mode

OpenCode configuration for the Code Mode experiment.

### mcp-as-code-skill

The MCP-as-Code implementation.

This environment contains the shared Python runtime, generated MCP wrappers, the generic compiler skill, and generated server-specific skill.

## Canonical Benchmark

All three architectures must receive the same benchmark prompt.

The canonical prompt is stored in:

    benchmark-prompt.txt

Do not manually rewrite the task between runs.

The current benchmark analyzes all comments from `kubernetes/kubernetes` issues `#7561` and `#136027` and produces an aggregated JSON dataset grouped by human author and issue. Comments are fetched in pages of 20 until no more comments are returned.

The benchmark deliberately requires:

- pagination;
- complete dataset retrieval;
- bot filtering;
- aggregation across many comments;
- text inspection;
- deterministic counting;
- structured artifact generation.

These properties make the task useful for observing where data processing actually happens.

## Bot Definition

Bot filtering must not depend on model interpretation.

For this benchmark, an author is treated as a bot if either:

- GitHub user metadata identifies the author as a bot; or
- the username ends with `[bot]`, `-bot`, or `-robot`, case-insensitive.

This definition must remain identical across all three modes.

## Benchmark Artifact

A successful run creates:

    kubernetes-comment-authors.json

in the current experiment directory.

The file must contain one JSON array.

Each record must contain exactly:

    issue_number
    author
    comment_count
    total_body_length
    first_comment_at
    last_comment_at
    comments_with_code_block
    comments_with_url
    comments_with_user_mention

The benchmark helper validates the artifact after a run. It checks:

- whether the artifact exists;
- whether it is valid JSON;
- whether the top-level value is an array;
- how many records the array contains;
- whether every record contains exactly the nine fields listed above.

It does not hard-code an expected record count.

Correctness is independent from efficiency.

A fast run that creates an incomplete or incorrect dataset is not considered equivalent to a correct run.

## Running a Benchmark

The intended workflow for each architecture is deliberately simple.

From the experiment directory:

### 1. Prepare the mode and start OpenCode

    ./run.sh

The launcher enters its own experiment directory, delegates artifact cleanup to `benchmark-session.py --clean`, supplies the GitHub credential required by that mode, sets the appropriate Code Mode state, and starts OpenCode interactively.

It does not submit the prompt or analyze the resulting session.

### 2. Submit the canonical prompt manually

Use the exact contents of:

    ../benchmark-prompt.txt

Do not add mode-specific hints unless the benchmark itself is intentionally being changed for all three architectures.

### 3. Wait for completion

The model should complete the task and return the requested compact result.

Exit OpenCode after the run so analysis remains a separate, visible step.

### 4. Analyze the completed session

From any of the three experiment directories, run:

    ./analyze.sh

Each thin launcher supplies the correct fixed mode label to the shared command:

    python3 ../benchmark-session.py <mode>

The benchmark helper automatically identifies the latest relevant OpenCode session, exports it, validates the generated artifact, calculates the standard metrics, and stores the results.

Every newly analyzed session receives the next per-mode sequence number. Running `./analyze.sh` repeatedly after separate benchmark sessions therefore preserves every run; running it twice for the same session reports the existing run instead of creating a duplicate.

The selected session is the latest OpenCode session whose recorded directory exactly matches the current experiment directory. If no exact directory match is available, the analyzer fails instead of guessing.

Technical details of session detection and export should be kept synchronized with the actual implementation of `benchmark-session.py`.

### 5. Compare all three modes

After all three modes have been run and analyzed, return to the project root and run:

    ./compare.sh

The command reads the latest numbered summary for each mode and prints one compact, human-readable side-by-side table. `benchmark-session.py` and each experiment's `analyze.sh` remain responsible for producing the detailed per-run summaries; `compare.sh` presents only result, record count, duration, final input context, and artifact validity.

To summarize every preserved run, use:

    ./runs.sh

This reports each mode's run count, successful runs and rate, median successful duration, and median successful final input context. Repeat the normal `./run.sh` → canonical prompt → `./analyze.sh` workflow as many times as desired before running it; no run number or session ID is supplied manually.

## Benchmark Results

Raw sanitized session exports and machine-readable summaries are stored under:

    benchmark-results/

For a mode label such as `code-mode`, the analyzer writes a numbered pair for every run:

    benchmark-results/code-mode-001.json
    benchmark-results/code-mode-001-summary.json

Later runs use `code-mode-002`, `code-mode-003`, and so on. Sequence allocation uses the highest existing number plus one and never intentionally reuses or overwrites a historical run.

The first file is the sanitized OpenCode session export. The second is the compact machine-readable metric summary.

Each mode should produce a comparable result using the same analysis logic.

These files allow the final comparison to be generated without manually inspecting OpenCode sessions.

The latest-run human comparison is generated with `./compare.sh`; the all-runs reliability summary is generated with `./runs.sh`. Neither command re-exports sessions or replaces the machine-readable summaries.

This README does not publish the outcome of any particular run. Readers should run all three modes and generate their own comparable result files.

## Primary Context Metric

The comparison table labels the primary context-efficiency metric as **Final input context**. It is the effective input token count of the final completed non-summary model inference:

    final_effective_input_tokens

For the current OpenCode token accounting, it is calculated as:

    final_effective_input_tokens =
        tokens.input
        + tokens.cache.read
        + tokens.cache.write

This provider-accounted input includes model-facing conversation history, loaded skill content, system material, and tool definitions supplied to that inference. It is not cumulative session usage, context-window utilization or remaining capacity, file size, bytes, or characters.

Cached input still belongs to the effective prompt seen by the model.

This metric is more useful than session export size because model-facing material can consume context without appearing as ordinary exported conversation text.

Examples include:

- system instructions;
- tool definitions;
- MCP schemas;
- Code Mode instructions and catalog information.

For MCP-as-Code, the loaded generated skill becomes conversation history and therefore also contributes to later model input.

The metric is intended to compare the effective model-facing context burden of the three architectures.

## Why We Do Not Use Session Export Size as the Main Metric

Session export size is still useful diagnostically, but it is not a direct measurement of model context.

For example, Classical MCP may expose many MCP tool schemas to the model. Those schemas are part of the provider request even though they do not appear as ordinary conversation messages in the exported session.

Therefore a small-looking session export does not necessarily mean a small model prompt.

## Why We Do Not Use the OpenCode Context Percentage as the Main Metric

OpenCode may display a context token count and percentage in its UI.

This is useful operational information, but it is not currently the primary benchmark metric.

The benchmark instead uses provider-accounted effective input tokens because they give us a directly comparable measurement for completed inference calls without depending on how the UI calculates or displays context utilization.

## Secondary Metrics

The benchmark also records secondary metrics such as:

- session duration in seconds;
- outer tool-call count;
- outer tool-output characters;
- sanitized session export size;
- final visible output tokens;
- final reasoning tokens;
- final provider total tokens, where available;
- non-cached input, cache-read, and cache-write components;
- artifact existence;
- JSON validity;
- output schema validity;
- number of generated records.

These metrics help explain why two architectures with similar final results may behave differently internally.

`duration_seconds` is calculated as the session's updated timestamp minus its created timestamp. It can therefore include idle time if a session is paused and later resumed; it is not a pure model-execution timer.

The saved session export is sanitized. OpenCode sanitization replaces tool outputs, so `outer_tool_output_chars` cannot be calculated from that saved file. The analyzer obtains a second unsanitized export through the OpenCode CLI only for transient measurement of outer tool-call count and output characters. That unsanitized content is not saved or printed. `session_export_bytes` measures the saved sanitized export.

## Model Boundary

One important distinction in this experiment is whether large external payloads cross the model boundary.

For example, retrieving a page of GitHub comments and returning all comment bodies to the LLM consumes model-facing context.

Retrieving the same page inside a Python orchestration, processing the comments locally, and returning only aggregate information does not expose the complete payload to the outer model.

The experiment therefore distinguishes between:

- data processed locally by deterministic code;
- data returned to the model;
- tool definitions and instructions exposed to the model.

This distinction is central to the experiment.

## Fair Comparison Rules

All benchmark modes should use:

- the same model where possible;
- the same canonical prompt;
- the same source issues;
- the same page size;
- the same bot definition;
- the same expected artifact schema;
- the same benchmark-session analyzer;
- fresh output artifacts;
- comparable OpenCode configuration.

Do not optimize the benchmark prompt for one architecture only.

Do not manually repair the generated artifact after a run.

Do not substitute missing source data.

Do not count a failed or incomplete run as a successful result.

If the benchmark definition changes, rerun all architectures before presenting the new results as an apples-to-apples comparison.

## Current Experimental Status

The project is still experimental.

The repository contains the three benchmark environments and the compiler-generated MCP-as-Code surface needed to test the proposed orchestration approach. Whether that approach improves a benchmark run is an experimental result, not a documented project conclusion.

The implementation is intentionally not yet a polished product.

Current work is focused on:

- repeatable benchmark execution;
- reliable context measurement;
- correctness across all three architectures;
- reducing accidental benchmark differences;
- producing reproducible evidence for the video.

Architecture cleanup and product-level UX are secondary to validating the core idea.

## Maintaining This README

This README describes the experiment as it actually exists.

Whenever a task changes:

- project layout;
- benchmark commands;
- benchmark prompt;
- metrics;
- session analysis;
- artifact validation;
- compiler workflow;
- one of the three benchmark architectures;

the implementing agent must review this README before finishing.

If any documented command, path, assumption, metric, or workflow has become stale, update the relevant section.

Do not rewrite unrelated sections merely for style.

The README should remain a concise source of truth for:

- what the experiment tests;
- how the three modes differ;
- how to reproduce it;
- how results are measured;
- what assumptions make the comparison fair.
