#!/usr/bin/env python3
"""Export and summarize the latest OpenCode benchmark session."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


ARTIFACT_NAME = "kubernetes-comment-authors.json"
EXPECTED_RECORD_KEYS = {
    "issue_number",
    "author",
    "comment_count",
    "total_body_length",
    "first_comment_at",
    "last_comment_at",
    "comments_with_code_block",
    "comments_with_url",
    "comments_with_user_mention",
}


class BenchmarkError(RuntimeError):
    """A benchmark session could not be analyzed safely."""


def run_opencode(arguments: list[str]) -> str:
    try:
        result = subprocess.run(
            ["opencode", *arguments],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        raise BenchmarkError("OpenCode CLI was not found on PATH") from error

    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
        raise BenchmarkError(f"OpenCode command failed: {detail}")
    return result.stdout


def run_opencode_large(arguments: list[str]) -> str:
    """Capture potentially large CLI output without relying on a bounded stdout pipe."""
    try:
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(
                ["opencode", *arguments],
                check=False,
                stdout=output,
                stderr=subprocess.PIPE,
            )
            output.seek(0)
            stdout = output.read().decode("utf-8")
    except FileNotFoundError as error:
        raise BenchmarkError("OpenCode CLI was not found on PATH") from error
    except UnicodeDecodeError as error:
        raise BenchmarkError("OpenCode command returned non-UTF-8 output") from error

    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise BenchmarkError(f"OpenCode command failed: {stderr or 'unknown error'}")
    return stdout


def parse_json(text: str, source: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise BenchmarkError(f"{source} did not return valid JSON: {error}") from error


def latest_session(cwd: Path) -> dict[str, Any]:
    sessions = parse_json(
        run_opencode(["session", "list", "--format", "json", "--max-count", "100"]),
        "opencode session list",
    )
    if not isinstance(sessions, list):
        raise BenchmarkError("opencode session list returned an unexpected JSON shape")

    matches: list[dict[str, Any]] = []
    for session in sessions:
        if not isinstance(session, dict) or not isinstance(session.get("directory"), str):
            continue
        try:
            directory = Path(session["directory"]).expanduser().resolve()
        except (OSError, RuntimeError):
            continue
        if directory == cwd:
            matches.append(session)

    if not matches:
        raise BenchmarkError(f"No OpenCode session found for current directory: {cwd}")

    def order(session: dict[str, Any]) -> tuple[int, int, str]:
        updated = session.get("updated")
        created = session.get("created")
        session_id = session.get("id")
        return (
            updated if isinstance(updated, int) else -1,
            created if isinstance(created, int) else -1,
            session_id if isinstance(session_id, str) else "",
        )

    selected = max(matches, key=order)
    session_id = selected.get("id")
    if not isinstance(session_id, str) or not re.fullmatch(r"ses_[A-Za-z0-9]+", session_id):
        raise BenchmarkError("Latest session has an invalid or missing session ID")
    return selected


def number(value: Any, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BenchmarkError(f"Final assistant token field is missing or invalid: {name}")
    return value


def final_tokens(messages: Any) -> dict[str, int | float | None]:
    if not isinstance(messages, list):
        raise BenchmarkError("Session export has no valid messages array")

    candidates: list[dict[str, Any]] = []
    for message in messages:
        if not isinstance(message, dict):
            continue
        info = message.get("info")
        if not isinstance(info, dict):
            continue
        if info.get("role") != "assistant" or info.get("summary") is True:
            continue
        if info.get("finish") is None or not isinstance(info.get("tokens"), dict):
            continue
        candidates.append(info)

    if not candidates:
        raise BenchmarkError("No completed non-summary assistant inference with token metadata was found")

    tokens = candidates[-1]["tokens"]
    cache = tokens.get("cache")
    if not isinstance(cache, dict):
        raise BenchmarkError("Final assistant token metadata has no cache breakdown")

    non_cached_input = number(tokens.get("input"), "input")
    cache_read = number(cache.get("read"), "cache.read")
    cache_write = number(cache.get("write"), "cache.write")
    output = number(tokens.get("output"), "output")
    reasoning = number(tokens.get("reasoning"), "reasoning")
    total_value = tokens.get("total")
    total = None if total_value is None else number(total_value, "total")

    return {
        "final_effective_input_tokens": non_cached_input + cache_read + cache_write,
        "non_cached_input": non_cached_input,
        "cache_read": cache_read,
        "cache_write": cache_write,
        "final_output_tokens": output,
        "final_reasoning_tokens": reasoning,
        "final_provider_total": total,
    }


def execution_metrics(export: dict[str, Any], sanitized_export_bytes: int) -> dict[str, int | float | None]:
    info = export.get("info")
    messages = export.get("messages")
    if not isinstance(info, dict) or not isinstance(messages, list):
        raise BenchmarkError("Session export has an unexpected JSON shape")

    duration: float | None = None
    time = info.get("time")
    if isinstance(time, dict):
        created = time.get("created")
        updated = time.get("updated")
        if isinstance(created, (int, float)) and isinstance(updated, (int, float)) and updated >= created:
            duration = round((updated - created) / 1000, 3)

    tool_calls = 0
    output_chars = 0
    for message in messages:
        if not isinstance(message, dict) or not isinstance(message.get("parts"), list):
            continue
        for part in message["parts"]:
            if not isinstance(part, dict) or part.get("type") != "tool":
                continue
            tool_calls += 1
            state = part.get("state")
            if isinstance(state, dict) and isinstance(state.get("output"), str):
                output_chars += len(state["output"])

    return {
        "duration_seconds": duration,
        "tool_calls": tool_calls,
        "outer_tool_output_chars": output_chars,
        "session_export_bytes": sanitized_export_bytes,
    }


def validate_artifact(path: Path) -> dict[str, bool | int | None]:
    if not path.exists():
        return {
            "artifact_exists": False,
            "artifact_valid_json": False,
            "schema_valid": False,
            "records": None,
        }
    if not path.is_file():
        return {
            "artifact_exists": True,
            "artifact_valid_json": False,
            "schema_valid": False,
            "records": None,
        }

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {
            "artifact_exists": True,
            "artifact_valid_json": False,
            "schema_valid": False,
            "records": None,
        }

    is_array = isinstance(data, list)
    schema_valid = is_array and all(isinstance(record, dict) and set(record) == EXPECTED_RECORD_KEYS for record in data)
    return {
        "artifact_exists": True,
        "artifact_valid_json": True,
        "schema_valid": schema_valid,
        "records": len(data) if is_array else None,
    }


def slugify(mode: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", mode.strip().lower()).strip("-")
    if not slug:
        raise BenchmarkError("Mode label must contain at least one letter or number")
    return slug


def numbered_run_files(results_dir: Path, slug: str) -> list[tuple[int, str, Path]]:
    """Return numbered raw and summary files belonging exactly to one mode."""
    pattern = re.compile(rf"^{re.escape(slug)}-(\d+)(-summary)?\.json$")
    runs = []
    if not results_dir.is_dir():
        return runs
    for path in results_dir.iterdir():
        match = pattern.fullmatch(path.name)
        if match and path.is_file():
            run_number = int(match.group(1))
            kind = "summary" if match.group(2) else "export"
            runs.append((run_number, kind, path))
    return sorted(runs)


def next_run_number(results_dir: Path, slug: str) -> int:
    numbers = [run_number for run_number, _, _ in numbered_run_files(results_dir, slug)]
    return max(numbers, default=0) + 1


def analyzed_run_for_session(results_dir: Path, slug: str, session_id: str) -> str | None:
    for run_number, kind, path in numbered_run_files(results_dir, slug):
        if kind != "summary":
            continue
        try:
            summary = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise BenchmarkError(f"Historical summary is unreadable or malformed: {path}: {error}") from error
        if not isinstance(summary, dict) or not isinstance(summary.get("session_id"), str):
            raise BenchmarkError(f"Historical summary has no valid session_id: {path}")
        if summary["session_id"] == session_id:
            return f"{slug}-{run_number:03d}"
    return None


def yes_no(value: bool) -> str:
    return "yes" if value else "no"


def shown(value: Any) -> str:
    return "n/a" if value is None else str(value)


def print_report(summary: dict[str, Any]) -> None:
    print("=== MCP Benchmark ===")
    print(f"Mode: {summary['mode']}")
    print(f"Session: {summary['session_id']}")
    print()
    print("Result")
    print(f"  artifact_exists: {yes_no(summary['artifact_exists'])}")
    print(f"  valid_json: {yes_no(summary['artifact_valid_json'])}")
    print(f"  schema_valid: {yes_no(summary['schema_valid'])}")
    print(f"  records: {shown(summary['records'])}")
    print()
    print("Context")
    print(f"  final_effective_input_tokens: {summary['final_effective_input_tokens']}")
    print(f"  non_cached_input: {summary['non_cached_input']}")
    print(f"  cache_read: {summary['cache_read']}")
    print(f"  cache_write: {summary['cache_write']}")
    print(f"  final_output_tokens: {summary['final_output_tokens']}")
    print(f"  final_reasoning_tokens: {summary['final_reasoning_tokens']}")
    print(f"  final_provider_total: {shown(summary['final_provider_total'])}")
    print()
    print("Execution")
    print(f"  duration_seconds: {shown(summary['duration_seconds'])}")
    print(f"  tool_calls: {summary['tool_calls']}")
    print(f"  outer_tool_output_chars: {summary['outer_tool_output_chars']}")
    print(f"  session_export_bytes: {summary['session_export_bytes']}")


def clean(cwd: Path) -> None:
    artifact = cwd / ARTIFACT_NAME
    if not artifact.exists():
        print("Nothing to clean")
        return
    if not artifact.is_file():
        raise BenchmarkError(f"Refusing to remove non-file artifact path: {artifact}")
    artifact.unlink()
    print(f"Removed {ARTIFACT_NAME}")


def analyze(mode: str, cwd: Path, root: Path) -> None:
    selected = latest_session(cwd)
    session_id = selected["id"]

    results_dir = root / "benchmark-results"
    results_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(mode)
    existing_run = analyzed_run_for_session(results_dir, slug, session_id)
    if existing_run is not None:
        print(f"Session {session_id} already analyzed as {existing_run}.")
        return

    sanitized_export_text = run_opencode_large(["export", session_id, "--sanitize"])
    sanitized_export = parse_json(sanitized_export_text, "sanitized opencode export")
    if not isinstance(sanitized_export, dict):
        raise BenchmarkError("opencode export returned an unexpected JSON shape")

    # OpenCode replaces every non-empty tool output with a fixed redaction marker
    # under --sanitize. Read a second public CLI export only in memory so the output
    # character metric remains accurate; never save or print its contents.
    metrics_export = parse_json(run_opencode_large(["export", session_id]), "opencode export for metrics")
    if not isinstance(metrics_export, dict):
        raise BenchmarkError("opencode export returned an unexpected JSON shape")

    run_number = next_run_number(results_dir, slug)
    run_id = f"{slug}-{run_number:03d}"
    export_path = results_dir / f"{run_id}.json"
    summary_path = results_dir / f"{run_id}-summary.json"
    if export_path.exists() or summary_path.exists():
        raise BenchmarkError(f"Refusing to overwrite existing benchmark run: {run_id}")

    with export_path.open("x", encoding="utf-8") as export_file:
        export_file.write(sanitized_export_text)
    export_bytes = export_path.stat().st_size

    summary = {
        "mode": mode,
        "session_id": session_id,
        **validate_artifact(cwd / ARTIFACT_NAME),
        **final_tokens(sanitized_export.get("messages")),
        **execution_metrics(metrics_export, export_bytes),
    }

    with summary_path.open("x", encoding="utf-8") as summary_file:
        summary_file.write(json.dumps(summary, indent=2))
    print_report(summary)
    print()
    print(f"Saved benchmark run: {run_id}")


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("mode", nargs="?", help="human-readable benchmark mode label")
    group.add_argument("--clean", action="store_true", help=f"remove only {ARTIFACT_NAME} from the current directory")
    return parser.parse_args()


def main() -> int:
    args = arguments()
    cwd = Path.cwd().resolve()
    root = Path(__file__).resolve().parent
    try:
        if args.clean:
            clean(cwd)
        else:
            analyze(args.mode, cwd, root)
    except BenchmarkError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
