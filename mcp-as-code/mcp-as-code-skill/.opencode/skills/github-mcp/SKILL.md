---
name: github-mcp
description: "Use for GitHub repository research and code analysis, including reading files, inspecting commits and branches, investigating issues and pull requests, and searching code and repositories."
---

# Github

Selected API: 13 tools from `github-mcp-server`.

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
from servers.github_mcp_server.<tool> import <tool>
```

Wrappers are async. Their common first `session` argument and final `output_file: str | None = None` argument are omitted from the API below.

## Orchestration

Use the wrappers as a composable Python API. For multi-call or data-processing tasks, prefer one self-contained orchestration program when practical:

- Open one `connect("github-mcp-server")` session and reuse it for related calls.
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

## Selected API (13 tools)

- `get_commit(detail?: none | stats | full_patch = 'stats', owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sha: string)`
  - `detail`: "full_patch" additionally includes the unified diff content for each file and can be very large.
- `get_file_contents(fields?: array[type | name | path | size | sha | url | git_url | html_url | download_url], owner: string, path?: string = '/', ref?: string, repo: string, sha?: string)`
  - `fields`: Subset of fields to return for each entry when the path is a directory. If omitted, all fields are returned. Ignored when the path is a single file. Use this to reduce response size when listing directories and you only need specific fields, e.g. just 'name' and 'type'.
  - `sha`: If specified, it will be used instead of ref
- `issue_read(issue_number: number, method: get | get_comments | get_sub_issues | get_parent | get_labels, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string)`
- `list_branches(owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string)`
- `list_commits(author?: string, fields?: array[sha | html_url | commit | author | committer], owner: string, page?: number [min=1], path?: string, perPage?: number [min=1, max=100], repo: string, sha?: string, since?: string, until?: string)`
  - Returns at least 30 results per page by default, but can return more if specified using the perPage parameter (up to 100).
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields, e.g. just 'sha' and 'html_url'.
  - `path`: Only commits containing this file path will be returned
  - `sha`: If not provided, uses the default branch of the repository. If a commit SHA is provided, will list commits up to that SHA.
  - `since`: Only commits after this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
  - `until`: Only commits before this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
- `list_issues(after?: string, direction?: ASC | DESC, field_filters?: array[{field_name: string, value: string}], fields?: array[number | title | body | state | user | labels | assignees | comments | created_at | updated_at | field_values], labels?: array[string], orderBy?: CREATED_AT | UPDATED_AT | COMMENTS, owner: string, perPage?: number [min=1, max=100], repo: string, since?: string, state?: OPEN | CLOSED)`
  - For pagination, use the 'endCursor' from the previous response's 'pageInfo' in the 'after' parameter.
  - `after`: Cursor for pagination. Use the cursor from the previous response.
  - `direction`: If provided, the 'orderBy' also needs to be provided.
  - `field_filters`: Each entry takes a field_name and a value; the server looks up the field and coerces the value to its type (single-select option name, text, number, or YYYY-MM-DD date).
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' and 'field_values' in particular drops the largest per-result data.
  - `orderBy`: If provided, the 'direction' also needs to be provided.
  - `state`: Filter by state, by default both open and closed issues are returned when not provided
- `list_pull_requests(base?: string, direction?: asc | desc, fields?: array[number | title | body | state | draft | merged | mergeable_state | html_url | user | labels | assignees | requested_reviewers | merged_by | head | base | additions | deletions | changed_files | commits | comments | created_at | updated_at | closed_at | merged_at | milestone], head?: string, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sort?: created | updated | popularity | long-running, state?: open | closed | all)`
  - If the user specifies an author, then DO NOT use this tool and use the search_pull_requests tool instead.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' in particular drops the largest per-result data.
- `pull_request_read(after?: string, method: get | get_diff | get_status | get_files | get_commits | get_review_comments | get_reviews | get_comments | get_check_runs, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], pullNumber: number, repo: string)`
  - `after`: Cursor for pagination, used only by the get_review_comments method.
- `search_code(fields?: array[name | path | sha | repository | text_matches], order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: string)`
  - Best for finding exact symbols, functions, classes, or specific code patterns.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'repository' and 'text_matches' in particular drops the largest per-result data.
  - `sort`: Sort field ('indexed' only)
- `search_commits(order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: author-date | committer-date)`
  - `query`: Searches commit messages on the default branch only. Scope the search with `repo:owner/repo`, `org:`, or `user:` (queries without a scope qualifier match across all of GitHub and are usually not what you want).
- `search_issues(fields?: array[number | title | body | state | state_reason | draft | locked | html_url | user | author_association | labels | assignee | assignees | milestone | comments | reactions | created_at | updated_at | closed_at | closed_by | type | repository_url | pull_request | field_values], order?: asc | desc, owner?: string, page?: number [min=1], perPage?: number [min=1, max=100], query: string, repo?: string, sort?: comments | reactions | reactions-+1 | reactions--1 | reactions-smile | reactions-thinking_face | reactions-heart | reactions-tada | interactions | created | updated)`
  - Search issues using natural-language semantic matching. Best for conceptual or paraphrased queries (e.g. "login fails after password reset"). Already scoped to is:issue.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body', 'reactions', and 'labels' in particular drops the largest per-result data.
  - `owner`: If provided with repo, only issues for this repository are listed.
  - `query`: When the user gives alternative wordings, include them as plain words rather than joining them with OR.
  - `repo`: If provided with owner, only issues for this repository are listed.
- `search_pull_requests(fields?: array[number | title | body | state | state_reason | draft | locked | html_url | user | author_association | labels | assignee | assignees | milestone | comments | reactions | created_at | updated_at | closed_at | closed_by | pull_request | repository_url], order?: asc | desc, owner?: string, page?: number [min=1], perPage?: number [min=1, max=100], query: string, repo?: string, sort?: comments | reactions | reactions-+1 | reactions--1 | reactions-smile | reactions-thinking_face | reactions-heart | reactions-tada | interactions | created | updated)`
  - Search for pull requests in GitHub repositories using issues search syntax already scoped to is:pr
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body', 'reactions', and 'labels' in particular drops the largest per-result data.
  - `owner`: If provided with repo, only pull requests for this repository are listed.
  - `repo`: If provided with owner, only pull requests for this repository are listed.
- `search_repositories(minimal_output?: boolean = True, order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: stars | forks | help-wanted-issues | updated)`
  - `minimal_output`: When false, returns full GitHub API repository objects.
