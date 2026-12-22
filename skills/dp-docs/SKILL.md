---
name: dp-docs
description: Docs layout and upkeep for a project's `docs/` dir. Load before creating, editing, moving, renaming, indexing or reviewing anything under `docs/`, and before appending to a Log, rationale or register file or changing a plan, wave or step status. Covers the kind dirs, INDEX.md files, naming, where results and temporary files go, append-only files and status cells (scripts/doc-track.sh), moves, closed documents (history: no change without the user's approval), and the reference and index check before a commit (scripts/check-refs.sh).
allowed-tools: Bash(/home/dev/work/dippe/skills-agents/skills/dp-docs/scripts/doc-track.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-docs/scripts/check-refs.sh:*), Bash(doc-track.sh:*), Bash(check-refs.sh:*)
---

# Docs layout and upkeep

`S=/home/dev/work/dippe/skills-agents/skills/dp-docs/scripts`
`doc-track.sh` and `check-refs.sh` are on PATH (symlinks in `~/.local/bin` to `<S>/`); call them by bare name.

The project's CLAUDE.md wins: it names the living docs, may add or drop kind dirs, and sets who may edit what. This skill fills in what it leaves open.

## 1. Layout

| Path | Holds | Notes |
|---|---|---|
| `docs/` root | Living docs only (CLAUDE.md names them) + `INDEX.md` | Undated, kept current in place, edited in the same change as what they describe |
| `plans/` | Plans only | `INDEX.md` = plan dirs with status; one dir per plan: own `INDEX.md` (wave or step-group table with status), plan files, design files, screenshots |
| `analysis/` | Investigations of own code or data | |
| `reviews/` | Reviews (plan, code, rule checks) | |
| `research/` | External sources | Research made inside a brainstorm: a relative symlink here (`ln -s ../brainstorm/<dir>/<file> docs/research/<file>`), indexed |
| `brainstorm/` | One dir per topic | |
| `benchmarks/` | Measurements | `baselines/<YYYY-MM-DD>-<label>/baseline.md` = one dir per baseline, history, never edited after; `baselines/current` = relative symlink to the newest (`ln -sfn <YYYY-MM-DD>-<label> docs/benchmarks/baselines/current`); `runs/`; reports `YYYY-MM-DD-measurement-<what>.md` |
| `subagent-report/` | Reports on subagent use | |
| `tmp/` | Git-ignored: subagent results, scratch, temporary files | Never listed, searched or read unless the task names a file there or the user asks. `rg` skips it (.gitignore); `grep -r --exclude-dir=tmp`, `find docs -path docs/tmp -prune -o …` |

A project may add or drop kind dirs in its CLAUDE.md; every kind dir follows §2.

## 2. INDEX.md

