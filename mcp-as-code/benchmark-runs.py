#!/usr/bin/env python3
"""Summarize reliability and successful-run medians for all benchmark runs."""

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
    analyze_command: str


@dataclass(frozen=True)
class RunSummary:
    artifact_exists: bool
    artifact_valid_json: bool
    schema_valid: bool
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


class RunsError(RuntimeError):
    """Preserved benchmark history cannot be summarized safely."""


def malformed(spec: ModeSpec, path: Path, detail: str) -> RunsError:
    return RunsError(
        f"Malformed run summary for {spec.label}: {path} ({detail}). "
        "Preserve the file and repair or replace it before summarizing run history."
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


def parse_summary(path: Path, spec: ModeSpec) -> RunSummary:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise malformed(spec, path, f"unreadable or invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise malformed(spec, path, "top-level value must be an object")
    required = {
        "mode",
        "artifact_exists",
        "artifact_valid_json",
        "schema_valid",
        "duration_seconds",
        "final_effective_input_tokens",
    }
    missing = sorted(required - data.keys())
    if missing:
        raise malformed(spec, path, f"missing field(s): {', '.join(missing)}")
    if data["mode"] != spec.key:
        raise malformed(spec, path, f"mode must be {spec.key!r}")

    duration = None
    if data["duration_seconds"] is not None:
        duration = required_number(data, "duration_seconds", spec, path)
    return RunSummary(
        artifact_exists=required_bool(data, "artifact_exists", spec, path),
        artifact_valid_json=required_bool(data, "artifact_valid_json", spec, path),
        schema_valid=required_bool(data, "schema_valid", spec, path),
        duration_seconds=duration,
        final_context=required_number(data, "final_effective_input_tokens", spec, path),
    )


def load_mode_runs(results_dir: Path, spec: ModeSpec) -> list[RunSummary]:
    pattern = re.compile(rf"^{re.escape(spec.key)}-(\d+)-summary\.json$")
    paths = []
    if results_dir.is_dir():
        for path in results_dir.iterdir():
            match = pattern.fullmatch(path.name)
            if match and path.is_file():
                paths.append((int(match.group(1)), path))
    if not paths:
        raise RunsError(
            f"No analyzed runs found for {spec.label} in {results_dir}. "
            f"Run that benchmark and analyze it with {spec.analyze_command}."
        )
    return [parse_summary(path, spec) for _, path in sorted(paths)]


def compact_number(value: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    if value.is_integer():
        return str(int(value))
    return f"{value:.1f}"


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


def render(results_dir: Path) -> str:
    rows = []
    for spec in MODE_SPECS:
        runs = load_mode_runs(results_dir, spec)
        successful = [run for run in runs if run.success]
        success_count = len(successful)
        success_rate = success_count * 100 / len(runs)
        durations = [run.duration_seconds for run in successful if run.duration_seconds is not None]
        duration = f"{statistics.median(durations):.1f}s" if durations else "—"
        contexts = [run.final_context for run in successful]
        context = f"{compact_number(float(statistics.median(contexts)))} tokens" if contexts else "—"
        rows.append([
            spec.label,
            str(len(runs)),
            f"{success_count}/{len(runs)} ({success_rate:.0f}%)",
            duration,
            context,
        ])
    headers = ["Mode", "Runs", "Success", "Median duration", "Median final context"]
    return f"=== MCP Benchmark Runs ===\n\n{table(headers, rows)}"


def main() -> int:
    root = Path(__file__).resolve().parent
    try:
        output = render(root / "benchmark-results")
    except RunsError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
