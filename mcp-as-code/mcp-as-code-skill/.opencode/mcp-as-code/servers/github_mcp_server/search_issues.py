"""Generated wrapper for MCP tool `search_issues`."""

import json

from runtime.sampling import compact_sample


async def search_issues(
    session,
    query: str,
    fields: list[str] | None = None,
    order: str | None = None,
    owner: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    repo: str | None = None,
    sort: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Search issues using natural-language semantic matching. Best for conceptual or
    paraphrased queries (e.g. "login fails after password reset"). Already scoped to
    is:issue.

    Args:
        query: The search query, as natural language. When the user gives alternative wordings, include them as plain words rather than joining them with OR.
        fields: Subset of fields to return for each issue result. If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body', 'reactions', and 'labels' in particular drops the largest per-result data.
        order: Sort order (values: asc, desc)
        owner: Optional repository owner. If provided with repo, only issues for this repository are listed.
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        repo: Optional repository name. If provided with owner, only issues for this repository are listed.
        sort: Sort field by number of matches of categories, defaults to best match (values: comments, reactions, reactions-+1, reactions--1, reactions-smile, reactions-thinking_face, reactions-heart, reactions-tada, interactions, created, updated)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["query"] = query
    if fields is not None: args["fields"] = fields
    if order is not None: args["order"] = order
    if owner is not None: args["owner"] = owner
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage
    if repo is not None: args["repo"] = repo
    if sort is not None: args["sort"] = sort

    result = await session.call_tool("search_issues", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `search_issues`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
