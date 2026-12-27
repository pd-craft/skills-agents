#!/usr/bin/env bash
# Sets this host up for the dp-* skills and the architecture check. Writes only under
# the user's home (and CLAUDE_CONFIG_DIR); never deletes or overwrites; a second run changes nothing.
set -eu

# Named values
SKILLS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
SKILL_PREFIX="dp-"
CHECK_SRC_REL="plugins/dp-architecture-snapshot/bin/arch-check.py"
BIN_DIR="$HOME/.local/bin"
CHECK_LINK="$BIN_DIR/arch-check.py"
OBSOLETE_SKILL_LINK="$SKILLS_DIR/dp-architecture-snapshot"

command -v python3 >/dev/null 2>&1 || {
  echo "error: python3 is required" >&2
  exit 1
}

# The repo is the dir of this script, also when the script is run through a symlink.
src=$0
while [ -L "$src" ]; do
  dir=$(cd -P "$(dirname "$src")" && pwd)
  src=$(readlink "$src")
  case $src in
    /*) ;;
    *) src=$dir/$src ;;
  esac
done
REPO=$(cd -P "$(dirname "$src")" && pwd)

ok=0 linked=0 registered=0 differs=0 skipped=0

report() {  # report <status> <text>
  printf '%s: %s\n' "$1" "$2"
  case $1 in
    ok) ok=$((ok + 1)) ;;
    linked) linked=$((linked + 1)) ;;
    registered) registered=$((registered + 1)) ;;
    differs) differs=$((differs + 1)) ;;
    skipped) skipped=$((skipped + 1)) ;;
  esac
}

# link_item <target> <link> <label>: creates the link, or reports what is there; removes nothing
link_item() {
  if [ -L "$2" ] && [ "$2" -ef "$1" ]; then
    report ok "$3"
  elif [ -L "$2" ]; then
    report differs "$3: link to $(readlink "$2"), not touched"
  elif [ -e "$2" ]; then
    report differs "$3: a real file or dir is in the way, not touched"
  elif ln -s "$1" "$2"; then
    report linked "$3 -> $1"
  else
    report differs "$3: cannot create the link"
  fi
}

# repo_listed: exit 0 when the marketplace list on stdin holds this repo as an installLocation
repo_listed() {
  python3 -c '
import json, os, sys
try:
    entries = json.load(sys.stdin)
except ValueError:
    sys.exit(1)
repo = os.path.realpath(sys.argv[1])
found = any(isinstance(e, dict) and e.get("installLocation")
            and os.path.realpath(e["installLocation"]) == repo for e in entries)
sys.exit(0 if found else 1)
' "$REPO"
}

mkdir -p "$SKILLS_DIR" "$BIN_DIR"

for dir in "$REPO/skills/$SKILL_PREFIX"*/; do
  [ -d "$dir" ] || continue
  name=$(basename "$dir")
  link_item "${dir%/}" "$SKILLS_DIR/$name" "skill $name"
done

link_item "$REPO/$CHECK_SRC_REL" "$CHECK_LINK" "script ${CHECK_LINK##*/}"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "warn: $BIN_DIR is not on PATH; the bare name arch-check.py needs it" ;;
esac

if [ -e "$OBSOLETE_SKILL_LINK" ] || [ -L "$OBSOLETE_SKILL_LINK" ]; then
  report skipped "$OBSOLETE_SKILL_LINK: obsolete, left from before the plugin; remove it by hand once no project calls the check through it"
fi

if ! command -v claude >/dev/null 2>&1; then
  report skipped "marketplace $REPO not registered: claude is not on PATH"
elif ! listed=$(claude plugin marketplace list --json 2>/dev/null); then
  report skipped "marketplace $REPO not checked: 'claude plugin marketplace list' failed"
elif printf '%s' "$listed" | repo_listed; then
  report ok "marketplace $REPO"
elif claude plugin marketplace add "$REPO" >/dev/null 2>&1; then
  report registered "marketplace $REPO"
else
  report differs "marketplace $REPO: 'claude plugin marketplace add' failed; run it by hand to see why"
fi

echo "summary: $ok ok, $linked linked, $registered registered, $differs differs, $skipped skipped"
[ "$differs" -eq 0 ] || exit 1
