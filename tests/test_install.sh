#!/usr/bin/env bash
# Runs install.sh against temp homes with a stub claude; the real home is never used.
# Usage: bash tests/test_install.sh
set -eu

unset CDPATH CLAUDE_CONFIG_DIR
REPO=$(cd -P "$(dirname "$0")/.." && pwd)
SCRIPTS_SRC="$REPO/skills/dp-arch/scripts"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
HOME=$TMP/home  # the test's own HOME is a temp dir too: no run may reach the real one

fail() { echo "FAIL: $*" >&2; exit 1; }

check() {  # check <what> <command...>: prints ok, or fails with the output of the last run
  local what=$1
  shift
  if "$@"; then
    echo "ok: $what"
  else
    printf '%s\n' "${OUT:-}" >&2
    fail "$what"
  fi
}

# PATH of the runs: only the tools install.sh and the stub call, so a claude of this host is never found.
TOOLS_DIR="$TMP/tools"
mkdir -p "$TOOLS_DIR"
for tool in bash python3 cat dirname basename readlink mkdir ln; do
  ln -s "$(command -v "$tool")" "$TOOLS_DIR/$tool"
done

# Stub of the claude CLI. Its state dir holds log (the calls), list.json (the installed plugins, in the shape that
# Claude Code 2.1.355 prints) and, when the call has to fail, fail-list.
STUB_DIR="$TMP/stub"
mkdir -p "$STUB_DIR"
cat >"$STUB_DIR/claude" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$CLAUDE_STUB_STATE/log"
[ "$*" = "plugin list --json" ] || exit 2
[ ! -e "$CLAUDE_STUB_STATE/fail-list" ] || exit 1
cat "$CLAUDE_STUB_STATE/list.json"
STUB
chmod +x "$STUB_DIR/claude"

new_home() {  # new_home <name>: prints an empty home dir with a space in its path; its stub state is <home>.stub
  local home="$TMP/home $1"
  mkdir -p "$home" "$home.stub"
  : >"$home.stub/log"
  printf '[]\n' >"$home.stub/list.json"
  printf '%s' "$home"
}

run_install() {  # run_install <home> <PATH before the tools> [<VAR=value>...]: runs $INSTALL, sets OUT and RC
  local home=$1 path=$2
  shift 2
  case $home in "$TMP"/*) ;; *) fail "run HOME is not in the temp dir: $home" ;; esac
  RC=0
  OUT=$(env -i HOME="$home" PATH="$path:$TOOLS_DIR" CLAUDE_STUB_STATE="$home.stub" "$@" \
    "$TOOLS_DIR/bash" "$INSTALL" 2>&1) || RC=$?
}
INSTALL="$REPO/install.sh"

with_stub() { printf '%s' "$STUB_DIR:$1/.local/bin"; }  # with_stub <home>

has_line() {  # has_line <regex>: a line of the last run's output matches
  printf '%s\n' "$OUT" | grep -q -e "$1"
}

only_ok_lines() {  # the last run printed nothing but ok lines and the summary
  [ -z "$(printf '%s\n' "$OUT" | grep -v -e '^ok: ' -e '^summary: ')" ]
}

snapshot() { find "$1" -exec ls -ldi {} + | sort; }  # every entry with inode, time and link target

only_listed() {  # only_listed <home> <number of runs>: claude was called once per run, to list the plugins, never to change them
  [ "$(cat "$1.stub/log")" = "$(for _ in $(seq "$2"); do echo "plugin list --json"; done)" ]
}

fresh_linked() {  # fresh_linked: the links a fresh home gets: every dp-* skill, the 2 scripts, the 3 command links
  local n=2 dir
  for dir in "$REPO"/skills/dp-*/; do n=$((n + 1)); done
  echo $((n + 3))
}

