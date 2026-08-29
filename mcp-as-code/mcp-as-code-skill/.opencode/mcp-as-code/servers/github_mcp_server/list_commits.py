"""Generated wrapper for MCP tool `list_commits`."""

import json

from runtime.sampling import compact_sample


async def list_commits(
    session,
    owner: str,
    repo: str,
    author: str | None = None,
    fields: list[str] | None = None,
    page: float | None = None,
    path: str | None = None,
    perPage: float | None = None,
    sha: str | None = None,
    since: str | None = None,
    until: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Get list of commits of a branch in a GitHub repository. Returns at least 30 results per
    page by default, but can return more if specified using the perPage parameter (up to
    100).

    Args:
        owner: Repository owner
        repo: Repository name
        author: Author username or email address to filter commits by
        fields: Subset of fields to return for each commit. If omitted, all fields are returned. Use this to reduce response size when you only need specific fields, e.g. just 'sha' and 'html_url'.
        page: Page number for pagination (min 1) (min=1)
        path: Only commits containing this file path will be returned
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sha: Commit SHA, branch or tag name to list commits of. If not provided, uses the default branch of the repository. If a commit SHA is provided, will list commits up to that SHA.
        since: Only commits after this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
        until: Only commits before this date will be returned (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ or YYYY-MM-DD)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["owner"] = owner
    args["repo"] = repo
    if author is not None: args["author"] = author
    if fields is not None: args["fields"] = fields
    if page is not None: args["page"] = page
    if path is not None: args["path"] = path
    if perPage is not None: args["perPage"] = perPage
    if sha is not None: args["sha"] = sha
    if since is not None: args["since"] = since
    if until is not None: args["until"] = until

    result = await session.call_tool("list_commits", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `list_commits`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
