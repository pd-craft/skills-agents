#!/usr/bin/env bash
# doc-track.sh: change a plan status or append a dated line or table row without reading the file (skill dp-docs).
# usage (file args relative to the cwd; docs/plans/INDEX.md from the git top level):
#   doc-track.sh step <plan file> <id> <status>        step row `| <id> | <status> | …`
#   doc-track.sh wave <plan dir> <wave file> <status>  Status cell of the row naming that file in <plan dir>/INDEX.md
#   doc-track.sh plan <plan dir name> <status>         Status cell of the row naming `<dir>/` in docs/plans/INDEX.md
#     both: the table's header row names the Status column; the row is the one whose File or Dir cell is the name,
#     or whose first cell is it (a table numbered by wave: `wave <plan dir> <wave #>`)
#   doc-track.sh log <file> <text>                     appends `- YYYY-MM-DD HH:MM: <text>` (## Log must be the last section)
#   doc-track.sh row <file> <cell>...                  appends `| YYYY-MM-DD HH:MM | <cell> | … |` (last non-empty line must be a table row)
#   doc-track.sh open <plan file>                      prints the open step rows
#   doc-track.sh close <file>                          closes a document: line 1 `Status: YYYY-MM-DD HH:MM closed`, and
#                                                     ` · closed YYYY-MM-DD HH:MM` on its one entry in the nearest INDEX.md
#   doc-track.sh is-closed <file>                      exit 0 when closed (either mark), 1 when not
# A change applies only when exactly one row or entry matches; it prints the changed line. Exit 2 = usage, no unique
# match or a closed document (step, log, row and close refuse one; only the owner reopens it). Writes keep the file's
# mode and write through a symlink to its target.
set -euo pipefail

PLANS_INDEX_REL="docs/plans/INDEX.md"
STEP_STATUS='^(todo|wip|done \(.+\)|done fail|parked: owner|dropped: .+)$'
WAVE_STATUS='^(to plan|todo|wip|done|dropped: .+)$'
CLOSED_LINE='^Status: [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} closed$'
CLOSED_MARK=' · closed [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}'

die() { echo "doc-track: $*" >&2; exit 2; }
now() { date '+%Y-%m-%d %H:%M'; }
no_pipe() { for v in "$@"; do [[ "$v" != *"|"* ]] || die "'|' not allowed: $v"; done; }

# commit_tmp <tmp> <file>: replace the file's content with tmp's, keeping its mode and any symlink.
commit_tmp() { cat -- "$1" > "$2"; rm -f -- "$1"; }

# find_index <file>: sets idx (nearest INDEX.md above, inside the git top level) and rel (the file's path from it).
find_index() {
  local d top
  d=$(cd -- "$(dirname -- "$1")" && pwd -P); rel=$(basename -- "$1"); idx=
  top=$(git -C "$d" rev-parse --show-toplevel 2>/dev/null) || top=/
  top=$(cd -- "$top" && pwd -P)
  while [[ ! -f "$d/INDEX.md" ]]; do
    [[ "$d" != "$top" && "$d" != / ]] || return 1
    rel="$(basename -- "$d")/$rel"; d=$(dirname -- "$d")
  done
  idx="$d/INDEX.md"
}

# index_entries <idx> <rel>: prints the entry lines naming `rel` (a list item starting with it, or a table cell that
# is exactly it), outside ## Superseded, as `<line no>\t<text>`.
index_entries() {
  K="\`$2\`" awk '
    BEGIN { k = ENVIRON["K"] }
    /^##?[ \t]/ { sup = ($0 ~ /^##[ \t]+Superseded/) }
    sup { next }
    /^[ \t]*[-*][ \t]/ { s = $0; sub(/^[ \t]*[-*][ \t]+/, "", s); if (index(s, k) == 1) print NR "\t" $0; next }
    /^\|/ { n = split($0, c, "|"); for (i = 2; i <= n; i++) { x = c[i]; gsub(/^[ \t]+|[ \t]+$/, "", x)
              if (x == k) { print NR "\t" $0; next } } }
  ' "$1"
}

is_closed() {
  [[ "$(head -n1 -- "$1")" =~ $CLOSED_LINE ]] && return 0
  find_index "$1" || return 1
  [[ "$(index_entries "$idx" "$rel")" =~ $CLOSED_MARK ]]
}
not_closed() { [[ -f "$1" ]] || die "no file: $1"; ! is_closed "$1" || die "closed document, owner's OK needed: $1"; }

# set_cell <file> <match column> <key> <column to set> <value> <regex the old value must match>
set_cell() {
  local file=$1 tmp
  [[ -f "$file" ]] || die "no file: $file"
  tmp=$(mktemp "$file.XXXXXX")
  if ! M=$2 K=$3 S=$4 V=$5 O=$6 awk -F'|' -v OFS='|' '
      function trim(x) { gsub(/^[ \t]+|[ \t]+$/, "", x); return x }
      BEGIN { m = ENVIRON["M"]; k = ENVIRON["K"]; s = ENVIRON["S"]; v = ENVIRON["V"]; o = ENVIRON["O"] }
      { c = s + 1
        if (/^\|/ && trim($(m + 1)) == k && trim($c) ~ o) { n++; $c = " " v " "; line = $0 } print }
      END { if (n != 1) { print "doc-track: " n + 0 " rows match " k > "/dev/stderr"; exit 2 } print substr(line, 1, 120) > "/dev/stderr" }
    ' "$file" > "$tmp"; then rm -f "$tmp"; exit 2; fi
  commit_tmp "$tmp" "$file"
}

