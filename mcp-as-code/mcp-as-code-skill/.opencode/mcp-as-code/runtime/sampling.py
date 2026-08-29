"""Generic compact sampling for structured MCP responses."""


def compact_sample(value, max_string_length=120):
    if isinstance(value, dict):
        return {
            key: compact_sample(item, max_string_length)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return (
            [compact_sample(value[0], max_string_length)]
            if value
            else []
        )

    if isinstance(value, str):
        return (
            value
            if len(value) <= max_string_length
            else value[:max_string_length] + "…"
        )

    return value
