"""Generated wrapper for MCP tool `get_file_contents`."""

import json

from runtime.sampling import compact_sample


async def get_file_contents(
    session,
    owner: str,
    repo: str,
    fields: list[str] | None = None,
    path: str = '/',
    ref: str | None = None,
    sha: str | None = None,
    sample_response: bool = False,
    output_file: str | None = None,
):
    """
    Get the contents of a file or directory from a GitHub repository

    Args:
        owner: Repository owner (username or organization)
        repo: Repository name
        fields: Subset of fields to return for each entry when the path is a directory. If omitted, all fields are returned. Ignored when the path is a single file. Use this to reduce response size when listing directories and you only need specific fields, e.g. just 'name' and 'type'.
        path: Path to file/directory
        ref: Accepts optional git refs such as `refs/tags/{tag}`, `refs/heads/{branch}` or `refs/pull/{pr_number}/head`
        sha: Accepts optional commit SHA. If specified, it will be used instead of ref
        sample_response: Return a compact representative sample of the real JSON MCP response.
        output_file: Write the resulting textual MCP response here and return a compact receipt.

    Returns:
        MCP content joined as text, or a compact file receipt when output_file is set.
    """
    args = {}
    args["owner"] = owner
    args["repo"] = repo
    if fields is not None: args["fields"] = fields
    if path is not None: args["path"] = path
    if ref is not None: args["ref"] = ref
    if sha is not None: args["sha"] = sha

    result = await session.call_tool("get_file_contents", arguments=args)
    texts = [content.text if hasattr(content, "text") else str(content) for content in result.content]
    full_text = "\n".join(texts)

    if sample_response:
        try:
            parsed = json.loads(full_text)
        except json.JSONDecodeError as error:
            raise ValueError(
                "sample_response=True requires a valid JSON response from MCP tool `get_file_contents`"
            ) from error
        full_text = json.dumps(compact_sample(parsed), ensure_ascii=False)

    if output_file:
        with open(output_file, "w") as handle:
            handle.write(full_text)
        line_count = full_text.count("\n") + (1 if full_text else 0)
        return f"Wrote {len(full_text)} chars ({line_count} lines) to {output_file}"
    return full_text
