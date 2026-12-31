#!/usr/bin/env bash
# The push uses local main, while the build uses this worktree's HEAD.
set -euo pipefail

head=$(git rev-parse --verify -q 'HEAD^{commit}' 2>/dev/null) || {
  echo "Cannot deploy because HEAD does not resolve to a commit." >&2
  exit 1
}
main=$(git rev-parse --verify -q 'refs/heads/main^{commit}' 2>/dev/null) || main=missing
if [[ "$main" != "$head" ]]; then
  printf 'Deploy stopped with local main %s and HEAD %s (try `git -C ~/Projects/docket-site merge --ff-only %s`).\n' "$main" "$head" "$head" >&2
  exit 1
fi
