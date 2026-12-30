#!/usr/bin/env bash
# check-refs.sh: find dead path references in Markdown files and gaps in docs/ INDEX.md files (skill dp-docs).
# usage:
#   check-refs.sh [--roots <dir>[:<dir>…]] [files…]   default files: Markdown changed against HEAD + untracked, not docs/tmp/
#   check-refs.sh --index [--roots <dir>[:<dir>…]]     every docs/ dir with INDEX.md: children indexed, indexed names exist
#                                                     (in the dir, its subtree, the top level or a root)
# A candidate is a code span or link target that holds `/` or ends in a known file extension; templates, command
# lines, URLs (also scheme-less `host.tld/…`), slash commands (`/x:y`), assignments (`=`), flags or suffixes
# (leading `-`) and bare extensions (`.md`) are skipped, `#anchor` and `:line[-line]` stripped. It resolves against
# the file's dir, the git top level and each root (--roots, env CHECK_REFS_ROOTS); a bare name in a code span (no `/`)
# also passes when a file of that name exists anywhere in the top level or a root. History is skipped: `## Superseded`
# and `## Log` sections, lines starting `- YYYY-MM-DD` and table rows starting `| YYYY-MM-DD` (append-only rows),
# fenced code blocks; a closed document (`doc-track.sh is-closed`) is skipped whole.
# Output: `file:line: missing <path>`, `dir: not indexed <name>`, `dir: missing <name>`, `dir: dangling symlink <name>`,
# `dir: no INDEX.md`. Exit 0 = clean, 1 = findings, 2 = usage error.
set -uo pipefail

# Bare names (no `/`) count as paths only with one of these extensions.
EXTS='md|markdown|txt|sh|bash|py|kt|kts|java|c|cc|cpp|cxx|h|hh|hpp|cs|rs|go|swift|m|mm|js|mjs|cjs|ts|tsx|jsx|json|jsonl|yaml|yml|toml|xml|html|htm|css|gradle|properties|cmake|pro|csv|tsv|log|ini|cfg|conf|lock|patch|diff|sql|png|jpg|jpeg|gif|svg|pdf|wav|ogg|mp3|flac|apk|aab|so|plist'

die() { echo "check-refs: $*" >&2; exit 2; }
TRACK="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/doc-track.sh"

# Prints `<line>\t<candidate>\t<s|l>` (span or link) for each path-like code span or link target outside history and fenced blocks.
extract() {
  awk -v exts="$EXTS" '
    function emit(c, islink,   e, seg, tld) {
      gsub(/^[ \t]+|[ \t]+$/, "", c)
      if (islink) {
        if (c ~ /^</) { e = index(c, ">"); if (!e) return; c = substr(c, 2, e - 2) }
        else sub(/[ \t].*$/, "", c)
        if (c ~ /^[A-Za-z][A-Za-z0-9+.-]*:/ || c ~ /^#/) return
        gsub(/%20/, " ", c)
      } else if (c ~ /[ \t]/) return
      if (c ~ /:\/\// || c ~ /^mailto:/) return
      sub(/#.*$/, "", c)
      sub(/:[0-9]+(-[0-9]+)?$/, "", c)
      if (c == "" || c ~ /[<>{}*$]/ || index(c, "…") || index(c, "YYYY") || index(c, "NN-")) return
      if (c == "/" || c == "." || c == ".." || c == "./" || c == "../" || c == "~" || c == "~/") return
      if (index(c, "=") || c ~ /^-/ || c ~ /^\.[^.\/]+$/ || c ~ /^\/[^\/]*:[^\/]*$/) return
      if (index(c, "/")) {
        seg = substr(c, 1, index(c, "/") - 1)
        if (seg ~ /^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z][A-Za-z]+$/) {
          tld = seg; sub(/.*\./, "", tld); if (tolower(tld) !~ ("^(" exts ")$")) return }
      }
      if (index(c, "/") || tolower(c) ~ ("\\.(" exts ")$")) print NR "\t" c "\t" (islink ? "l" : "s")
    }
    /^[ \t]*(```|~~~)/ { fence = !fence; next }
    fence { next }
    /^##?[ \t]/ { hist = ($0 ~ /^##[ \t]+(Superseded|Log)([ \t(:].*)?$/) }
    hist { next }
    /^[ \t]*- [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/ { next }
    /^\|[ \t]*[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/ { next }
    { s = $0
      while (match(s, /`[^`]+`/)) { emit(substr(s, RSTART + 1, RLENGTH - 2), 0); s = substr(s, 1, RSTART - 1) " " substr(s, RSTART + RLENGTH) }
      while (match(s, /\]\([^)]+\)/)) { emit(substr(s, RSTART + 2, RLENGTH - 3), 1); s = substr(s, RSTART + RLENGTH) }
    }' "$1"
}

