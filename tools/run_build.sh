#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 1 ] || [ "$1" != score ]; then
  printf '%s\n' 'This legacy route is retired. For scoring use make build-score. For drafting use make newsletter-gen.' >&2
  exit 69
fi

cd "$(git rev-parse --show-toplevel)"
mkdir -p runs
run_dir="$(mktemp -d "runs/$(date -u '+%Y%m%dT%H%M%SZ').XXXXXXXX")"
printf '%s\n' "${run_dir##*/}" > "$run_dir/.run_id"
printf 'run_start: %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" > "$run_dir/STATUS.md"
if ! bash tools/score-structural.sh "$run_dir"; then
  printf '%s\n' 'phase_2_score: structural=FAIL' >> "$run_dir/STATUS.md"
  exit 1
fi
if ! bash tools/score-heuristic.sh "$run_dir"; then
  printf '%s\n' 'phase_2_score: heuristic=FAIL' >> "$run_dir/STATUS.md"
  exit 1
fi
printf '%s\n' 'phase_2_score: structural=PASS heuristic=PASS' >> "$run_dir/STATUS.md"
printf 'Scoring reports: %s/scores\n' "$run_dir"
