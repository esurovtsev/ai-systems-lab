#!/usr/bin/env python3
"""Render a compact human-readable comparison of benchmark summaries."""

from __future__ import annotations

import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModeSpec:
    key: str
    label: str
    analyze_command: str


@dataclass(frozen=True)
class Summary:
    spec: ModeSpec
    artifact_exists: bool
    artifact_valid_json: bool
    schema_valid: bool
    records: int | None
    duration_seconds: float | None
    final_context: float

    @property
    def success(self) -> bool:
        return self.artifact_exists and self.artifact_valid_json and self.schema_valid


MODE_SPECS = (
    ModeSpec("classical", "Classical MCP", "./classical-mcp/analyze.sh"),
    ModeSpec("code-mode", "Code Mode", "./opencode-code-mode/analyze.sh"),
    ModeSpec("mcp-as-code", "MCP-as-Code", "./mcp-as-code-skill/analyze.sh"),
)


class ComparisonError(RuntimeError):
    """The comparison cannot be rendered from the available summaries."""


def malformed(spec: ModeSpec, path: Path, detail: str) -> ComparisonError:
    return ComparisonError(
        f"Malformed summary for {spec.label}: {path} ({detail}). "
        f"Analyze that benchmark again with {spec.analyze_command}."
    )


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
        raise malformed(spec, path, f"{key} must be a finite non-negative number")
    return result


def parse_summary_text(text: str, spec: ModeSpec, path: Path) -> Summary:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise malformed(spec, path, f"invalid JSON: {error.msg}") from error
    if not isinstance(data, dict):
        raise malformed(spec, path, "top-level value must be an object")
    required_fields = {
        "mode",
        "artifact_exists",
        "artifact_valid_json",
        "schema_valid",
        "records",
        "duration_seconds",
        "final_effective_input_tokens",
    }
    missing_fields = sorted(required_fields - data.keys())
    if missing_fields:
        raise malformed(spec, path, f"missing field(s): {', '.join(missing_fields)}")
    if data.get("mode") != spec.key:
        raise malformed(spec, path, f"mode must be {spec.key!r}")

    artifact_exists = required_bool(data, "artifact_exists", spec, path)
    artifact_valid_json = required_bool(data, "artifact_valid_json", spec, path)
    schema_valid = required_bool(data, "schema_valid", spec, path)

    records_value = data.get("records")
    if records_value is not None and (
        isinstance(records_value, bool) or not isinstance(records_value, int) or records_value < 0
    ):
        raise malformed(spec, path, "records must be null or a non-negative integer")

    duration_value = data.get("duration_seconds")
    duration = None
    if duration_value is not None:
        duration = required_number(data, "duration_seconds", spec, path)

    final_context = required_number(data, "final_effective_input_tokens", spec, path)

    summary = Summary(
        spec=spec,
        artifact_exists=artifact_exists,
        artifact_valid_json=artifact_valid_json,
        schema_valid=schema_valid,
        records=records_value,
        duration_seconds=duration,
        final_context=final_context,
    )
    if summary.success and summary.records is None:
        raise malformed(spec, path, "records must be present for a successful artifact")
    return summary


def latest_summary_path(results_dir: Path, spec: ModeSpec) -> Path:
    pattern = re.compile(rf"^{re.escape(spec.key)}-(\d+)-summary\.json$")
    candidates = []
    if results_dir.is_dir():
        for path in results_dir.iterdir():
            match = pattern.fullmatch(path.name)
            if match and path.is_file():
                candidates.append((int(match.group(1)), path))
    if not candidates:
        raise ComparisonError(
            f"No analyzed run found for {spec.label} in {results_dir}. "
            f"Run that benchmark and analyze it with {spec.analyze_command}."
        )
    return max(candidates, key=lambda candidate: candidate[0])[1]


def load_summaries(results_dir: Path) -> list[Summary]:
    summaries = []
    for spec in MODE_SPECS:
        path = latest_summary_path(results_dir, spec)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise malformed(spec, path, f"cannot read UTF-8 JSON: {error}") from error
        summaries.append(parse_summary_text(text, spec, path))
    return summaries


