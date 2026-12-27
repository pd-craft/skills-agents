#!/usr/bin/env bash
# Runs install.sh against temp homes with a stub claude; the real home is never used.
# Usage: bash tests/test_install.sh
set -eu

REPO=$(cd -P "$(dirname "$0")/.." && pwd)
BASH_BIN=$(command -v bash)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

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

# The test's own HOME is a temp dir too: no run may reach the real one.
REAL_HOME=$HOME
HOME=$TMP/home
case $HOME in "$TMP"/*) ;; *) fail "HOME is not in the temp dir" ;; esac
[ "$HOME" != "$REAL_HOME" ] || fail "HOME is the real home"
unset CLAUDE_CONFIG_DIR

# PATH of the runs: the real one without the dirs that hold a claude.
strip_claude_dirs() {
  local out="" dir
  local IFS=:
  for dir in $PATH; do
    if [ -n "$dir" ] && [ -x "$dir/claude" ]; then
      continue
    fi
    out="${out:+$out:}$dir"
  done
  printf '%s' "$out"
}
PATH_BASE=$(strip_claude_dirs)

STUB_DIR="$TMP/stub"
mkdir -p "$STUB_DIR"
cat >"$STUB_DIR/claude" <<'STUB'
#!/usr/bin/env bash
# Stub of the claude CLI: logs its arguments; answers the marketplace list from $CLAUDE_STUB_LIST.
printf '%s\n' "$*" >>"$CLAUDE_STUB_LOG"
case "$*" in
  "plugin marketplace list --json") cat "$CLAUDE_STUB_LIST" ;;
  "plugin marketplace add "*) ;;
  *) exit 2 ;;
esac
STUB
chmod +x "$STUB_DIR/claude"

new_home() {  # new_home <name>: prints an empty home dir in the temp dir
  local home="$TMP/home-$1"
  mkdir -p "$home"
  printf '%s' "$home"
}

path_with_stub() {  # path_with_stub <home>
  printf '%s' "$STUB_DIR:$1/.local/bin:$PATH_BASE"
}

run_install() {  # run_install <home> <PATH> <stub log> <stub list>: sets OUT and RC
  case $1 in "$TMP"/*) ;; *) fail "run HOME is not in the temp dir: $1" ;; esac
  RC=0
  OUT=$(env -i HOME="$1" PATH="$2" CLAUDE_STUB_LOG="$3" CLAUDE_STUB_LIST="$4" \
    "$BASH_BIN" "$REPO/install.sh" 2>&1) || RC=$?
}

has_line() {  # has_line <regex>: a line of the last run's output matches
  printf '%s\n' "$OUT" | grep -q -e "$1"
}

only_ok_lines() {  # the last run printed nothing but ok lines and the summary
  [ -z "$(printf '%s\n' "$OUT" | grep -v -e '^ok: ' -e '^summary: ')" ]
}

check_links() {  # check_links <home> <label>: every dp-* skill and the check script are linked to the repo
  local home=$1 label=$2 dir name
  for dir in "$REPO"/skills/dp-*/; do
    name=$(basename "$dir")
    check "$label skill $name is a link" [ -L "$home/.claude/skills/$name" ]
    check "$label skill $name links to the repo" [ "$home/.claude/skills/$name" -ef "$dir" ]
  done
  check "$label arch-check.py is a link" [ -L "$home/.local/bin/arch-check.py" ]
  check "$label arch-check.py links to the plugin's bin" \
    [ "$home/.local/bin/arch-check.py" -ef "$REPO/plugins/dp-architecture-snapshot/bin/arch-check.py" ]
}

echo "--- (a) first run on a fresh home, marketplace not registered"
HOME_A=$(new_home a)
LOG_A="$TMP/claude-a.log"
LIST_A="$TMP/list-a.json"
: >"$LOG_A"
printf '[]\n' >"$LIST_A"
run_install "$HOME_A" "$(path_with_stub "$HOME_A")" "$LOG_A" "$LIST_A"
check "(a) first run exits 0" [ "$RC" -eq 0 ]
check_links "$HOME_A" "(a)"
check "(a) marketplace add called once" [ "$(grep -c '^plugin marketplace add' "$LOG_A")" -eq 1 ]
check "(a) marketplace add called with the repo dir" grep -qxF "plugin marketplace add $REPO" "$LOG_A"

