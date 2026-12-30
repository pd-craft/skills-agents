#!/usr/bin/env bash
# run-tests.sh [base dir]: builds a fixture git repo in a new temp dir under <base dir> (default: system temp) and
# checks every command of doc-track.sh and check-refs.sh. Exit 1 on any failed check; prints the count.
set -uo pipefail

HERE=$(cd -- "$(dirname -- "$0")" && pwd)
TRACK="$HERE/../doc-track.sh"
REFS="$HERE/../check-refs.sh"
base=${1:-${TMPDIR:-/tmp}}
mkdir -p -- "$base"
base=$(cd -- "$base" && pwd)
W=$(mktemp -d "$base/dp-docs-test.XXXXXX")
FX="$W/fx"
ROOT1="$W/root one"

pass=0; fail=0
ok()   { pass=$((pass + 1)); }
bad()  { fail=$((fail + 1)); printf 'FAIL: %s\n' "$*"; }
# expect <exit code> <name> <cmd…>: runs cmd, stores stdout+stderr in $out, checks the exit code.
expect() {
  local want=$1 name=$2; shift 2
  out=$("$@" 2>&1); rc=$?
  if [[ $rc -eq $want ]]; then ok; else bad "$name: exit $rc, want $want; output: $out"; fi
}
has()     { if grep -qF -- "$2" <<< "$out"; then ok; else bad "$1: output lacks '$2'; output: $out"; fi; }
lacks()   { if grep -qF -- "$2" <<< "$out"; then bad "$1: output has '$2'"; else ok; fi; }
nlines()  { local n; n=$(grep -c . <<< "$out"); if [[ $n -eq $2 ]]; then ok; else bad "$1: $n lines, want $2; output: $out"; fi; }
fhas()    { if grep -qE -- "$3" "$2"; then ok; else bad "$1: $2 lacks /$3/"; fi; }
same()    { if cmp -s "$2" "$3"; then ok; else bad "$1: $2 changed"; fi; }
notmp()   { local left; left=$(compgen -G "$2.??????" || true); if [[ -z "$left" ]]; then ok; else bad "$1: temp file left: $left"; fi; }

# ---------- fixture ----------
mkdir -p "$FX" "$ROOT1/lib"
cd "$FX" || exit 1
git init -q .
git config user.email t@example.com; git config user.name t
mkdir -p docs/plans/2026-01-01-alpha docs/analysis docs/research docs/tmp/2026-01-01-0000-abcd1234 docs/research-local \
         "docs/analysis/2026-01-01-big/sub"
printf 'docs/tmp/\ndocs/research-local/\n' > .gitignore
echo "code" > "$ROOT1/lib/code.c"
echo "# Rules" > CLAUDE.md

cat > docs/INDEX.md <<'EOF'
# docs index

| Dir or file | Holds |
|---|---|
| `plans/` | Plans |
| `analysis/` | Investigations |
| `research/` | External sources |
| `tmp/` | Git-ignored scratch |
| `DECISIONS.md` | Values |
| `2026-01-01-rationale.md` | Rule reasons |

## Superseded
| Doc | By | Since |
|---|---|---|
| `old-gone.md` | `DECISIONS.md` | 2026-01-01 |
EOF
echo "# Decisions" > docs/DECISIONS.md
cat > docs/2026-01-01-rationale.md <<'EOF'
# Rationale

| Date | Rule | Reason | Source |
|---|---|---|---|
| 2026-01-01 | first | because | here |


EOF
cat > docs/plans/INDEX.md <<'EOF'
# Plans

| Dir | Waves | Status | Summary |
|---|---|---|---|
| `2026-01-01-alpha/` | 1–2 | todo | First plan |
EOF
cat > docs/plans/2026-01-01-alpha/INDEX.md <<'EOF'
# Alpha

| # | Wave | File | Status |
|---|---|---|---|
| 1 | First | `wave-1.md` | todo |
| 2 | Second | `wave-2.md` | to plan |
EOF
cat > docs/plans/2026-01-01-alpha/wave-1.md <<'EOF'
# Wave 1