# History-free text of a Markdown file (same section rules as extract).
body() {
  awk '/^##?[ \t]/ { hist = ($0 ~ /^##[ \t]+(Superseded|Log)([ \t(:].*)?$/) }
       hist { next } /^[ \t]*- [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/ { next } { print }' "$1"
}

# resolves <path> [<file dir>]: true when it exists from the file dir, the top level or a root.
resolves() {
  local p=$1 dir=${2:-} r
  # shellcheck disable=SC2088 # a literal ~ from the Markdown text
  case "$p" in
    "~/"*) [[ -e "$HOME/${p#\~/}" ]]; return ;;
    /*) [[ -e "$p" ]]; return ;;
  esac
  [[ -n "$dir" && -e "$dir/$p" ]] && return 0
  [[ -n "$top" && -e "$top/$p" ]] && return 0
  for r in "${roots[@]}"; do [[ -n "$r" && -e "$r/$p" ]] && return 0; done
  return 1
}

ignored() { [[ -n "$top" ]] && git -C "$top" check-ignore -q -- "$1" 2>/dev/null; }

findings=0
report() { printf '%s\n' "$*"; findings=$((findings + 1)); }

# Basenames of all files under the top level and the roots (git ls-files in a work tree, else find); built on first use.
declare -A names=()
names_built=0
build_names() {
  local b f
  for b in "$top" "${roots[@]}"; do
    [[ -n "$b" ]] || continue
    if git -C "$b" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      while IFS= read -r -d '' f; do names["${f##*/}"]=1; done < <(git -C "$b" ls-files -z -co --exclude-standard)
    else
      while IFS= read -r -d '' f; do names["${f##*/}"]=1; done < <(find "$b" -type f -print0)
    fi
  done
  names_built=1
}

