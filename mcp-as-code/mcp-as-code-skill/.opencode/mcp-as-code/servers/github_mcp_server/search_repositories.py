"""Generated wrapper for MCP tool `search_repositories`."""

import json

from runtime.sampling import compact_sample


async def search_repositories(
    session,
    query: str,
    minimal_output: bool = True,
    order: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    sort: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Find GitHub repositories by name, description, readme, topics, or other metadata.
    Perfect for discovering projects, finding examples, or locating specific repositories
    across GitHub.

    Args:
        query: Repository search query. Examples: 'machine learning in:name stars:>1000 language:python', 'topic:react', 'user:facebook'. Supports advanced search syntax for precise filtering.
        minimal_output: Return minimal repository information (default: true). When false, returns full GitHub API repository objects.
        order: Sort order (values: asc, desc)
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sort: Sort repositories by field, defaults to best match (values: stars, forks, help-wanted-issues, updated)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["query"] = query
    if minimal_output is not None: args["minimal_output"] = minimal_output
    if order is not None: args["order"] = order
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage
    if sort is not None: args["sort"] = sort

    result = await session.call_tool("search_repositories", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `search_repositories`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