check_links() {  # check_links <home> <label> [<claude config dir>]: every dp-* skill, the command links and the 2 scripts
  local home=$1 label=$2 config=${3:-$1/.claude} dir name entry
  for dir in "$REPO"/skills/dp-*/; do
    [ -f "$dir/SKILL.md" ] || continue
    name=$(basename "$dir")
    check "$label skill $name is an absolute link to the repo" [ "$(readlink "$config/skills/$name")" = "${dir%/}" ]
  done
  for entry in consider dp/md-optimizer.md dp/md-check.md; do
    check "$label command $entry is an absolute link to the repo" [ "$(readlink "$config/commands/$entry")" = "$REPO/commands/$entry" ]
  done
  for name in arch-check.py arch-review.py; do
    check "$label $name is an absolute link to the scripts of dp-arch" [ "$(readlink "$home/.local/bin/$name")" = "$SCRIPTS_SRC/$name" ]
  done
}

echo "--- (a) first run on a fresh home"
HOME_A=$(new_home a)
run_install "$HOME_A" "$(with_stub "$HOME_A")"
check "(a) first run exits 0" [ "$RC" -eq 0 ]
check_links "$HOME_A" "(a)"
check "(a) the summary counts the links as linked" has_line "^summary: 0 ok, $(fresh_linked) linked, 0 differs, 0 skipped\$"
check "(a) dp-arch is among the linked skills" has_line '^linked: skill dp-arch -> '
check "(a) claude is asked for its plugins and for nothing else" only_listed "$HOME_A" 1

echo "--- (b) the linked scripts run"
for name in arch-check.py arch-review.py; do
  check "(b) $name --help exits 0" \
    sh -c 'PYTHONDONTWRITEBYTECODE=1 "$1" --help >/dev/null' sh "$HOME_A/.local/bin/$name"
done

echo "--- (c) second run"
before=$(snapshot "$HOME_A")
run_install "$HOME_A" "$(with_stub "$HOME_A")"
check "(c) second run exits 0" [ "$RC" -eq 0 ]
check "(c) every line is ok" only_ok_lines
for entry in consider dp/md-optimizer.md dp/md-check.md; do
  check "(c) command $entry is ok" has_line "^ok: command $entry\$"
done
check "(c) second run changes no file" [ "$before" = "$(snapshot "$HOME_A")" ]
check "(c) claude is asked the same again" only_listed "$HOME_A" 2

echo "--- (d) the user's own files and links in the way"
HOME_D=$(new_home d)
mkdir -p "$HOME_D/.claude/skills/dp-docs" "$HOME_D/.local/bin"
printf 'mine\n' >"$HOME_D/.claude/skills/dp-digest"
ln -s /nowhere "$HOME_D/.local/bin/arch-check.py"
run_install "$HOME_D" "$(with_stub "$HOME_D")"
check "(d) run exits 1" [ "$RC" -eq 1 ]
check "(d) a file is reported as differs" has_line '^differs: skill dp-digest'
check "(d) the file keeps its content" [ "$(cat "$HOME_D/.claude/skills/dp-digest")" = mine ]
check "(d) a dir is reported as differs" has_line '^differs: skill dp-docs'
check "(d) nothing is created in the dir" [ -z "$(ls -A "$HOME_D/.claude/skills/dp-docs")" ]
check "(d) a broken link is reported as differs" has_line '^differs: script arch-check.py'
check "(d) the broken link still points where it did" [ "$(readlink "$HOME_D/.local/bin/arch-check.py")" = /nowhere ]

echo "--- (e) no claude on PATH"
HOME_E=$(new_home e)
run_install "$HOME_E" "$HOME_E/.local/bin"
check "(e) exits 0" [ "$RC" -eq 0 ]
check "(e) says that the old plugin was not looked for" has_line '^skipped: old plugin .* not on PATH'
check_links "$HOME_E" "(e)"

echo "--- (f) what an install of the replaced plugin dp-architecture-snapshot left"
HOME_F=$(new_home f)
mkdir -p "$HOME_F/.claude/skills" "$HOME_F/.local/bin" "$TMP/old-skill"
ln -s "$TMP/old-skill" "$HOME_F/.claude/skills/dp-architecture-snapshot"
cat >"$HOME_F.stub/list.json" <<'LIST'
[
  {"id": "other@some-marketplace", "version": "1.0.0", "scope": "user", "enabled": true, "installPath": "/other"},
  {"id": "dp-architecture-snapshot@dp-skills", "version": "02a2f08ee0b4", "scope": "user", "enabled": true, "installPath": "/old"},
  {"id": "dp-architecture-snapshot@dp-skills", "version": "02a2f08ee0b4", "scope": "project", "enabled": true, "installPath": "/old", "projectPath": "/my project"}
]
LIST
run_install "$HOME_F" "$(with_stub "$HOME_F")"
check "(f) exits 0: what is obsolete is not a difference" [ "$RC" -eq 0 ]
check "(f) the obsolete skill link is reported" has_line '^skipped: .*/skills/dp-architecture-snapshot: obsolete'
check "(f) the obsolete skill link still points where it did" \
  [ "$(readlink "$HOME_F/.claude/skills/dp-architecture-snapshot")" = "$TMP/old-skill" ]
