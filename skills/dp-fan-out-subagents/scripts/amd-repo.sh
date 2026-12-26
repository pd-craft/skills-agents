#!/usr/bin/env bash
# amd-repo.sh: print the root of the R9700 repo (github.com/pd-craft/r9700; some checkouts are named `amd`), which
# holds the server starters and the measurements the refs cite.
# usage: amd-repo.sh [path/in/repo]    with a path: print it absolute, and fail when it does not exist.
# Order: $AMD_REPO (set but wrong: an error, no fallback); `r9700` or `amd` beside this skills-agents checkout; the same
# names one directory over (<parent>/../*/). Symlinks to this skill or script are resolved first.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
is_repo() { [ -d "$1/stack/serve/radiance" ]; }

root=""
if [ -n "${AMD_REPO:-}" ]; then
  is_repo "$AMD_REPO" || { echo "amd-repo.sh: AMD_REPO=$AMD_REPO is not the R9700 repo" >&2; exit 1; }
  root="$AMD_REPO"
else
  base="$(cd "$HERE/../../../.." && pwd)"   # scripts -> skill -> skills -> skills-agents -> its parent
  for d in "$base"/r9700 "$base"/amd "$base"/../*/r9700 "$base"/../*/amd; do
    if is_repo "$d"; then root="$d"; break; fi
  done
  [ -n "$root" ] || { echo "amd-repo.sh: no R9700 repo near $base; clone it there or set AMD_REPO" >&2; exit 1; }
fi
root="$(readlink -f "$root")"
[ $# -eq 0 ] || { [ -e "$root/$1" ] || { echo "amd-repo.sh: $1 is not in $root" >&2; exit 1; }; root="$root/$1"; }
echo "$root"
