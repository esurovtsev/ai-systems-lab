---
name: github-mcp
description: "Use for GitHub repository research and code analysis, including reading files, inspecting commits and branches, investigating issues and pull requests, and searching code and repositories."
---

# Github

Selected API: 13 tools from `github-mcp-server`.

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

- Open one `connect("github-mcp-server")` session and reuse it for related calls.
- Combine wrappers with normal Python control flow, data structures, processing, and available libraries.
- Follow the Runtime section's file-based execution rule for every MCP orchestration and exploratory probe.
- Use `sample_response=True` when inspecting only the real response shape or representative values. It performs the real MCP call, preserves every dictionary field, retains the first element of each list, and truncates long strings. Use the normal full response when the data itself is needed; sampling is optional, not a required probe.
- Without `output_file`, wrappers return the resulting full or sampled MCP text. Use `output_file` for durable artifacts, cross-execution reuse, explicit deliverables, or responses too unwieldy to return normally; it writes that same resulting text and returns a compact receipt.

```python
import asyncio

from runtime.connection import connect
from servers.github_mcp_server.<tool> import <tool>

async def main():
    async with connect("github-mcp-server") as session:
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

## Selected API (13 tools)

- `get_commit(detail?: none | stats | full_patch = 'stats', owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sha: string, sample_response?: boolean = False)`
  - `detail`: "full_patch" additionally includes the unified diff content for each file and can be very large.
- `get_file_contents(fields?: array[type | name | path | size | sha | url | git_url | html_url | download_url], owner: string, path?: string = '/', ref?: string, repo: string, sha?: string, sample_response?: boolean = False)`
  - `fields`: Subset of fields to return for each entry when the path is a directory. If omitted, all fields are returned. Ignored when the path is a single file. Use this to reduce response size when listing directories and you only need specific fields, e.g. just 'name' and 'type'.
  - `sha`: If specified, it will be used instead of ref
- `issue_read(issue_number: number, method: get | get_comments | get_sub_issues | get_parent | get_labels, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sample_response?: boolean = False)`
- `list_branches(owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sample_response?: boolean = False)`
- `list_commits(author?: string, fields?: array[sha | html_url | commit | author | committer], owner: string, page?: number [min=1], path?: string, perPage?: number [min=1, max=100], repo: string, sha?: string, since?: string, until?: string, sample_response?: boolean = False)`
  - Returns at least 30 results per page by default, but can return more if specified using the perPage parameter (up to 100).
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields, e.g. just 'sha' and 'html_url'.
  - `path`: Only commits containing this file path will be returned
  - `sha`: If not provided, uses the default branch of the repository. If a commit SHA is provided, will list commits up to that SHA.
  - `since`: Only commits after this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
  - `until`: Only commits before this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
- `list_issues(after?: string, direction?: ASC | DESC, field_filters?: array[{field_name: string, value: string}], fields?: array[number | title | body | state | user | labels | assignees | comments | created_at | updated_at | field_values], labels?: array[string], orderBy?: CREATED_AT | UPDATED_AT | COMMENTS, owner: string, perPage?: number [min=1, max=100], repo: string, since?: string, state?: OPEN | CLOSED, sample_response?: boolean = False)`
  - For pagination, use the 'endCursor' from the previous response's 'pageInfo' in the 'after' parameter.
  - `after`: Cursor for pagination. Use the cursor from the previous response.
  - `direction`: If provided, the 'orderBy' also needs to be provided.
  - `field_filters`: Each entry takes a field_name and a value; the server looks up the field and coerces the value to its type (single-select option name, text, number, or YYYY-MM-DD date).
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' and 'field_values' in particular drops the largest per-result data.
  - `orderBy`: If provided, the 'direction' also needs to be provided.
  - `state`: Filter by state, by default both open and closed issues are returned when not provided
- `list_pull_requests(base?: string, direction?: asc | desc, fields?: array[number | title | body | state | draft | merged | mergeable_state | html_url | user | labels | assignees | requested_reviewers | merged_by | head | base | additions | deletions | changed_files | commits | comments | created_at | updated_at | closed_at | merged_at | milestone], head?: string, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], repo: string, sort?: created | updated | popularity | long-running, state?: open | closed | all, sample_response?: boolean = False)`
  - If the user specifies an author, then DO NOT use this tool and use the search_pull_requests tool instead.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' in particular drops the largest per-result data.
- `pull_request_read(after?: string, method: get | get_diff | get_status | get_files | get_commits | get_review_comments | get_reviews | get_comments | get_check_runs, owner: string, page?: number [min=1], perPage?: number [min=1, max=100], pullNumber: number, repo: string, sample_response?: boolean = False)`
  - `after`: Cursor for pagination, used only by the get_review_comments method.
- `search_code(fields?: array[name | path | sha | repository | text_matches], order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: string, sample_response?: boolean = False)`
  - Best for finding exact symbols, functions, classes, or specific code patterns.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'repository' and 'text_matches' in particular drops the largest per-result data.
  - `sort`: Sort field ('indexed' only)
- `search_commits(order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: author-date | committer-date, sample_response?: boolean = False)`
  - `query`: Searches commit messages on the default branch only. Scope the search with `repo:owner/repo`, `org:`, or `user:` (queries without a scope qualifier match across all of GitHub and are usually not what you want).
- `search_issues(fields?: array[number | title | body | state | state_reason | draft | locked | html_url | user | author_association | labels | assignee | assignees | milestone | comments | reactions | created_at | updated_at | closed_at | closed_by | type | repository_url | pull_request | field_values], order?: asc | desc, owner?: string, page?: number [min=1], perPage?: number [min=1, max=100], query: string, repo?: string, sort?: comments | reactions | reactions-+1 | reactions--1 | reactions-smile | reactions-thinking_face | reactions-heart | reactions-tada | interactions | created | updated, sample_response?: boolean = False)`
  - Search issues using natural-language semantic matching. Best for conceptual or paraphrased queries (e.g. "login fails after password reset"). Already scoped to is:issue.
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body', 'reactions', and 'labels' in particular drops the largest per-result data.
  - `owner`: If provided with repo, only issues for this repository are listed.
  - `query`: When the user gives alternative wordings, include them as plain words rather than joining them with OR.
  - `repo`: If provided with owner, only issues for this repository are listed.
- `search_pull_requests(fields?: array[number | title | body | state | state_reason | draft | locked | html_url | user | author_association | labels | assignee | assignees | milestone | comments | reactions | created_at | updated_at | closed_at | closed_by | pull_request | repository_url], order?: asc | desc, owner?: string, page?: number [min=1], perPage?: number [min=1, max=100], query: string, repo?: string, sort?: comments | reactions | reactions-+1 | reactions--1 | reactions-smile | reactions-thinking_face | reactions-heart | reactions-tada | interactions | created | updated, sample_response?: boolean = False)`
  - Search for pull requests in GitHub repositories using issues search syntax already scoped to is:pr
  - `fields`: If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body', 'reactions', and 'labels' in particular drops the largest per-result data.
  - `owner`: If provided with repo, only pull requests for this repository are listed.
  - `repo`: If provided with owner, only pull requests for this repository are listed.
- `search_repositories(minimal_output?: boolean = True, order?: asc | desc, page?: number [min=1], perPage?: number [min=1, max=100], query: string, sort?: stars | forks | help-wanted-issues | updated, sample_response?: boolean = False)`
  - `minimal_output`: When false, returns full GitHub API repository objects.
