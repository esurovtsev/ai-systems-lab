"""Generated wrapper for MCP tool `search_commits`."""

import json

from runtime.sampling import compact_sample


async def search_commits(
    session,
    query: str,
    order: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    sort: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Search for commits across GitHub repositories using GitHub's commit search syntax.
    Useful for finding specific changes, authors, or messages across one or many
    repositories. Searches the default branch only.

    Args:
        query: Commit search query (GitHub commit search REST). Searches commit messages on the default branch only. Scope the search with `repo:owner/repo`, `org:`, or `user:` (queries without a scope qualifier match across all of GitHub and are usually not what you want). Other qualifiers: `author:`, `committer:`, `author-name:`, `committer-name:`, `author-email:`, `committer-email:`, `author-date:`, `committer-date:` (supports `>`, `<`, `>=`, `<=`, and `YYYY-MM-DD..YYYY-MM-DD` ranges), `merge:true|false`, `hash:`, `tree:`, `parent:`, `is:public`. Examples: `repo:owner/repo fix panic`; `org:github author:defunkt committer-date:>=2024-01-01`; `"refactor cache" repo:o/r`; `hash:abc1234 repo:o/r`.
        order: Sort order (values: asc, desc)
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sort: Sort by author or committer date (defaults to best match) (values: author-date, committer-date)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["query"] = query
    if order is not None: args["order"] = order
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage
    if sort is not None: args["sort"] = sort

    result = await session.call_tool("search_commits", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `search_commits`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