check "(f) the plugin is reported with the command that removes it" \
  has_line '^skipped: plugin dp-architecture-snapshot@dp-skills: obsolete.*: claude plugin uninstall dp-architecture-snapshot@dp-skills --scope user$'
check "(f) its install in a project is reported with the project" has_line 'uninstall .* --scope project (in /my project)$'
check "(f) no other plugin is reported" [ "$(printf '%s\n' "$OUT" | grep -c '^skipped: plugin ')" -eq 2 ]
check "(f) the plugin is not removed" only_listed "$HOME_F" 1

echo "--- (g) a script link into the old plugin"
HOME_G=$(new_home g)
mkdir -p "$HOME_G/.local/bin"
OLD_CHECK="$TMP/gone/dp-architecture-snapshot/bin/arch-check.py"
ln -s "$OLD_CHECK" "$HOME_G/.local/bin/arch-check.py"
run_install "$HOME_G" "$(with_stub "$HOME_G")"
check "(g) run exits 1: the new link is not made" [ "$RC" -eq 1 ]
check "(g) the link is reported for removal" has_line '^differs: script arch-check.py: obsolete link to .*remove it by hand'
check "(g) the link still points where it did" [ "$(readlink "$HOME_G/.local/bin/arch-check.py")" = "$OLD_CHECK" ]
check "(g) the other script is linked" [ "$(readlink "$HOME_G/.local/bin/arch-review.py")" = "$SCRIPTS_SRC/arch-review.py" ]

echo "--- (h) claude fails or answers something else"
HOME_H=$(new_home h)
: >"$HOME_H.stub/fail-list"
run_install "$HOME_H" "$(with_stub "$HOME_H")"
check "(h) a failed list exits 0" [ "$RC" -eq 0 ]
check "(h) a failed list is reported" has_line '^skipped: old plugin .*list.* failed'
rm "$HOME_H.stub/fail-list"
printf 'no JSON\n' >"$HOME_H.stub/list.json"
run_install "$HOME_H" "$(with_stub "$HOME_H")"
check "(h) an unreadable list exits 0" [ "$RC" -eq 0 ]
check "(h) an unreadable list is reported" has_line '^skipped: old plugin .*list.* not understood'

echo "--- (i) through a relative symlink, from another dir, with CLAUDE_CONFIG_DIR and CDPATH"
HOME_I=$(new_home i)
mkdir -p "$HOME_I/tools" "$HOME_I/trap/tools"
ln -s "$REPO/install.sh" "$HOME_I/tools/real.sh"
ln -s real.sh "$HOME_I/tools/setup.sh"
cd "$HOME_I"
INSTALL=tools/setup.sh
run_install "$HOME_I" "$(with_stub "$HOME_I")" "CLAUDE_CONFIG_DIR=$HOME_I/my config" "CDPATH=$HOME_I/trap"
check "(i) exits 0" [ "$RC" -eq 0 ]
check_links "$HOME_I" "(i)" "$HOME_I/my config"
check "(i) nothing in the default config dir" [ ! -e "$HOME_I/.claude" ]

