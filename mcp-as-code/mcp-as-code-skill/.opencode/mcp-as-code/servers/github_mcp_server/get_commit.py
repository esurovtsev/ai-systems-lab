"""Generated wrapper for MCP tool `get_commit`."""

import json

from runtime.sampling import compact_sample


async def get_commit(
    session,
    owner: str,
    repo: str,
    sha: str,
    detail: str = 'stats',
    page: float | None = None,
    perPage: float | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Get details for a commit from a GitHub repository

    Args:
        owner: Repository owner
        repo: Repository name
        sha: Commit SHA, branch name, or tag name
        detail: Level of detail to include for changed files. "none" omits stats and files entirely. "stats" (default) includes per-file metadata: filename, status, and lines-of-code counts (additions, deletions, changes), with no patch content. "full_patch" additionally includes the unified diff content for each file and can be very large. (values: none, stats, full_patch)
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
    args["sha"] = sha
    if detail is not None: args["detail"] = detail
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage

    result = await session.call_tool("get_commit", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `get_commit`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
