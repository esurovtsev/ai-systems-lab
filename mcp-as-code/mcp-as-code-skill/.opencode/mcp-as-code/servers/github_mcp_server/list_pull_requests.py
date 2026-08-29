"""Generated wrapper for MCP tool `list_pull_requests`."""

import json

from runtime.sampling import compact_sample


async def list_pull_requests(
    session,
    owner: str,
    repo: str,
    base: str | None = None,
    direction: str | None = None,
    fields: list[str] | None = None,
    head: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    sort: str | None = None,
    state: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    List pull requests in a GitHub repository. If the user specifies an author, then DO NOT
    use this tool and use the search_pull_requests tool instead.

    Args:
        owner: Repository owner
        repo: Repository name
        base: Filter by base branch
        direction: Sort direction (values: asc, desc)
        fields: Subset of fields to return for each pull request. If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' in particular drops the largest per-result data.
        head: Filter by head user/org and branch
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sort: Sort by (values: created, updated, popularity, long-running)
        state: Filter by state (values: open, closed, all)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["owner"] = owner
    args["repo"] = repo
    if base is not None: args["base"] = base
    if direction is not None: args["direction"] = direction
    if fields is not None: args["fields"] = fields
    if head is not None: args["head"] = head
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage
    if sort is not None: args["sort"] = sort
    if state is not None: args["state"] = state

    result = await session.call_tool("list_pull_requests", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `list_pull_requests`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
