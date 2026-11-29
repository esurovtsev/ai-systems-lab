#!/usr/bin/env python3
"""Summarize all analyzed benchmark runs for modes with available results."""

from __future__ import annotations

import json
import math
import re
import statistics
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModeSpec:
    key: str
    label: str


@dataclass(frozen=True)
class RunSummary:
    artifact_exists: bool
    artifact_valid_json: bool
    schema_valid: bool
    duration_seconds: float | None
    final_context: float
    tool_calls: float
    tool_output_chars: float

    @property
    def success(self) -> bool:
        return self.artifact_exists and self.artifact_valid_json and self.schema_valid


MODE_SPECS = (
    ModeSpec("classical", "Classical MCP"),
    ModeSpec("code-mode", "Code Mode"),
    ModeSpec("mcp-as-code", "MCP-as-Code"),
)


class StatsError(RuntimeError):
    """Saved benchmark summaries cannot be reported safely."""


def malformed(spec: ModeSpec, path: Path, detail: str) -> StatsError:
    return StatsError(f"Malformed run summary for {spec.label}: {path} ({detail}).")


def required_bool(data: dict[str, Any], key: str, spec: ModeSpec, path: Path) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise malformed(spec, path, f"{key} must be a boolean")
    return value


def required_number(data: dict[str, Any], key: str, spec: ModeSpec, path: Path) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise malformed(spec, path, f"{key} must be a number")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise malformed(spec, path, f"{key} must be finite and non-negative")
    return result


def parse_summary(path: Path, spec: ModeSpec) -> RunSummary:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise malformed(spec, path, f"unreadable or invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise malformed(spec, path, "top-level value must be an object")
    if data.get("mode") != spec.key:
        raise malformed(spec, path, f"mode must be {spec.key!r}")

    duration_value = data.get("duration_seconds")
    duration = None if duration_value is None else required_number(
        data, "duration_seconds", spec, path
    )

    return RunSummary(
        artifact_exists=required_bool(data, "artifact_exists", spec, path),
        artifact_valid_json=required_bool(data, "artifact_valid_json", spec, path),
        schema_valid=required_bool(data, "schema_valid", spec, path),
        duration_seconds=duration,
        final_context=required_number(data, "final_effective_input_tokens", spec, path),
        tool_calls=required_number(data, "tool_calls", spec, path),
        tool_output_chars=required_number(data, "outer_tool_output_chars", spec, path),
    )


def load_mode_runs(results_dir: Path, spec: ModeSpec) -> list[RunSummary]:
    pattern = re.compile(rf"^{re.escape(spec.key)}-(\d+)-summary\.json$")
    paths = []
    if results_dir.is_dir():
        for path in results_dir.iterdir():
            match = pattern.fullmatch(path.name)
            if match and path.is_file():
                paths.append((int(match.group(1)), path))
    return [parse_summary(path, spec) for _, path in sorted(paths)]


def display_width(value: str) -> int:
    width = 0
    for character in value:
        if unicodedata.combining(character):
            continue
        width += 2 if unicodedata.east_asian_width(character) in {"F", "W"} else 1
    return width


def pad(value: str, width: int) -> str:
    return value + " " * (width - display_width(value))


def table(headers: list[str], rows: list[list[str]]) -> str:
    columns = list(zip(headers, *rows))
    widths = [max(display_width(value) for value in column) for column in columns]

    def border(left: str, middle: str, right: str) -> str:
        return left + middle.join("─" * (width + 2) for width in widths) + right

    def rendered_row(values: list[str]) -> str:
        return "│" + "│".join(
            f" {pad(value, width)} " for value, width in zip(values, widths)
        ) + "│"

    lines = [border("┌", "┬", "┐"), rendered_row(headers), border("├", "┼", "┤")]
    lines.extend(rendered_row(row) for row in rows)
    lines.append(border("└", "┴", "┘"))
    return "\n".join(lines)


def median(values: list[float], suffix: str = "") -> str:
    if not values:
        return "—"
    value = statistics.median(values)
    if suffix in {" tokens", " chars"} and value >= 1_000_000:
        shown = f"{value / 1_000_000:.1f}M"
    elif suffix in {" tokens", " chars"} and value >= 1_000:
        shown = f"{value / 1_000:.1f}K"
    else:
        shown = f"{value:.1f}" if not value.is_integer() else str(int(value))
    return f"{shown}{suffix}"


def render(results_dir: Path) -> str:
    available = []
    for spec in MODE_SPECS:
        runs = load_mode_runs(results_dir, spec)
        if runs:
            available.append((spec, runs))

    if not available:
        return f"No analyzed benchmark runs found in {results_dir}."

    rows = []
    for spec, runs in available:
        successful = [run for run in runs if run.success]
        durations = [run.duration_seconds for run in runs if run.duration_seconds is not None]
        contexts = [run.final_context for run in runs]
        time_label = (
            " to result" if len(successful) == len(runs)
            else " to stop" if not successful
            else " per run"
        )
        typical_time = median(durations, "s")
        rows.append([
            spec.label,
            str(len(runs)),
            f"{len(successful)}/{len(runs)}",
            median(contexts, " tokens"),
            typical_time + time_label if durations else "—",
        ])

    headers = [
        "Mode",
        "Runs",
        "Valid results",
        "Final context",
        "Typical time",
    ]
    return (
        "=== MCP Benchmark Statistics ===\n\n"
        + table(headers, rows)
        + "\n\nTypical time and final context include failed runs."
    )


def main() -> int:
    root = Path(__file__).resolve().parent
    try:
        print(render(root / "benchmark-results"))
    except StatsError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
