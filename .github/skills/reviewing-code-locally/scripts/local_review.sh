#!/usr/bin/env bash
set -euo pipefail
case "${1:-review}:$#" in
  review:0|review-request:1) action="${1:-review}" ;;
  *) printf '%s\n' 'Use make review or make review-request.' >&2; exit 2 ;;
esac

if [ -n "${GIT_INDEX_FILE+x}${GIT_DIR+x}${GIT_WORK_TREE+x}${GIT_COMMON_DIR+x}${GIT_NAMESPACE+x}" ]; then
  printf '%s\n' 'Review requires the checkout’s ordinary Git index and metadata. Unset Git selectors first.' >&2
  exit 2
fi

# Use the physical caller directory and its own Git metadata for both the
# committed loader and the snapshot.
root="$(pwd -P)"
git_local() {
  env -i PATH="$PATH" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL='' \
    git -C "$root" --no-replace-objects "$@"
}
if [ "$(git_local rev-parse --show-toplevel)" != "$root" ]; then
  printf '%s\n' 'Run the review command from the checkout root.' >&2
  exit 2
fi
head="$(git_local rev-parse --verify HEAD)"
source="$(git_local show "$head:tools/codex_workflow.py")"
printf '%s\n' "$source" | python3 -I -B - "$action" "$head"
