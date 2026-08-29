"""Generated wrapper for MCP tool `issue_read`."""

import json

from runtime.sampling import compact_sample


async def issue_read(
    session,
    issue_number: float,
    method: str,
    owner: str,
    repo: str,
    page: float | None = None,
    perPage: float | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Get information about a specific issue in a GitHub repository.

    Args:
        issue_number: The number of the issue
        method: The read operation to perform on a single issue. Options are: 1. get - Get issue details. Also returns best-effort hierarchy flags (`has_parent`, `has_children`); `parent` and `sub_issues_summary` are optional relationship summaries, and `closed_by_pull_requests` summarizes the pull requests configured to close the issue as `total_count` plus up to 5 `references`. 2. get_comments - Get issue comments. 3. get_sub_issues - Get sub-issues (children) of the issue. 4. get_parent - Get the parent issue, if this issue is a sub-issue of another. 5. get_labels - Get labels assigned to the issue. (values: get, get_comments, get_sub_issues, get_parent, get_labels)
        owner: The owner of the repository
        repo: The name of the repository
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["issue_number"] = issue_number
    args["method"] = method
    args["owner"] = owner
    args["repo"] = repo
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage

    result = await session.call_tool("issue_read", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `issue_read`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