echo "--- (b) the linked check script runs"
check "(b) arch-check.py --help exits 0" \
  sh -c 'PYTHONDONTWRITEBYTECODE=1 "$1" --help >/dev/null' sh "$HOME_A/.local/bin/arch-check.py"

echo "--- (c) second run, marketplace registered"
before=$(find "$HOME_A" | sort)
printf '[{"name": "dp-skills", "installLocation": "%s"}]\n' "$REPO" >"$LIST_A"
run_install "$HOME_A" "$(path_with_stub "$HOME_A")" "$LOG_A" "$LIST_A"
check "(c) second run exits 0" [ "$RC" -eq 0 ]
check "(c) every line is ok" only_ok_lines
check "(c) second run changes no file" [ "$before" = "$(find "$HOME_A" | sort)" ]
check "(c) marketplace add not called again" [ "$(grep -c '^plugin marketplace add' "$LOG_A")" -eq 1 ]

echo "--- (d) a real file in the way of a skill link"
HOME_D=$(new_home d)
mkdir -p "$HOME_D/.claude/skills"
printf 'mine\n' >"$HOME_D/.claude/skills/dp-digest"
LOG_D="$TMP/claude-d.log"
LIST_D="$TMP/list-d.json"
: >"$LOG_D"
printf '[]\n' >"$LIST_D"
run_install "$HOME_D" "$(path_with_stub "$HOME_D")" "$LOG_D" "$LIST_D"
check "(d) run exits 1" [ "$RC" -eq 1 ]
check "(d) the clash is reported as differs" has_line '^differs: skill dp-digest'
check "(d) the real file is still a file with its content" [ "$(cat "$HOME_D/.claude/skills/dp-digest")" = mine ]
check "(d) and not replaced by a link" [ ! -L "$HOME_D/.claude/skills/dp-digest" ]

echo "--- (e) no claude on PATH"
HOME_E=$(new_home e)
PATH_E="$HOME_E/.local/bin:$PATH_BASE"
check "(e) no claude is found on the run's PATH" \
  sh -c 'PATH=$1; ! command -v claude >/dev/null 2>&1' sh "$PATH_E"
LOG_E="$TMP/claude-e.log"
LIST_E="$TMP/list-e.json"
: >"$LOG_E"
printf '[]\n' >"$LIST_E"
run_install "$HOME_E" "$PATH_E" "$LOG_E" "$LIST_E"
check "(e) exits 0" [ "$RC" -eq 0 ]
check "(e) the marketplace line says not registered" has_line '^skipped: marketplace .* not registered'
check "(e) claude was never called" [ ! -s "$LOG_E" ]
check_links "$HOME_E" "(e)"

echo "--- (f) obsolete dp-architecture-snapshot link"
HOME_F=$(new_home f)
mkdir -p "$HOME_F/.claude/skills" "$TMP/old-skill"
ln -s "$TMP/old-skill" "$HOME_F/.claude/skills/dp-architecture-snapshot"
LOG_F="$TMP/claude-f.log"
LIST_F="$TMP/list-f.json"
: >"$LOG_F"
printf '[]\n' >"$LIST_F"
run_install "$HOME_F" "$(path_with_stub "$HOME_F")" "$LOG_F" "$LIST_F"
check "(f) exits 0: the obsolete link is not a difference" [ "$RC" -eq 0 ]
check "(f) the obsolete link is reported" has_line '^skipped: .*obsolete'
check "(f) the obsolete link is still there" [ -L "$HOME_F/.claude/skills/dp-architecture-snapshot" ]
check "(f) and still points where it did" [ "$HOME_F/.claude/skills/dp-architecture-snapshot" -ef "$TMP/old-skill" ]

echo "all install checks passed"
