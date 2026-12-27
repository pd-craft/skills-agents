#!/usr/bin/env bash
# Sets this host up for the dp-* skills, the shared slash commands and the architecture check.
# Writes only under the user's home (and CLAUDE_CONFIG_DIR); never deletes or overwrites; a second run changes nothing.
set -eu
unset CDPATH  # with it, cd may enter another dir of the same name

# Named values
SKILLS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
SKILL_PREFIX="dp-"
COMMANDS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/commands"
# paths under commands/ of this repo that every project of the host gets; a dir entry links the whole dir, a file entry links one file
COMMAND_LINKS="consider dp/md-optimizer.md dp/md-check.md"
CHECK_SRC_REL="plugins/dp-architecture-snapshot/bin/arch-check.py"
MARKETPLACE_REL=".claude-plugin/marketplace.json"
BIN_DIR="$HOME/.local/bin"
CHECK_LINK="$BIN_DIR/arch-check.py"
OBSOLETE_SKILL_LINK="$SKILLS_DIR/dp-architecture-snapshot"

case $HOME in /*) ;; *)
  echo "error: HOME is not an absolute path: '$HOME'" >&2
  exit 1 ;;
esac
case $SKILLS_DIR in /*) ;; *)
  echo "error: CLAUDE_CONFIG_DIR is not an absolute path: '$CLAUDE_CONFIG_DIR'" >&2
  exit 1 ;;
esac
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
[ -f "$REPO/$CHECK_SRC_REL" ] || {
  echo "error: $REPO is not the common repo: it has no $CHECK_SRC_REL" >&2
  exit 1
}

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
  if [ "$2" -ef "$1" ]; then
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

# registered_dir: prints the dir that this repo's marketplace name is registered from, nothing when it is not;
# stdin is the output of 'claude plugin marketplace list --json'. Fails when that is not understood.
registered_dir() {
  python3 -I -c '
import json, sys
with open(sys.argv[1], encoding="utf-8") as f:
    name = json.load(f)["name"]
print(next((entry["installLocation"] for entry in json.load(sys.stdin) if entry["name"] == name), ""))
' "$REPO/$MARKETPLACE_REL" 2>/dev/null
}

mkdir -p "$SKILLS_DIR" "$BIN_DIR"

for dir in "$REPO/skills/$SKILL_PREFIX"*/; do
  [ -d "$dir" ] || continue
  name=$(basename "$dir")
  link_item "${dir%/}" "$SKILLS_DIR/$name" "skill $name"
done

# word split on purpose: the names hold no spaces or glob characters
# shellcheck disable=SC2086
for entry in $COMMAND_LINKS; do
  src="$REPO/commands/$entry"
  link="$COMMANDS_DIR/$entry"
  parent=${link%/*}
  if [ ! -e "$src" ]; then
    report differs "command $entry: not in the repo"
  elif [ -L "$parent" ] && [ ! "$link" -ef "$src" ]; then
    # a link through a dir that is a link would write into another dir
    report differs "command $entry: its parent $parent is a link, not touched"
  elif ! mkdir -p "$parent"; then
    report differs "command $entry: cannot create its dir $parent"
  else
    link_item "$src" "$link" "command $entry"
  fi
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
  report differs "marketplace $REPO not checked: 'claude plugin marketplace list --json' failed"
elif ! registered_from=$(printf '%s' "$listed" | registered_dir); then
  report differs "marketplace $REPO not checked: the output of 'claude plugin marketplace list --json' is not understood"
elif [ "$registered_from" -ef "$REPO" ]; then
  report ok "marketplace $REPO"
elif [ -n "$registered_from" ]; then
  # 'marketplace add' would silently point the name at this repo
  report differs "marketplace $REPO: its name is registered from $registered_from, not touched; to move it here: claude plugin marketplace add '$REPO'"
elif claude plugin marketplace add "$REPO" >/dev/null 2>&1; then
  report registered "marketplace $REPO"
else
  report differs "marketplace $REPO: 'claude plugin marketplace add' failed; run it by hand to see why"
fi

echo "summary: $ok ok, $linked linked, $registered registered, $differs differs, $skipped skipped"
[ "$differs" -eq 0 ] || exit 1