echo "--- (j) a start that cannot work writes nothing"
HOME_J=$(new_home j)
mkdir "$HOME_J/cwd"
cd "$HOME_J/cwd"
before=$(snapshot "$HOME_J")
INSTALL="$REPO/install.sh"
run_install "$HOME_J" "$(with_stub "$HOME_J")" CLAUDE_CONFIG_DIR=relative
check "(j) a relative CLAUDE_CONFIG_DIR exits 1" [ "$RC" -eq 1 ]
run_install "$HOME_J" "$(with_stub "$HOME_J")" HOME=
check "(j) an empty HOME exits 1" [ "$RC" -eq 1 ]
check "(j) and is named as the reason" has_line '^error: .*HOME'
cp "$REPO/install.sh" "$TMP/copy.sh"
INSTALL="$TMP/copy.sh"
run_install "$HOME_J" "$(with_stub "$HOME_J")"
check "(j) a copy outside the repo exits 1" [ "$RC" -eq 1 ]
check "(j) nothing was written" [ "$before" = "$(snapshot "$HOME_J")" ]
check "(j) claude was never called" [ ! -s "$HOME_J.stub/log" ]

echo "--- (k) a regular file in the way of a command link"
INSTALL="$REPO/install.sh"
HOME_K=$(new_home k)
mkdir -p "$HOME_K/.claude/commands"
printf 'mine\n' >"$HOME_K/.claude/commands/consider"
run_install "$HOME_K" "$(with_stub "$HOME_K")"
check "(k) run exits 1" [ "$RC" -eq 1 ]
check "(k) the file is reported as differs" has_line '^differs: command consider: a real file'
check "(k) the file keeps its content" [ "$(cat "$HOME_K/.claude/commands/consider")" = mine ]
check "(k) the other command links are still made" has_line '^linked: command dp/md-check.md'

echo "--- (l) the dp dir of the commands is a link to another dir"
HOME_L=$(new_home l)
mkdir -p "$HOME_L/.claude/commands" "$TMP/other-dp"
ln -s "$TMP/other-dp" "$HOME_L/.claude/commands/dp"
run_install "$HOME_L" "$(with_stub "$HOME_L")"
check "(l) run exits 1" [ "$RC" -eq 1 ]
check "(l) md-optimizer is reported as differs, its parent being a link" has_line '^differs: command dp/md-optimizer.md: .*is a link'
check "(l) md-check is reported the same way" has_line '^differs: command dp/md-check.md: .*is a link'
check "(l) nothing is created in the other dir" [ -z "$(ls -A "$TMP/other-dp")" ]
check "(l) the dp link still points where it did" [ "$(readlink "$HOME_L/.claude/commands/dp")" = "$TMP/other-dp" ]
check "(l) consider is still linked" [ "$(readlink "$HOME_L/.claude/commands/consider")" = "$REPO/commands/consider" ]

echo "--- (m) a dp-* dir without SKILL.md, left behind by a removed skill, is not linked"
REPO_M="$TMP/repo m"
mkdir -p "$REPO_M/skills/dp-real" "$REPO_M/skills/dp-gone/scripts/__pycache__" "$REPO_M/skills/dp-arch/scripts" "$REPO_M/commands/consider" "$REPO_M/commands/dp"
cp "$REPO/install.sh" "$REPO_M/install.sh"
printf -- '---\nname: dp-real\n---\n' >"$REPO_M/skills/dp-real/SKILL.md"
printf -- '---\nname: dp-arch\n---\n' >"$REPO_M/skills/dp-arch/SKILL.md"
: >"$REPO_M/skills/dp-gone/scripts/__pycache__/old.pyc"
: >"$REPO_M/skills/dp-arch/scripts/arch-check.py"
: >"$REPO_M/skills/dp-arch/scripts/arch-review.py"
: >"$REPO_M/commands/dp/md-optimizer.md"
: >"$REPO_M/commands/dp/md-check.md"
HOME_M=$(new_home m)
INSTALL="$REPO_M/install.sh"
run_install "$HOME_M" "$(with_stub "$HOME_M")"
INSTALL="$REPO/install.sh"
check "(m) run exits 0" [ "$RC" -eq 0 ]
check "(m) the skill with its file is linked" [ "$(readlink "$HOME_M/.claude/skills/dp-real")" = "$REPO_M/skills/dp-real" ]
check "(m) the dir without SKILL.md is reported as skipped" has_line '^skipped: skill dp-gone: no SKILL.md'
check "(m) and gets no link" [ ! -L "$HOME_M/.claude/skills/dp-gone" ]

echo "all install checks passed"
