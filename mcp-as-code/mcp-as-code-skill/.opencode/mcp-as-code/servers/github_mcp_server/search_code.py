"""Generated wrapper for MCP tool `search_code`."""

import json

from runtime.sampling import compact_sample


async def search_code(
    session,
    query: str,
    fields: list[str] | None = None,
    order: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    sort: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Fast and precise code search across ALL GitHub repositories using GitHub's native search
    engine. Best for finding exact symbols, functions, classes, or specific code patterns.

    Args:
        query: Search query (GitHub code search REST). Implicit AND between terms; supports `OR`, `NOT`, and `"quoted phrase"` for exact match. Qualifiers: `repo:owner/repo`, `org:`, `user:`, `language:`, `path:dir` (prefix match), `filename:exact.ext`, `extension:`, `in:file`, `in:path`, `size:`, `is:archived`, `is:fork`. Max 256 chars. Examples: `WithContext language:go org:github`; `"package main" repo:o/r`; `func extension:go path:cmd repo:o/r`; `NOT TODO language:go repo:o/r`.
        fields: Subset of fields to return for each code search result. If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'repository' and 'text_matches' in particular drops the largest per-result data.
        order: Sort order for results (values: asc, desc)
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sort: Sort field ('indexed' only)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["query"] = query
    if fields is not None: args["fields"] = fields
    if order is not None: args["order"] = order
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage
    if sort is not None: args["sort"] = sort

    result = await session.call_tool("search_code", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `search_code`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