def compact_number(value: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    if value.is_integer():
        return str(int(value))
    return f"{value:.1f}"


def overhead(value: float, baseline: float) -> str:
    if baseline <= 0:
        return ""
    return f" (+{((value / baseline) - 1) * 100:.1f}%)"


def resource_value(value: float, minimum: float, suffix: str = "") -> str:
    shown = f"{compact_number(value)}{suffix}"
    if value == minimum:
        return f"✅ {shown}"
    return shown + overhead(value, minimum)


def duration_value(summary: Summary, fastest: float | None) -> str:
    duration = summary.duration_seconds
    if duration is None:
        return "— (failed)" if not summary.success else "—"
    shown = f"{duration:.1f}s"
    if not summary.success:
        return f"{shown} (failed)"
    if fastest is not None and duration == fastest:
        return f"✅ {shown}"
    return shown + (overhead(duration, fastest) if fastest is not None else "")


def display_width(text: str) -> int:
    width = 0
    for character in text:
        if unicodedata.combining(character):
            continue
        width += 2 if unicodedata.east_asian_width(character) in {"F", "W"} else 1
    return width


def pad(text: str, width: int) -> str:
    return text + " " * (width - display_width(text))


def table(headers: list[str], rows: list[list[str]]) -> str:
    columns = list(zip(headers, *rows))
    widths = [max(display_width(value) for value in column) for column in columns]

    def border(left: str, middle: str, right: str) -> str:
        return left + middle.join("─" * (width + 2) for width in widths) + right

    def rendered_row(values: list[str]) -> str:
        return "│" + "│".join(f" {pad(value, width)} " for value, width in zip(values, widths)) + "│"

    lines = [border("┌", "┬", "┐"), rendered_row(headers), border("├", "┼", "┤")]
    lines.extend(rendered_row(row) for row in rows)
    lines.append(border("└", "┴", "┘"))
    return "\n".join(lines)


def joined_names(summaries: list[Summary]) -> str:
    names = [summary.spec.label for summary in summaries]
    if len(names) <= 1:
        return names[0]
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def notes(summaries: list[Summary], fastest: float | None, min_context: float) -> list[str]:
    result = []
    failed = [summary for summary in summaries if not summary.success]
    if failed:
        verb = "did not produce" if len(failed) == 1 else "did not produce"
        result.append(f"{joined_names(failed)} {verb} a valid benchmark artifact.")

    if fastest is not None:
        fastest_modes = [
            summary for summary in summaries
            if summary.success and summary.duration_seconds == fastest
        ]
        if len(fastest_modes) == 1:
            result.append(f"{fastest_modes[0].spec.label} was the fastest successful run.")
        else:
            result.append(f"{joined_names(fastest_modes)} tied for fastest successful run.")

    context_modes = [summary for summary in summaries if summary.final_context == min_context]
    context_verb = "used" if len(context_modes) == 1 else "tied for"
    result.append(f"{joined_names(context_modes)} {context_verb} the smallest final input context.")
    return result[:3]


def render(summaries: list[Summary]) -> str:
    successful_durations = [
        summary.duration_seconds
        for summary in summaries
        if summary.success and summary.duration_seconds is not None
    ]
    fastest = min(successful_durations) if successful_durations else None
    min_context = min(summary.final_context for summary in summaries)

    rows = [
        ["Result", *["✅ Success" if summary.success else "❌ Failed" for summary in summaries]],
        ["Records", *[str(summary.records) if summary.success else "—" for summary in summaries]],
        ["Duration", *[duration_value(summary, fastest) for summary in summaries]],
        ["Final input context", *[resource_value(summary.final_context, min_context, " tokens") for summary in summaries]],
        ["Valid artifact", *["✅ Yes" if summary.success else "❌ No" for summary in summaries]],
    ]
    headers = ["", *[summary.spec.label for summary in summaries]]
    note_lines = notes(summaries, fastest, min_context)
    rendered_notes = "\n".join(f"  • {note}" for note in note_lines)
    return f"=== MCP Benchmark Comparison ===\n\n{table(headers, rows)}\n\nNotes\n{rendered_notes}"


def main() -> int:
    root = Path(__file__).resolve().parent
    try:
        summaries = load_summaries(root / "benchmark-results")
    except ComparisonError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(render(summaries))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
