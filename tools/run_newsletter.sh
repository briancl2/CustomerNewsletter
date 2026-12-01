#!/usr/bin/env bash
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
cd "$root"
exec python3 -I -B tools/codex_workflow.py generate "$@"
