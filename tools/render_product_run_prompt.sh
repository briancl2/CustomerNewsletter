#!/usr/bin/env bash
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
cd "$root"
if [ "$#" -eq 3 ] && { [ "$3" = production ] || [ "$3" = benchmark ]; }; then
  exec python3 -I -B tools/codex_workflow.py historical-request "$@"
fi
exec python3 -I -B tools/codex_workflow.py generation-request "$@"