| Id | Status | Step |
|---|---|---|
| A1 | todo | first step |
| A2 | wip | second step |
| A3 | done (unit) | third step |
| A4 | todo | dup one |
| A4 | todo | dup two |
| A5 | blocked | odd status |

## Log
- 2026-01-01 10:00: created
EOF
cat > docs/plans/2026-01-01-alpha/wave-2.md <<'EOF'
# Wave 2

## Log
- 2026-01-01 10:00: created

## Notes
text
EOF
cat > docs/analysis/INDEX.md <<'EOF'
# Analysis

- `2026-01-01-study.md`: the study
- `file with space.md`: spaced name
- `2026-01-01-big/`: a dated dir without its own index, holds `deep.md`
EOF
echo "# spaced" > "docs/analysis/file with space.md"
echo "x" > "docs/analysis/2026-01-01-big/sub/deep.md"
echo "hidden" > docs/analysis/.hidden
cat > docs/research/INDEX.md <<'EOF'
# Research
- `2026-01-01-src.md`: a source
EOF
echo "# src" > docs/research/2026-01-01-src.md
echo "junk" > docs/tmp/2026-01-01-0000-abcd1234/unindexed.md
echo "junk" > docs/research-local/paper.md

cat > docs/analysis/2026-01-01-study.md <<EOF
# Study

