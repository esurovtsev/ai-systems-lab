"""Generated wrapper for MCP tool `list_branches`."""

import json

from runtime.sampling import compact_sample


async def list_branches(
    session,
    owner: str,
    repo: str,
    page: float | None = None,
    perPage: float | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    List branches in a GitHub repository

    Args:
        owner: Repository owner
        repo: Repository name
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["owner"] = owner
    args["repo"] = repo
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage

    result = await session.call_tool("list_branches", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `list_branches`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
