#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

printf '=== MCP Benchmark ===\n'
printf 'Mode: Classical MCP\n'
printf 'Cleaning previous artifact...\n'
python3 ../benchmark-session.py --clean

GITHUB_TOKEN="$(gh auth token)"
if [[ -z "$GITHUB_TOKEN" ]]; then
  printf 'GitHub authentication returned an empty token.\n' >&2
  exit 1
fi
export GITHUB_TOKEN
export OPENCODE_EXPERIMENTAL_CODE_MODE=false

printf 'Starting OpenCode...\n'
exec opencode