check_file() {
  local shown=$1 path=$2 dir ln cand kind
  dir=$(dirname -- "$path")
  # A closed document is never edited: its stale paths belong in docs/INDEX.md § Superseded, not in a fix.
  "$TRACK" is-closed "$path" 2>/dev/null && return 0
  while IFS=$'\t' read -r ln cand kind; do
    resolves "$cand" "$dir" && continue
    if [[ "$kind" == s && "$cand" != */* ]]; then
      [[ $names_built -eq 1 ]] || build_names
      [[ -n "${names[$cand]:-}" ]] && continue
    fi
    report "$shown:$ln: missing $cand"
  done < <(extract "$path")
}

# named <name> <text>: true when <name> occurs in <text> with no name character (A-Z a-z 0-9 . _ -) on either side.
named() {
  N=$1 awk 'BEGIN { n = ENVIRON["N"] }
    { s = $0
      while ((i = index(s, n)) > 0) {
        pre = (i > 1) ? substr(s, i - 1, 1) : ""; post = substr(s, i + length(n), 1)
        if (pre !~ /[A-Za-z0-9._-]/ && post !~ /[A-Za-z0-9._-]/) { found = 1; exit }
        s = substr(s, i + 1) } }
    END { exit !found }' <<< "$2"
}

check_index() {
  local docs="$top/docs" d rel name text ln cand link sub only
  [[ -d "$docs" ]] || die "no docs dir: $docs"
  [[ -f "$docs/INDEX.md" ]] || report "docs: no INDEX.md"
  # Kind dirs (children of docs/) and plan dirs (children of docs/plans/) must have an INDEX.md;
  # a plan dir that holds its plan file 00-plan.md and nothing else needs none yet.
  for sub in "$docs"/*/ "$docs"/plans/*/; do
    [[ -d "$sub" && ! -L "${sub%/}" ]] || continue
    rel=${sub#"$top"/}
    [[ "$rel" == docs/tmp/* ]] && continue
    ignored "$rel" && continue
    if [[ "$rel" == docs/plans/*/ ]]; then
      only=("$sub"*)
      [[ ${#only[@]} -eq 1 && "${only[0]}" == "${sub}00-plan.md" ]] && continue
    fi
    [[ -f "$sub/INDEX.md" ]] || report "${rel%/}: no INDEX.md"
  done
  # Dangling symlinks anywhere under docs/ except tmp/ and ignored paths.
  while IFS= read -r -d '' link; do
    [[ -e "$link" ]] && continue
    rel=${link#"$top"/}
    ignored "$rel" && continue
    report "$(dirname -- "$rel"): dangling symlink $(basename -- "$link")"
  done < <(find "$docs" -path "$docs/tmp" -prune -o -type l -print0)
  while IFS= read -r -d '' d; do
    rel=${d#"$top"/}
    [[ "$rel" == "docs" ]] || ! ignored "$rel/" || continue
    [[ -f "$d/INDEX.md" ]] || continue
    text=$(body "$d/INDEX.md")
    while IFS= read -r -d '' link; do
      name=$(basename -- "$link")
      [[ "$name" == "INDEX.md" || "$name" == .* ]] && continue
      [[ -L "$link" && ! -e "$link" ]] && continue
      if [[ -d "$link" ]]; then ignored "$rel/$name/" && continue; else ignored "$rel/$name" && continue; fi
      named "$name" "$text" || report "$rel: not indexed $name"
    done < <(find "$d" -mindepth 1 -maxdepth 1 -print0)
    while IFS=$'\t' read -r ln cand _; do
      name=${cand%/}
      [[ "$name" == */* || "$name" == "~"* ]] && continue
      [[ -e "$d/$name" || -L "$d/$name" ]] && continue
      # A bare name may describe a file deeper in this dir's subtree.
      [[ -n "$(find "$d" -mindepth 2 -name "$name" -print -quit)" ]] && continue
      resolves "$cand" "" || report "$rel: missing $cand"
    done < <(extract "$d/INDEX.md")
  done < <(find "$docs" -path "$docs/tmp" -prune -o -type d -print0)
}

index_mode=0
roots=()
IFS=':' read -r -a roots <<< "${CHECK_REFS_ROOTS:-}"
files=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --roots) [[ $# -ge 2 ]] || die "--roots needs <dir>[:<dir>…]"
             IFS=':' read -r -a more <<< "$2"; roots+=("${more[@]}"); shift 2 ;;
    --index) index_mode=1; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    --) shift; files+=("$@"); break ;;
    -*) die "unknown option $1" ;;
    *) files+=("$1"); shift ;;
  esac
done
for r in "${roots[@]}"; do [[ -z "$r" || -d "$r" ]] || die "no root dir: $r"; done
top=$(git rev-parse --show-toplevel 2>/dev/null) || top=""

if [[ $index_mode -eq 1 ]]; then
  [[ ${#files[@]} -eq 0 ]] || die "--index takes no files"
  [[ -n "$top" ]] || die "--index: not inside a git work tree"
  check_index
elif [[ ${#files[@]} -gt 0 ]]; then
  for f in "${files[@]}"; do [[ -f "$f" ]] || die "no file: $f"; done
  for f in "${files[@]}"; do check_file "$f" "$f"; done
else
  [[ -n "$top" ]] || die "no files given and not inside a git work tree"
  while IFS= read -r -d '' f; do
    [[ "$f" == docs/tmp/* || ! -f "$top/$f" ]] && continue
    check_file "$f" "$top/$f"
  done < <({ git -C "$top" diff -z --name-only --diff-filter=d HEAD -- '*.md'
             git -C "$top" ls-files -z -o --exclude-standard -- '*.md'; } | sort -zu)
fi
[[ $findings -eq 0 ]] || exit 1
exit 0
