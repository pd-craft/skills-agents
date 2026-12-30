#!/usr/bin/env bash
# Sets this host up for the dp-* skills, the shared slash commands and the two architecture scripts of dp-arch.
# Writes only under the user's home (and CLAUDE_CONFIG_DIR); never deletes or overwrites; a second run changes nothing.
set -eu
unset CDPATH  # with it, cd may enter another dir of the same name

# Named values
SKILLS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
SKILL_PREFIX="dp-"
COMMANDS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/commands"
# paths under commands/ of this repo that every project of the host gets; a dir entry links the whole dir, a file entry links one file
COMMAND_LINKS="consider dp/md-optimizer.md dp/md-check.md"
SCRIPTS_REL="skills/dp-arch/scripts"
SCRIPT_LINKS="arch-check.py arch-review.py"
BIN_DIR="$HOME/.local/bin"
# the plugin that dp-arch replaces; what an older install left of it is reported for removal by hand
OBSOLETE_NAME="dp-architecture-snapshot"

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
[ -d "$REPO/$SCRIPTS_REL" ] || {
  echo "error: $REPO is not the common repo: it has no $SCRIPTS_REL" >&2
  exit 1
}

ok=0 linked=0 differs=0 skipped=0

report() {  # report <status> <text>
  printf '%s: %s\n' "$1" "$2"
  case $1 in
    ok) ok=$((ok + 1)) ;;
    linked) linked=$((linked + 1)) ;;
    differs) differs=$((differs + 1)) ;;
    skipped) skipped=$((skipped + 1)) ;;
  esac
}

# link_item <target> <link> <label>: creates the link, or reports what is there; removes nothing
link_item() {
  if [ "$2" -ef "$1" ]; then
    report ok "$3"
  elif [ -L "$2" ]; then
    case $(readlink "$2") in
      */$OBSOLETE_NAME/*) report differs "$3: obsolete link to $(readlink "$2"); remove it by hand and run this script again" ;;
      *) report differs "$3: link to $(readlink "$2"), not touched" ;;
    esac
  elif [ -e "$2" ]; then
    report differs "$3: a real file or dir is in the way, not touched"
  elif ln -s "$1" "$2"; then
    report linked "$3 -> $1"
  else
    report differs "$3: cannot create the link"
  fi
}

# obsolete_plugins: prints "<plugin id> <scope> <project dir, when the scope has one>" for each install of the replaced plugin;
# stdin is the output of 'claude plugin list --json'. Fails when that is not understood.
obsolete_plugins() {
  python3 -I -c '
import json, sys
for entry in json.load(sys.stdin):
    if entry["id"].split("@")[0] == sys.argv[1]:
        print(entry["id"], entry["scope"], entry.get("projectPath", ""))
' "$OBSOLETE_NAME" 2>/dev/null
}

mkdir -p "$SKILLS_DIR" "$BIN_DIR"

for dir in "$REPO/skills/$SKILL_PREFIX"*/; do
  [ -d "$dir" ] || continue
  name=$(basename "$dir")
  # a dir without its SKILL.md is what a removed skill left behind (a cache dir): no skill to link
  [ -f "$dir/SKILL.md" ] || { report skipped "skill $name: no SKILL.md in ${dir%/}"; continue; }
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

for name in $SCRIPT_LINKS; do
  link_item "$REPO/$SCRIPTS_REL/$name" "$BIN_DIR/$name" "script $name"
done

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "warn: $BIN_DIR is not on PATH; the bare names $SCRIPT_LINKS need it" ;;
esac

old_skill="$SKILLS_DIR/$OBSOLETE_NAME"
if [ -e "$old_skill" ] || [ -L "$old_skill" ]; then
  report skipped "$old_skill: obsolete, replaced by dp-arch; remove it by hand once no project calls the check through it"
fi

if ! command -v claude >/dev/null 2>&1; then
  report skipped "old plugin $OBSOLETE_NAME not looked for: claude is not on PATH"
elif ! listed=$(claude plugin list --json 2>/dev/null) || ! found=$(printf '%s' "$listed" | obsolete_plugins); then
  report skipped "old plugin $OBSOLETE_NAME not looked for: 'claude plugin list --json' failed or is not understood"
elif [ -n "$found" ]; then
  while read -r id scope project; do
    report skipped "plugin $id: obsolete, replaced by dp-arch; remove it by hand: claude plugin uninstall $id --scope $scope${project:+ (in $project)}"
  done <<EOF
$found
EOF
fi

echo "summary: $ok ok, $linked linked, $differs differs, $skipped skipped"
[ "$differs" -eq 0 ] || exit 1
