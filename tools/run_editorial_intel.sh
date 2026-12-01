#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -eq 1 ] && [ "$1" = analyze ]; then
  cd "$(git rev-parse --show-toplevel)"
  exec bash tools/analyze-newsletters.sh runs/editorial-intelligence/phase-a
fi
printf "%s\n" "The live editorial campaign is retired. Use make editorial-analyze for offline analysis." >&2
exit 69