# set_status <index file> <name> <value> <regex the old value must match>
set_status() {
  local file=$1 tmp
  [[ -f "$file" ]] || die "no file: $file"
  tmp=$(mktemp "$file.XXXXXX")
  if ! K=$2 V=$3 O=$4 awk -F'|' -v OFS='|' '
      function cell(x) { gsub(/^[ \t`]+|[ \t`]+$/, "", x); return x }
      BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"]; o = ENVIRON["O"] }
      !/^\|/ { sc = 0; nc = 0 }
      /^\|/ && !sc { for (i = 2; i < NF; i++) { h = cell($i); if (h == "Status") sc = i; if (h == "File" || h == "Dir") nc = i }
                     print; next }
      sc && (cell($2) == k || (nc && cell($nc) == k)) && cell($sc) ~ o { n++; $sc = " " v " "; line = $0 }
      { print }
      END { if (n != 1) { print "doc-track: " n + 0 " rows match " k > "/dev/stderr"; exit 2 } print substr(line, 1, 120) > "/dev/stderr" }
    ' "$file" > "$tmp"; then rm -f "$tmp"; exit 2; fi
  commit_tmp "$tmp" "$file"
}

append_line() {
  local file=$1 line=$2
  [[ -f "$file" ]] || die "no file: $file"
  [[ -z "$(tail -c1 "$file")" ]] || printf '\n' >> "$file"
  printf '%s\n' "$line" >> "$file"
  echo "$line"
}

# Trailing blank lines would split the appended row from its table: drop them.
trim_trailing_blank() {
  local file=$1 tmp
  [[ -z "$(tail -n1 "$file" | tr -d ' \t')" ]] || return 0
  tmp=$(mktemp "$file.XXXXXX")
  awk '{ a[NR] = $0 } /[^ \t]/ { last = NR } END { for (i = 1; i <= last; i++) print a[i] }' "$file" > "$tmp"
  commit_tmp "$tmp" "$file"
}

cmd=${1:-}; shift || true
case "$cmd" in
  step)
    [[ $# -eq 3 ]] || die "step <plan file> <id> <status>"; no_pipe "$2" "$3"
    [[ "$3" =~ $STEP_STATUS ]] || die "bad step status: $3"
    not_closed "$1"
    set_cell "$1" 1 "$2" 2 "$3" "$STEP_STATUS" ;;
  wave)
    [[ $# -eq 3 ]] || die "wave <plan dir> <wave file> <status>"; no_pipe "$3"
    [[ "$3" =~ $WAVE_STATUS ]] || die "bad wave status: $3"
    set_status "${1%/}/INDEX.md" "$2" "$3" "$WAVE_STATUS" ;;
  plan)
    [[ $# -eq 2 ]] || die "plan <plan dir name> <status>"; no_pipe "$2"
    [[ "$2" =~ $WAVE_STATUS ]] || die "bad plan status: $2"
    top=$(git rev-parse --show-toplevel 2>/dev/null) || die "plan: not inside a git work tree"
    set_status "$top/$PLANS_INDEX_REL" "$(basename "$1")/" "$2" "$WAVE_STATUS" ;;
  log)
    [[ $# -eq 2 ]] || die "log <file> <text>"
    not_closed "$1"
    [[ "$(grep '^## ' "$1" | tail -1)" == "## Log" ]] || die "Log is not the last section of $1"
    append_line "$1" "- $(now): $2" ;;
  row)
    [[ $# -ge 2 ]] || die "row <file> <cell>..."
    file=$1; shift; no_pipe "$@"
    not_closed "$file"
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
  is-closed)
    [[ $# -eq 1 ]] || die "is-closed <file>"
    [[ -f "$1" ]] || die "no file: $1"
    if is_closed "$1"; then exit 0; else exit 1; fi ;;
  close)
    [[ $# -eq 1 ]] || die "close <file>"
    file=$1
    [[ ! -L "$file" ]] || die "symlink: close its target instead: $file"
    not_closed "$file"
    [[ "$file" == *.md ]] || die "only Markdown documents are closed: $file"
    [[ "$(basename -- "$file")" != INDEX.md ]] || die "an INDEX.md is a living doc, never closed"
    [[ "$(basename -- "$(cd -- "$(dirname -- "$file")" && pwd -P)")" != docs ]] || die "docs/ root holds living docs, never closed: $file"
    find_index "$file" || die "no INDEX.md above $file"
    entries=$(index_entries "$idx" "$rel")
    n=$(grep -c . <<< "$entries" || true)
    [[ $n -eq 1 ]] || die "$n entries in $idx name \`$rel\` (need 1)"
    lno=${entries%%$'\t'*}; stamp=$(now)
    itmp=$(mktemp "$idx.XXXXXX"); ftmp=$(mktemp "$file.XXXXXX")
    trap 'rm -f -- "$itmp" "$ftmp"' EXIT
    L=$lno ST=" · closed $stamp" awk '
      BEGIN { l = ENVIRON["L"] + 0; st = ENVIRON["ST"] }
      NR == l { o = $0; if ($0 ~ /\|[ \t]*$/) sub(/[ \t]*\|[ \t]*$/, st " |"); else sub(/[ \t]*$/, st)
                if ($0 == o) { print "doc-track: entry line unchanged" > "/dev/stderr"; exit 2 }
                print substr($0, 1, 120) > "/dev/stderr" }
      { print }' "$idx" > "$itmp" || exit 2
    { printf 'Status: %s closed\n\n' "$stamp"; cat -- "$file"; } > "$ftmp"
    commit_tmp "$itmp" "$idx"; commit_tmp "$ftmp" "$file"
    echo "Status: $stamp closed" ;;
  *) die "unknown command '$cmd' (step, wave, plan, log, row, open, is-closed, close)" ;;
esac
