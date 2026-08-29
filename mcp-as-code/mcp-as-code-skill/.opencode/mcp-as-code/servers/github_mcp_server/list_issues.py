"""Generated wrapper for MCP tool `list_issues`."""

import json

from runtime.sampling import compact_sample


async def list_issues(
    session,
    owner: str,
    repo: str,
    after: str | None = None,
    direction: str | None = None,
    field_filters: list[dict] | None = None,
    fields: list[str] | None = None,
    labels: list[str] | None = None,
    orderBy: str | None = None,
    perPage: float | None = None,
    since: str | None = None,
    state: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    List issues in a GitHub repository. For pagination, use the 'endCursor' from the
    previous response's 'pageInfo' in the 'after' parameter.

    Args:
        owner: Repository owner
        repo: Repository name
        after: Cursor for pagination. Use the cursor from the previous response.
        direction: Order direction. If provided, the 'orderBy' also needs to be provided. (values: ASC, DESC)
        field_filters: Filter by custom issue field values. Each entry takes a field_name and a value; the server looks up the field and coerces the value to its type (single-select option name, text, number, or YYYY-MM-DD date).
        fields: Subset of fields to return for each issue. If omitted, all fields are returned. Use this to reduce response size when you only need specific fields; omitting 'body' and 'field_values' in particular drops the largest per-result data.
        labels: Filter by labels
        orderBy: Order issues by field. If provided, the 'direction' also needs to be provided. (values: CREATED_AT, UPDATED_AT, COMMENTS)
        perPage: Results per page for pagination (min 1, max 100) (min=1, max=100)
        since: Filter by date (ISO 8601 timestamp)
        state: Filter by state, by default both open and closed issues are returned when not provided (values: OPEN, CLOSED)
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["owner"] = owner
    args["repo"] = repo
    if after is not None: args["after"] = after
    if direction is not None: args["direction"] = direction
    if field_filters is not None: args["field_filters"] = field_filters
    if fields is not None: args["fields"] = fields
    if labels is not None: args["labels"] = labels
    if orderBy is not None: args["orderBy"] = orderBy
    if perPage is not None: args["perPage"] = perPage
    if since is not None: args["since"] = since
    if state is not None: args["state"] = state

    result = await session.call_tool("list_issues", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `list_issues`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