Good: \`docs/DECISIONS.md\`, \`../INDEX.md\`, [l](../plans/INDEX.md#x), \`docs/plans/INDEX.md:12\`, \`docs/plans/INDEX.md:3-9\`.
Good: [sp](<file with space.md>), [sp2](file%20with%20space.md "title"), \`CLAUDE.md\`, \`$FX/docs/INDEX.md\`.
Root: \`lib/code.c\`
Templates: \`docs/<name>/x.md\`, \`docs/YYYY-MM-DD-x.md\`, \`NN-foo.md\`, \`src/*.c\`, \`git -C ../x status\`, \`\$HOME/x.md\`, \`a/…/b.md\`, \`{a,b}/c.md\`.
URLs: [u](https://example.com/a.md), [a](#sec), [m](mailto:a@example.com).
Not paths: \`event.changes\`, \`std::vector\`, \`values()\`, \`0.6\`.
Noise: \`.md\`, \`-work/\`, \`/cmd:sub\`, \`github.com/org/repo\`, \`key=dir/x.md\`, \`wave-1.md\`.
Bare missing: \`ghost-name.md\`
Bare link: [w](wave-1.md)
Missing: \`docs/nope.md\`
Missing link: [dead](./dead.md)
Missing home: \`~/surely-not-here-dp-docs/a.md\`
Missing abs: \`/surely/not/here-dp-docs.md\`
Dangling: \`docs/research/2026-01-01-link.md\`
- 2026-01-02 moved \`docs/gone-dated.md\`

\`\`\`
cat docs/in-fence.md
\`docs/in-fence-span.md\`
\`\`\`

## Superseded
- \`docs/gone-superseded.md\` → \`docs/DECISIONS.md\`

### Sub of superseded
\`docs/gone-sub.md\`

## After
Missing again: \`docs/nope-after.md\`

## Log
- 2026-01-01 10:00: \`docs/gone-in-log.md\`
\`docs/gone-log-undated.md\`
EOF
git add -A && git commit -qm fixture
STUDY=docs/analysis/2026-01-01-study.md

# ---------- doc-track.sh ----------
W1=docs/plans/2026-01-01-alpha/wave-1.md
expect 0 "step todo->wip" "$TRACK" step "$W1" A1 wip
has "step prints line" "| A1 | wip | first step |"
fhas "step written" "$W1" '^\| A1 \| wip \| first step \|$'
notmp "step no temp" "$W1"
expect 0 "step done (proof)" "$TRACK" step "$W1" A2 "done (unit, 3 tests)"
fhas "step done written" "$W1" '^\| A2 \| done \(unit, 3 tests\) \|'
cp "$W1" "$W/w1.bak"
expect 2 "step bad status" "$TRACK" step "$W1" A1 started
has "bad status message" "bad step status"
expect 2 "step no match" "$TRACK" step "$W1" A9 wip
has "no match message" "0 rows match A9"
expect 2 "step two matches" "$TRACK" step "$W1" A4 wip
has "dup message" "2 rows match A4"
expect 2 "step old status not valid" "$TRACK" step "$W1" A5 wip
expect 2 "step pipe in status" "$TRACK" step "$W1" A1 "dropped: a|b"
has "pipe message" "'|' not allowed"
expect 2 "step arg count" "$TRACK" step "$W1" A1
same "refusals leave file" "$W1" "$W/w1.bak"
notmp "refusals no temp" "$W1"

expect 0 "wave" "$TRACK" wave docs/plans/2026-01-01-alpha/ 1 wip
fhas "wave written" docs/plans/2026-01-01-alpha/INDEX.md '^\| 1 \| First \| `wave-1.md` \| wip \|$'
expect 0 "wave from to plan" "$TRACK" wave docs/plans/2026-01-01-alpha 2 todo
expect 2 "wave bad status" "$TRACK" wave docs/plans/2026-01-01-alpha 1 finished
expect 2 "wave no row" "$TRACK" wave docs/plans/2026-01-01-alpha 7 wip

( cd docs/analysis && "$TRACK" plan 2026-01-01-alpha wip ) > "$W/out.txt" 2>&1; rc=$?
if [[ $rc -eq 0 ]]; then ok; else bad "plan from subdir: exit $rc: $(cat "$W/out.txt")"; fi
fhas "plan written via top level" docs/plans/INDEX.md '^\| `2026-01-01-alpha/` \| 1–2 \| wip \| First plan \|$'
expect 0 "plan with path arg" "$TRACK" plan docs/plans/2026-01-01-alpha/ "done"
expect 2 "plan bad status" "$TRACK" plan 2026-01-01-alpha "done (unit)"
expect 2 "plan unknown dir" "$TRACK" plan 2026-09-09-none wip

expect 0 "log" "$TRACK" log "$W1" "step A1 started"
if tail -n1 "$W1" | grep -qE '^- [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}: step A1 started$'; then ok; else bad "log line format: $(tail -n1 "$W1")"; fi
cp docs/plans/2026-01-01-alpha/wave-2.md "$W/w2.bak"
expect 2 "log not last" "$TRACK" log docs/plans/2026-01-01-alpha/wave-2.md "x"
has "log not last message" "Log is not the last section"
same "log refusal leaves file" docs/plans/2026-01-01-alpha/wave-2.md "$W/w2.bak"

R=docs/2026-01-01-rationale.md
expect 0 "row" "$TRACK" row "$R" "rule two" "reason two" "src two"
if tail -n2 "$R" | head -n1 | grep -qF '| 2026-01-01 | first | because | here |' \
   && tail -n1 "$R" | grep -qE '^\| [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} \| rule two \| reason two \| src two \|$'; then ok
else bad "row appended right after the table: $(tail -n3 "$R")"; fi
notmp "row no temp" "$R"
cp "$R" "$W/r.bak"
expect 2 "row pipe in cell" "$TRACK" row "$R" "a|b" "c" "d"
expect 2 "row column count" "$TRACK" row "$R" "only one"
has "column message" "table has 4 columns"
printf '# Notes\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nA paragraph.\n' > "$W/notable.md"
expect 2 "row last line not a table" "$TRACK" row "$W/notable.md" "x"
has "not table message" "not a table row"
expect 2 "row no cells" "$TRACK" row "$R"
same "row refusals leave file" "$R" "$W/r.bak"

expect 0 "open" "$TRACK" open "$W1"
has "open lists todo" "| A4 | todo | dup one |"
lacks "open skips done" "| A2 |"
lacks "open skips wip-free rows" "| A3 |"
expect 2 "unknown command" "$TRACK" frob
expect 2 "missing file" "$TRACK" log "$W/none.md" "x"

# ---------- check-refs.sh: explicit files ----------
ln -s 2026-01-01-gone.md docs/research/2026-01-01-link.md
expect 1 "refs explicit file" "$REFS" "$STUDY"
# shellcheck disable=SC2088 # literal ~ as printed by check-refs
for p in docs/nope.md ./dead.md "~/surely-not-here-dp-docs/a.md" /surely/not/here-dp-docs.md \
         docs/research/2026-01-01-link.md docs/nope-after.md lib/code.c; do has "refs reports $p" "missing $p"; done
has "refs bare name missing" "missing ghost-name.md"
ln_link=$(grep -n '^Bare link:' "$STUDY" | cut -d: -f1); ln_noise=$(grep -n '^Noise:' "$STUDY" | cut -d: -f1)
has "refs bare link target not resolved by name" "$STUDY:$ln_link: missing wave-1.md"
lacks "refs bare span resolved by name" "$STUDY:$ln_noise:"
nlines "refs finding count" 9
ln_nope=$(grep -n 'Missing: `docs/nope.md`' "$STUDY" | cut -d: -f1)
has "refs file:line format" "$STUDY:$ln_nope: missing docs/nope.md"
for p in DECISIONS.md ../INDEX.md plans/INDEX.md "file with space.md" CLAUDE.md "<name>" YYYY NN-foo "*.c" "../x" \
         '$HOME' "…" "{a,b}" example.com "#sec" mailto event.changes std::vector "values()" 0.6 \
         .md -work/ "/cmd:sub" github.com "key=" gone-dated in-fence gone-superseded gone-sub gone-in-log gone-log-undated; do
  lacks "refs skips $p" "missing $p"
done
printf 'Root: `lib/code.c`\n' > "$W/rootref.md"
expect 1 "refs root missing without roots" "$REFS" "$W/rootref.md"
expect 2 "refs bad root" "$REFS" --roots "/nonexistent-dp-docs-x" "$W/rootref.md"
expect 0 "refs root via --roots ok" "$REFS" --roots "$ROOT1" "$W/rootref.md"
expect 0 "refs root via env" env CHECK_REFS_ROOTS="$ROOT1" "$REFS" "$W/rootref.md"
expect 2 "refs --roots without arg" "$REFS" --roots
expect 2 "refs unknown option" "$REFS" --frob
expect 2 "refs missing file" "$REFS" "$W/none.md"
expect 2 "refs index with files" "$REFS" --index "$STUDY"

# ---------- check-refs.sh: default file set ----------
rm -f docs/research/2026-01-01-link.md
printf 'Dead: `docs/dead-tmp.md`\n' > docs/tmp/2026-01-01-0000-abcd1234/x.md
git add -A && git add -f docs/tmp/2026-01-01-0000-abcd1234/x.md && git commit -qm "tracked changes"
expect 0 "refs default clean tree" "$REFS"
printf '\nNew dead: `docs/dead-modified.md`\n' >> docs/DECISIONS.md
printf 'Dead: `docs/dead-untracked.md`\n' > docs/research/2026-01-02-new.md
printf 'Dead: `docs/dead-staged.md`\n' > docs/research/2026-01-03-staged.md; git add docs/research/2026-01-03-staged.md
printf 'Dead: `docs/dead-tmp-mod.md`\n' >> docs/tmp/2026-01-01-0000-abcd1234/x.md
expect 1 "refs default changed files" "$REFS"
has "default modified" "docs/DECISIONS.md:3: missing docs/dead-modified.md"
has "default untracked" "docs/research/2026-01-02-new.md:1: missing docs/dead-untracked.md"
lacks "default skips tmp" "dead-tmp"
lacks "default skips unchanged" "docs/nope.md"
( cd docs/analysis && "$REFS" ) > "$W/out.txt" 2>&1; rc=$?
if [[ $rc -eq 1 ]] && grep -qF "docs/DECISIONS.md:3: missing docs/dead-modified.md" "$W/out.txt"; then ok; else bad "default from subdir: $rc $(cat "$W/out.txt")"; fi
git checkout -q docs/DECISIONS.md; rm -f docs/research/2026-01-02-new.md; git rm -qf docs/research/2026-01-03-staged.md
git rm -q --cached docs/tmp/2026-01-01-0000-abcd1234/x.md; git commit -qm cleanup

# ---------- check-refs.sh --index ----------
expect 0 "index clean" "$REFS" --index
nlines "index clean silent" 0
echo "x" > docs/analysis/2026-01-02-new.md
printf -- '- `2026-01-03-ghost.md`: listed, absent\n- `ghost-dir/`: absent dir\n' >> docs/analysis/INDEX.md
ln -s 2026-01-01-gone.md docs/research/2026-01-01-link.md
printf -- '- `2026-01-01-link.md`: link\n' >> docs/research/INDEX.md
mkdir -p docs/reviews docs/plans/2026-01-05-beta
echo "x" > docs/reviews/2026-01-01-r.md
echo "x" > docs/plans/2026-01-05-beta/wave-1.md
printf -- '| `2026-01-05-beta/` | 3 | todo | Second plan |\n' >> docs/plans/INDEX.md
mkdir -p docs/plans/2026-01-06-gamma docs/plans/2026-01-07-delta
echo "x" > docs/plans/2026-01-06-gamma/00-plan.md
echo "x" > docs/plans/2026-01-07-delta/00-plan.md; echo "x" > docs/plans/2026-01-07-delta/01-design.md
printf -- '| `2026-01-06-gamma/` | 4 | todo | Plan file alone |\n| `2026-01-07-delta/` | 5 | todo | Plan file and a design file |\n' >> docs/plans/INDEX.md
echo "x" > docs/tmp/2026-01-01-0000-abcd1234/another.md
echo "x" > docs/research-local/more.md
expect 1 "index findings" "$REFS" --index
has "index not indexed" "docs/analysis: not indexed 2026-01-02-new.md"
has "index missing file" "docs/analysis: missing 2026-01-03-ghost.md"
has "index missing dir" "docs/analysis: missing ghost-dir/"
has "index dangling" "docs/research: dangling symlink 2026-01-01-link.md"
has "index kind dir without INDEX" "docs/reviews: no INDEX.md"
has "index plan dir without INDEX" "docs/plans/2026-01-05-beta: no INDEX.md"
lacks "index plan dir with its plan file alone needs no INDEX" "2026-01-06-gamma"
has "index plan dir with a second file needs an INDEX" "docs/plans/2026-01-07-delta: no INDEX.md"
has "index docs not listing reviews" "docs: not indexed reviews"
lacks "index skips tmp" "tmp"
lacks "index skips ignored" "research-local"
lacks "index skips superseded" "old-gone.md"
lacks "index skips dotfile" ".hidden"
lacks "index skips dated subdirs" "sub"
lacks "index spaced name indexed" "file with space.md"
lacks "index dangling not also unindexed" "not indexed 2026-01-01-link.md"
nlines "index finding count" 8
rm -f docs/research/2026-01-01-link.md docs/research/INDEX.md
expect 1 "index kind dir lost INDEX" "$REFS" --index
has "index research no INDEX" "docs/research: no INDEX.md"
( cd / && "$REFS" --index ) > "$W/out.txt" 2>&1; rc=$?
if [[ $rc -eq 2 ]]; then ok; else bad "index outside git: exit $rc"; fi

# ---------- closed documents (own fixture) ----------
CX="$W/cx"; mkdir -p "$CX/docs/reviews" "$CX/docs/plans/2026-01-01-b"; cd "$CX" || exit 1
git init -q .
cat > docs/reviews/INDEX.md <<'EOF'
# Reviews
See `2026-01-03-solo.md` below for the first one.
- `2026-01-01-review.md`: first review
- `2026-01-01-review.md`: listed twice
- `2026-01-02-other.md`: names `2026-01-03-solo.md` too
- `2026-01-03-solo.md`: solo
- `2026-01-04-half.md`: half closed · closed 2026-01-04 10:00
- `notes.txt`: not Markdown

## Superseded
| Doc | By |
|---|---|
| `2026-01-03-solo.md` | nothing |
EOF
printf '# Review\n\nSee `missing/thing.md`.\n\n| Date | Note |\n|---|---|\n| 2026-01-01 | x |\n' > docs/reviews/2026-01-03-solo.md
printf '# Other\n' > docs/reviews/2026-01-02-other.md
printf '# First\n' > docs/reviews/2026-01-01-review.md
printf '# Half\n\n## Log\n- 2026-01-04 10:00: x\n' > docs/reviews/2026-01-04-half.md
printf 'plain\n' > docs/reviews/notes.txt
printf '# Docs\n' > docs/INDEX.md; printf '# Decisions\n' > docs/DECISIONS.md
printf -- '- `DECISIONS.md`: values\n- `reviews/`: reviews\n' >> docs/INDEX.md
cat > docs/plans/2026-01-01-b/INDEX.md <<'EOF'
| # | Wave | File | Status |
|---|---|---|---|
| 1 | One | `wave-1.md` | done |
| 2 | Two | `wave-2.md` | done
EOF
printf '# Wave 1\n\n| Id | Status | Step |\n|---|---|---|\n| A1 | todo | s |\n\n## Log\n- 2026-01-01 10:00: x\n' > docs/plans/2026-01-01-b/wave-1.md
printf '# Wave 2\n' > docs/plans/2026-01-01-b/wave-2.md
chmod 644 docs/plans/2026-01-01-b/wave-1.md docs/plans/2026-01-01-b/INDEX.md
CW=docs/plans/2026-01-01-b/wave-1.md
expect 1 "is-closed open file" "$TRACK" is-closed "$CW"
expect 0 "close wave file" "$TRACK" close "$CW"
if head -n1 "$CW" | grep -qE '^Status: [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} closed$'; then ok; else bad "close line 1: $(head -n1 "$CW")"; fi
fhas "close keeps body" "$CW" '^# Wave 1$'
fhas "close marks index row" docs/plans/2026-01-01-b/INDEX.md '^\| 1 \| One \| `wave-1.md` \| done · closed [0-9-]+ [0-9:]+ \|$'
notmp "close no temp" "$CW"
notmp "close no index temp" docs/plans/2026-01-01-b/INDEX.md
if [[ $(stat -c %a "$CW") == 644 && $(stat -c %a docs/plans/2026-01-01-b/INDEX.md) == 644 ]]; then ok; else bad "close changed file mode"; fi
expect 0 "is-closed closed file" "$TRACK" is-closed "$CW"
cp "$CW" "$W/cw.bak"
expect 2 "step on closed" "$TRACK" step "$CW" A1 wip
has "closed message" "closed document"
expect 2 "log on closed" "$TRACK" log "$CW" "x"
expect 2 "close twice" "$TRACK" close "$CW"
same "closed file unchanged" "$CW" "$W/cw.bak"
expect 0 "close row without trailing pipe" "$TRACK" close docs/plans/2026-01-01-b/wave-2.md
fhas "mark on pipe-less row" docs/plans/2026-01-01-b/INDEX.md '^\| 2 \| Two \| `wave-2.md` \| done · closed [0-9-]+ [0-9:]+$'
S1=docs/reviews/2026-01-03-solo.md
expect 0 "close list entry" "$TRACK" close "$S1"
fhas "close marks list entry" docs/reviews/INDEX.md '^- `2026-01-03-solo.md`: solo · closed [0-9-]+ [0-9:]+$'
fhas "prose line not marked" docs/reviews/INDEX.md '^See `2026-01-03-solo.md` below for the first one.$'
fhas "other entry not marked" docs/reviews/INDEX.md '^- `2026-01-02-other.md`: names `2026-01-03-solo.md` too$'
fhas "superseded row not marked" docs/reviews/INDEX.md '^\| `2026-01-03-solo.md` \| nothing \|$'
expect 2 "row on closed" "$TRACK" row "$S1" "y"
expect 0 "check-refs skips closed" "$REFS" "$S1"
cp docs/reviews/INDEX.md "$W/ri.bak"; cp docs/reviews/2026-01-01-review.md "$W/rv.bak"
expect 2 "close two entries" "$TRACK" close docs/reviews/2026-01-01-review.md
has "two entries message" "2 entries in"
same "two entries leave index" docs/reviews/INDEX.md "$W/ri.bak"
same "two entries leave file" docs/reviews/2026-01-01-review.md "$W/rv.bak"
expect 2 "index mark alone counts as closed" "$TRACK" log docs/reviews/2026-01-04-half.md "x"
expect 2 "close half-closed" "$TRACK" close docs/reviews/2026-01-04-half.md
expect 2 "close an INDEX.md" "$TRACK" close docs/reviews/INDEX.md
expect 2 "close a docs root living doc" "$TRACK" close docs/DECISIONS.md
has "living message" "living docs"
expect 2 "close non-Markdown" "$TRACK" close docs/reviews/notes.txt
same "non-Markdown unchanged" docs/reviews/notes.txt <(printf 'plain\n')
ln -s 2026-01-02-other.md docs/reviews/2026-01-05-link.md
expect 2 "close a symlink" "$TRACK" close docs/reviews/2026-01-05-link.md
if [[ -L docs/reviews/2026-01-05-link.md ]]; then ok; else bad "symlink replaced"; fi
printf '# Loose\n' > loose.md
expect 2 "close without INDEX above" "$TRACK" close loose.md
has "no index message" "no INDEX.md above"
printf '# R\n\n| Date | Note |\n|---|---|\n| 2026-01-01 10:00 | see `gone/x.md` |\n' > docs/reviews/2026-01-06-rows.md
expect 0 "check-refs skips dated rows" "$REFS" docs/reviews/2026-01-06-rows.md

# Status-first index tables: the header row names the Status column, the row is found by its File or Dir cell.
mkdir -p docs/plans/2026-01-07-gamma
printf '# Plans\n\n| Status | Dir | What |\n|---|---|---|\n| todo | `2026-01-07-gamma/` | Third plan |\n' > docs/plans/INDEX.md
printf '# Gamma\n\n| Status | File | What |\n|---|---|---|\n| todo | `wave-1-a.md` | First, after wave 2 |\n| to plan | `wave-2-b.md` | Second |\n| — | `00-plan.md` | The plan |\n' > docs/plans/2026-01-07-gamma/INDEX.md
G=docs/plans/2026-01-07-gamma
expect 0 "status-first wave" "$TRACK" wave "$G" wave-1-a.md wip
fhas "status-first wave written" "$G/INDEX.md" '^\| wip \| `wave-1-a.md` \| First, after wave 2 \|$'
fhas "status-first wave leaves the other row" "$G/INDEX.md" '^\| to plan \| `wave-2-b.md` \| Second \|$'
expect 2 "status-first wave: a file without a status" "$TRACK" wave "$G" 00-plan.md wip
expect 2 "status-first wave: no such file" "$TRACK" wave "$G" wave-9.md wip
expect 0 "status-first plan" "$TRACK" plan 2026-01-07-gamma wip
fhas "status-first plan written" docs/plans/INDEX.md '^\| wip \| `2026-01-07-gamma/` \| Third plan \|$'
expect 2 "status-first plan unknown dir" "$TRACK" plan 2026-09-09-none wip

echo "dp-docs tests: $pass passed, $fail failed (fixture: $W)"
[[ $fail -eq 0 ]]