- Every kind dir and plan dir has an `INDEX.md`: one table row per file or subdir, name in backticks (dirs with a trailing `/`).
- One table shape: `| Status | File | What |` (`Dir` in place of `File` in `plans/INDEX.md`), rows in build or date order. What: one clause, about 100 characters; details live in the file. Status: only in the two plan tables (a file with no status of its own, such as a plan's log: `—`); a kind dir's table is `| File | What |`. A table in another shape stays as it is until its owner converts it. Other subdirs (dated dirs, `baselines/`) are named in their parent's INDEX.md and get their own only when they are navigated on their own.
- Find docs through the INDEX.md files, not by listing or grepping the tree.
- A new, moved or removed file or dir updates its dir's INDEX.md in the same commit.
- `docs/INDEX.md` § Superseded: one row per doc, part of a doc, or path overridden by a later decision, by code, or moved (old → new); the old doc stays unedited.
- Status lives only in INDEX.md tables (`plans/INDEX.md`, each plan dir's INDEX.md) and in step rows of plan files; never repeated in headers or other tables. Exception: a closed document's two marks (§9).

## 3. Naming

| What | Name |
|---|---|
| New file or dir | `YYYY-MM-DD-<slug>` |
| File inside a dated dir | `NN-<slug>` allowed |
| Living docs, `INDEX.md`, fixed names a layout row gives (`baseline.md`, `runs/`, `current`) | undated |
| Subagent result | `docs/tmp/<YYYY-MM-DD-HHMM>-<session8>/NN-<model>-<slug>.md` (session8 = first 8 chars of the session id; NN = next free number); scratch beside it `NN-scratch-<what>` or in `<result name>-work/` |

## 4. Where a write goes

| Content | Place |
|---|---|
| Research or a longer investigation | One dated file in `research/` (external sources) or `analysis/` (own code or data): question, method, findings with source, open points. Written before the answer; the answer names its path |
| Subagent result (working output) | `docs/tmp/…` (§3); never edited after its worker ends |
| Subagent deliverable of a kind (review, research, analysis, measurement report) | Its kind dir, dated, indexed |
| Temporary file, scratch, download | `docs/tmp/`, never `/tmp` |
| Measurement run, report, baseline | `benchmarks/` (§1) |
| Plan, design, screenshot for a plan | Its plan dir under `plans/` |

## 5. Append-only files and status cells

- Log sections (`## Log`, the last section of its file), rationale tables, hand-kept registers and status cells change only through `doc-track.sh`, never by reading or editing the file. The script prints the changed line: that is the check.
- Never rewrite or reorder an earlier Log line or row; a correction is a new line.

Status values (the script refuses others; the old value must also be valid):

| Cell | Values |
|---|---|
| Step | `todo`, `wip`, `done (<…>)` (the project sets the text, e.g. date and proof), `done fail`, `parked: owner`, `dropped: <why>` |
| Wave, step group, plan dir | `to plan`, `todo`, `wip`, `done`, `dropped: <why>` |

Table shapes the script expects:

| File | Row |
|---|---|
| Plan file | `\| <id> \| <status> \| … \|` |
| Plan dir `INDEX.md`, `docs/plans/INDEX.md` | a header row naming `Status` and `File` or `Dir`; the row is found by its File or Dir cell (a table numbered by wave: by its first cell) |
| Rationale, register | any table that ends the file; first column = date and time |

## 6. Moves and renames

- `git mv` only. After a move or rename: update every live reference (`rg -F '<old path>'`, outside history sections), update both INDEX.md files, add the old → new map to `docs/INDEX.md` § Superseded.
- Never move, rename, delete or edit an existing doc outside the edit rights CLAUDE.md gives; otherwise ask first.

## 7. Before committing a docs change

1. `check-refs.sh` (changed + untracked Markdown; add `--roots <dir>` for a sibling repo the docs cite) and `check-refs.sh --index`.
2. Fix every finding, or report it in one line with its reason (planned file not yet created, path relative to another tree, deliberate example).
3. A larger docs change (2+ rule or INDEX.md files): one fresh-context, read-only review before the commit (a project rule may set its own trigger and timing; then that one). Brief: the changed paths, CLAUDE.md, this skill; ask for broken references, index gaps, a fact stated twice, contradictions with CLAUDE.md or a decision doc. It writes a result file (§4) and changes nothing.
4. Stage explicit paths; the INDEX.md update goes in the same commit.

## 8. Scripts

| Command | Does |
|---|---|
| `doc-track.sh step <plan file> <id> '<status>'` | Sets the status cell of the one row `\| <id> \| …` |
| `doc-track.sh wave <plan dir> <wave file> '<status>'` | Sets the Status cell of that file's row in `<plan dir>/INDEX.md` (a table numbered by wave: `<#>` in place of the file) |
| `doc-track.sh plan <plan dir name> '<status>'` | Sets the Status cell of `` `<dir>/` `` in `docs/plans/INDEX.md` (found from the git top level) |
| `doc-track.sh log <file> '<text>'` | Appends `- YYYY-MM-DD HH:MM: <text>`; refuses when `## Log` is not the last section |
| `doc-track.sh row <file> '<cell>'…` | Appends `\| YYYY-MM-DD HH:MM \| <cell> \| … \|`; refuses `\|` in a cell, a file whose last non-empty line is not a table row, or a cell count that does not fit the table |
| `doc-track.sh open <plan file>` | Prints the open step rows (`todo`, `wip`, `parked`, `done fail`) |
| `doc-track.sh close <file>` | Closes a document (§9): writes line 1 `Status: YYYY-MM-DD HH:MM closed` and appends ` · closed YYYY-MM-DD HH:MM` to its one entry (a list item starting with its backticked path, or a table cell that is exactly it; not in § Superseded) in the nearest INDEX.md above it. Refuses: a closed file (either mark), a symlink, a non-`.md` file, an INDEX.md, a file in the `docs/` root, no INDEX.md above, not exactly one entry |
| `doc-track.sh is-closed <file>` | Exit 0 when either mark is present, 1 when not |
| `check-refs.sh [--roots <d1>:<d2>] [files…]` | Dead path references: `file:line: missing <path>`. Default files: Markdown changed against HEAD + untracked, never `docs/tmp/`. Roots also from env `CHECK_REFS_ROOTS` |
| `check-refs.sh --index [--roots …]` | Every docs dir with an INDEX.md: `dir: not indexed <name>` (child not named), `dir: missing <name>` (backticked name found neither in the dir, its subtree, the top level nor a root); `dir: dangling symlink <name>`; `dir: no INDEX.md` for a kind or plan dir |

- doc-track: file args relative to the cwd; a cell changes only when exactly one row with a valid old status matches; `step`, `log`, `row` and `close` refuse a closed document; atomic write; exit 2 on refusal, file unchanged.
- check-refs: candidates are code spans and link targets holding `/` or a known file extension; it skips templates (`<>{}*$…`, `YYYY`, `NN-`), spans with spaces, URLs, slash commands, `#anchor` and `:line` suffixes, fenced blocks, and history (`## Superseded`, `## Log`, lines starting `- YYYY-MM-DD`, closed documents whole). It resolves from the file's dir, the git top level and each root; a bare name in a code span passes when a file of that name exists anywhere there. Git-ignored paths are not indexed. Exit 0 clean, 1 findings, 2 usage.
- Tests: `$S/tests/run-tests.sh [base dir]` builds a fixture repo under the base dir (default system temp).

## 9. Closed documents (history)

- A closed document is history: never changed, appended to, moved, renamed or deleted without the user's approval in the current chat, asked per document with the change named. No script, review fix or reference update is an exception.
- Closed = either of two marks, which `doc-track.sh close <file>` (§8) sets together:
  - line 1 of the file: `Status: YYYY-MM-DD HH:MM closed`;
  - its entry in the nearest INDEX.md above it ends with ` · closed YYYY-MM-DD HH:MM`.
- Closing is itself a change: only with the user's OK, per document or per named list. Candidates to propose: a done plan or wave file, a review, an analysis or research file whose answer was given, a measurement report, a baseline's files, a superseded doc. Living docs and INDEX.md files are never closed.
- A dead path in a closed document is not fixed: the old → new map goes to `docs/INDEX.md` § Superseded.
- An approved change: exactly that change, by hand; both marks stay unless the user asks to re-stamp or reopen (remove both); the commit message names the approval.
