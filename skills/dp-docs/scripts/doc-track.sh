#!/usr/bin/env bash
# doc-track.sh: change a plan status or append a dated line or table row without reading the file (skill dp-docs).
# usage (file args relative to the cwd; docs/plans/INDEX.md from the git top level):
#   doc-track.sh step <plan file> <id> <status>        step row `| <id> | <status> | …`
#   doc-track.sh wave <plan dir> <wave #> <status>     last cell of the row `| <#> | …` in <plan dir>/INDEX.md
#   doc-track.sh plan <plan dir name> <status>         Status cell (3rd) of `| `<dir>/` | …` in docs/plans/INDEX.md
#   doc-track.sh log <file> <text>                     appends `- YYYY-MM-DD HH:MM: <text>` (## Log must be the last section)
#   doc-track.sh row <file> <cell>...                  appends `| YYYY-MM-DD HH:MM | <cell> | … |` (last non-empty line must be a table row)
#   doc-track.sh open <plan file>                      prints the open step rows
# A change applies only when exactly one row matches; it prints the changed line. Exit 2 = usage or no unique match.
set -euo pipefail

PLANS_INDEX_REL="docs/plans/INDEX.md"
STEP_STATUS='^(todo|wip|done \(.+\)|done fail|parked: owner|dropped: .+)$'
WAVE_STATUS='^(to plan|todo|wip|done|dropped: .+)$'

die() { echo "doc-track: $*" >&2; exit 2; }
now() { date '+%Y-%m-%d %H:%M'; }
no_pipe() { for v in "$@"; do [[ "$v" != *"|"* ]] || die "'|' not allowed: $v"; done; }

# set_cell <file> <match column> <key> <column to set, 0 = last> <value> <regex the old value must match>
set_cell() {
  local file=$1 mcol=$2 key=$3 scol=$4 value=$5 old=$6 tmp
  [[ -f "$file" ]] || die "no file: $file"
  tmp=$(mktemp "$file.XXXXXX")
  if ! awk -F'|' -v OFS='|' -v m="$mcol" -v k="$key" -v s="$scol" -v v="$value" -v o="$old" '
      function trim(x) { gsub(/^[ \t]+|[ \t]+$/, "", x); return x }
      { c = (s == 0) ? NF - 1 : s + 1
        if (/^\|/ && trim($(m + 1)) == k && trim($c) ~ o) { n++; $c = " " v " "; line = $0 } print }
      END { if (n != 1) { print "doc-track: " n + 0 " rows match " k > "/dev/stderr"; exit 2 } print substr(line, 1, 120) > "/dev/stderr" }
    ' "$file" > "$tmp"; then rm -f "$tmp"; exit 2; fi
  mv "$tmp" "$file"
}

append_line() {
  local file=$1 line=$2
  [[ -f "$file" ]] || die "no file: $file"
  [[ -z "$(tail -c1 "$file")" ]] || printf '\n' >> "$file"
  printf '%s\n' "$line" >> "$file"
  echo "$line"
}

# Trailing blank lines would split the appended row from its table: drop them (atomic rewrite).
trim_trailing_blank() {
  local file=$1 tmp
  [[ -z "$(tail -n1 "$file" | tr -d ' \t')" ]] || return 0
  tmp=$(mktemp "$file.XXXXXX")
  awk '{ a[NR] = $0 } /[^ \t]/ { last = NR } END { for (i = 1; i <= last; i++) print a[i] }' "$file" > "$tmp"
  mv "$tmp" "$file"
}

cmd=${1:-}; shift || true
case "$cmd" in
  step)
    [[ $# -eq 3 ]] || die "step <plan file> <id> <status>"; no_pipe "$2" "$3"
    [[ "$3" =~ $STEP_STATUS ]] || die "bad step status: $3"
    set_cell "$1" 1 "$2" 2 "$3" "$STEP_STATUS" ;;
  wave)
    [[ $# -eq 3 ]] || die "wave <plan dir> <wave #> <status>"; no_pipe "$3"
    [[ "$3" =~ $WAVE_STATUS ]] || die "bad wave status: $3"
    set_cell "${1%/}/INDEX.md" 1 "$2" 0 "$3" "$WAVE_STATUS" ;;
  plan)
    [[ $# -eq 2 ]] || die "plan <plan dir name> <status>"; no_pipe "$2"
    [[ "$2" =~ $WAVE_STATUS ]] || die "bad plan status: $2"
    top=$(git rev-parse --show-toplevel 2>/dev/null) || die "plan: not inside a git work tree"
    set_cell "$top/$PLANS_INDEX_REL" 1 "\`$(basename "$1")/\`" 3 "$2" "$WAVE_STATUS" ;;
  log)
    [[ $# -eq 2 ]] || die "log <file> <text>"
    [[ -f "$1" ]] || die "no file: $1"
    [[ "$(grep '^## ' "$1" | tail -1)" == "## Log" ]] || die "Log is not the last section of $1"
    append_line "$1" "- $(now): $2" ;;
  row)
    [[ $# -ge 2 ]] || die "row <file> <cell>..."
    file=$1; shift; no_pipe "$@"
    [[ -f "$file" ]] || die "no file: $file"
    lastrow=$(grep -v '^[[:space:]]*$' "$file" | tail -n1 || true)
    [[ "$lastrow" == "|"* ]] || die "last non-empty line of $file is not a table row"
    cols=$(awk -F'|' '{ print NF - 2 }' <<< "$lastrow")
    [[ $(( $# + 1 )) -eq $cols ]] || die "table has $cols columns, got $(( $# + 1 )) (date + $# cells)"
    line="| $(now) |"; for c in "$@"; do line+=" $c |"; done
    trim_trailing_blank "$file"
    append_line "$file" "$line" ;;
  open)
    [[ $# -eq 1 ]] || die "open <plan file>"
    grep -nE '^\| [^|]+ \| (todo|wip|parked|done fail)' "$1" | cut -c1-120 || true ;;
  *) die "unknown command '$cmd' (step, wave, plan, log, row, open)" ;;
esac
