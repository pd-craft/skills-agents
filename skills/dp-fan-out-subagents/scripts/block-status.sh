#!/usr/bin/env bash
# block-status.sh: the numbers the review decision of SKILL.md §5 needs, read from git, never from a worker's report.
# usage: block-status.sh <repo> [--from <commit>] [<critical glob>…]   print the open block
#        block-status.sh <repo> --mark                                 set the review marker at HEAD
# The block is the commits of <start>..HEAD on the current branch, without merges and, off main, without what main
# already has. <start> is --from, else the marker refs/reviewed/<branch> (ignored with a NOTE when it is no ancestor of
# HEAD: a rebase or a reused branch name), else where the branch left main (or master). The marker is a local ref
# outside refs/heads and refs/tags: no push sends it.
# Output:
#   RANGE <start>..<head>            short hashes; `RANGE none …` when there is no start (work on main, no marker)
#   LINES <n> (+<added> -<deleted>)  summed over the block's commits
#   DIRTY <n>                        uncommitted files in the checkout
#   CRITICAL <n>                     only with globs: changed files that match one (git `:(glob)` pathspec: `*` stops
#     <path>  <hash> <subject>       at `/`, `**` crosses it), then one line per file and commit
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: block-status.sh <repo> [--from <commit>] [<critical glob>…] | <repo> --mark" >&2; exit 2; }
repo=$1; shift
g() { git -C "$repo" "$@"; }
branch=$(g symbolic-ref --quiet --short HEAD) || { echo "no branch checked out in $repo" >&2; exit 2; }
marker="refs/reviewed/$branch"
if [ "${1:-}" = --mark ]; then
  g update-ref "$marker" HEAD
  echo "MARK $(g rev-parse --short HEAD) $marker"
  exit 0
fi
main=""
for m in main master; do
  if [ "$branch" != "$m" ] && g rev-parse --verify --quiet "refs/heads/$m" >/dev/null; then main=$m; break; fi
done
from=""
if [ "${1:-}" = --from ]; then
  from=$(g rev-parse --verify --quiet "${2:?--from needs a commit}^{commit}") || { echo "--from: no commit $2 in $repo" >&2; exit 2; }
  shift 2
fi
if [ -z "$from" ] && mark=$(g rev-parse --verify --quiet "$marker"); then
  if g merge-base --is-ancestor "$mark" HEAD; then from=$mark
  else echo "NOTE marker $marker is no ancestor of HEAD: counting from where the branch left ${main:-main}"; fi
fi
[ -n "$from" ] || [ -z "$main" ] || from=$(g merge-base HEAD "$main" || true)
dirty=$(g status --porcelain | wc -l)
if [ -z "$from" ]; then
  echo "RANGE none (on $branch with no marker: --mark before the first code task, or --from <commit>)"
  echo "DIRTY $dirty"
  exit 0
fi
echo "RANGE $(g rev-parse --short "$from")..$(g rev-parse --short HEAD)"
own=("$from..HEAD"); [ -z "$main" ] || own+=(--not "$main")
g log --no-merges --numstat --format= "${own[@]}" | awk '{a += $1; d += $2} END {printf "LINES %d (+%d -%d)\n", a + d, a, d}'
echo "DIRTY $dirty"
if [ $# -gt 0 ]; then
  specs=(); for glob in "$@"; do specs+=(":(glob)$glob"); done
  mapfile -t files < <(g log --no-merges --name-only --format= "${own[@]}" -- "${specs[@]}" | sed '/^$/d' | sort -u)
  echo "CRITICAL ${#files[@]}"
  for f in "${files[@]}"; do
    g log --no-merges --format='%h %s' "${own[@]}" -- ":(literal)$f" | while IFS= read -r commit; do echo "  $f  $commit"; done
  done
fi
