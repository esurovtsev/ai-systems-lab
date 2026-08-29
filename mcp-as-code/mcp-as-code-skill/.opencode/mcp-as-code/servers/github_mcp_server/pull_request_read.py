"""Generated wrapper for MCP tool `pull_request_read`."""

import json

from runtime.sampling import compact_sample


async def pull_request_read(
    session,
    method: str,
    owner: str,
    pullNumber: float,
    repo: str,
    after: str | None = None,
    page: float | None = None,
    perPage: float | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Get information on a specific pull request in GitHub repository.

    Args:
        method: Action to specify what pull request data needs to be retrieved from GitHub. Possible options: 1. get - Get details of a specific pull request. 2. get_diff - Get the diff of a pull request. 3. get_status - Get combined commit status of a head commit in a pull request. 4. get_files - Get the list of files changed in a pull request. Use with pagination parameters to control the number of results returned. 5. get_commits - Get the list of commits on a pull request. Use with pagination parameters to control the number of results returned. 6. get_review_comments - Get review threads on a pull request. Each thread contains logically grouped review comments made on the same code location during pull request reviews. Returns threads with metadata (isResolved, isOutdated, isCollapsed) and their associated comments. Use cursor-based pagination (perPage, after) to control results. 7. get_reviews - Get the reviews on a pull request. When asked for review comments, use get_review_comments method. Use with pagination parameters to control the number of results returned. 8. get_comments - Get comments on a pull request. Use this if user doesn't specifically want review comments. Use with pagination parameters to control the number of results returned. 9. get_check_runs - Get check runs for the head commit of a pull request. Check runs are the individual CI/CD jobs and checks that run on the PR. (values: get, get_diff, get_status, get_files, get_commits, get_review_comments, get_reviews, get_comments, get_check_runs)
        owner: Repository owner
        pullNumber: Pull request number
        repo: Repository name
        after: Cursor for pagination, used only by the get_review_comments method. Pass the endCursor from the previous page's PageInfo to fetch the next page.
        page: Page number for pagination (min 1) (min=1)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["method"] = method
    args["owner"] = owner
    args["pullNumber"] = pullNumber
    args["repo"] = repo
    if after is not None: args["after"] = after
    if page is not None: args["page"] = page
    if perPage is not None: args["perPage"] = perPage

    result = await session.call_tool("pull_request_read", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `pull_request_read`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
