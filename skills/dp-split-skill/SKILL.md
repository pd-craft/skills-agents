---
name: dp-split-skill
description: "Split ONE long Claude Code skill or slash command (body of 10,000 chars or more) into a small router plus parts loaded one at a time, so the procedure survives compaction and a resumed run reads only its current part. Six phases: inventory, design + owner gate, build, verify, review + stress, live proof. Moves text verbatim; rewrites nothing."
argument-hint: "<path to SKILL.md or command .md> [--new]"
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/check-split.py *)
---

# Split a skill or command into a router + parts

Skill dir: `${CLAUDE_SKILL_DIR}` · `<CS>` = `${CLAUDE_SKILL_DIR}/scripts/check-split.py` (run it directly; it prints JSON or one line per finding).
The line above still shows a variable, not a path (the skill was not loaded by Claude Code, e.g. not linked) → the skill dir is the dir of this SKILL.md.

## Input

```text
$ARGUMENTS
```

The target = the first path above; pass it to `<CS>` as given (a relative path is taken from the main worktree root, never from a cwd inside a worktree). Targets: a `SKILL.md` or a `.md` under a `commands/` dir — `init` refuses anything else; a runner or pipeline prompt file is out of scope. `--new` = start over: abandon an unfinished work dir for it (the old dir stays on disk).

## Rules (every phase)

1. One target per run.
2. Verbatim: original text moves unchanged — no rewording, condensing, reordering inside a block, no fixes. Condensing (`md-optimizer`) is a later, separate change, and FORBIDDEN on a runner or pipeline prompt.
3. New text is glue only: router sections, part header and footer, pointers (`refs/router-template.md`). A glue line never repeats an original line.
4. Files are written by `<CS> build` from `coverage.json`, never typed or pasted by hand.
5. The original stays intact until phase 06 passes: build in a worktree of the target's own repo when any project links it live — never in that checkout, never through a link; merge only after the proof. `00-original.md` in the work dir is the reference copy.
6. Pinned lines stay where their reader looks: frontmatter and substitution lines (the argument, skill-variable and shell-injection forms of phase 01 § 4) in the router — they expand only in the invoked file; heading lines a parser or citation binds to as router index lines.
7. Parts never live under a `commands/` dir: each `.md` there registers a slash command.
8. Budgets: split only when the body is ≥ 10,000 chars · router body ≤ 6,000 chars (hard 8,000) · each part or ref ≤ 12,000 bytes (hard 15,000 = the Read budget).
9. Owner gate (phase 02): the target is on a dpf path or local-model input; the router path or the `/name` changes; a machine reader needs an update; a new on-disk record; a location row marked owner decision. A session with no owner present stops there (`pending-owner`).

## Phases

| Phase | Read (one at a time) | Done when — `<CS> state` checks |
|---|---|---|
| 01 Inventory | `phases/01-inventory.md` | `01-inventory.md` `STATUS: done` (`VERDICT: no-split` → stop) |
| 02 Design + owner gate | `phases/02-design.md` | `02-design.md` `STATUS: done`; `02-approval.md` `STATUS: approved` or `not-required`, its `DESIGN` = state's `design` (ends at the owner gate: no owner → stop at `pending-owner`) |
| 03 Build | `phases/03-build.md` | `03-build.md` `STATUS: done`, its `DESIGN` current, and `coverage.json` present |
| 04 Verify | `phases/04-verify.md` | `<CS> verify` exits 0 and each WARN has an `accepted:` line in `04-verify.txt` (state re-runs verify) |
| 05 Review + stress | `phases/05-review.md` | `05-review.md` `STATUS: done`, its `FINGERPRINT` current |
| 06 Live proof + land | `phases/06-prove.md` | `06-proof.md` `STATUS: done` — final, the run is complete |

Paths are relative to the skill dir. Records live in the work dir `init` makes: `<repo>/notes/tmp/split-<name>-<UTC stamp>/` when `<repo>/notes/tmp` exists, else `<repo>/docs/tmp/…`; `<repo>` = the main worktree of the cwd's repo; `state` also looks in the target's own repo. A run started from a third repo: `<CS> state <target> --repo <that repo>` or `--workdir <wd>` — never `init` over it.

## Resume (fresh start, after a compaction, after an interruption)

1. Run `<CS> state <target>`. Its JSON names `workdir`, `phase`, `read` (the phase file), `fingerprint`, `design`, `reason`. Disk decides — never memory, never a summary.
2. Fresh start (this skill was just invoked; no summary of this run sits above) and `--new` in the input → `<CS> init <target> --new`, then state again. Otherwise `workdir: null` → `<CS> init <target>`, then state again.
3. Read only the `read` file, whole, in one Read call. Never read another phase file, nor one already done.
4. A phase ends by writing its record, `STATUS:` on line 1; then run state again.
5. `stop` → report the reason (it names the way out). `complete` → report the `06-proof.md` summary; a new run of the same target needs `--new`. `state` or `init` exits non-zero → STOP and show its output; never guess a phase.
6. Re-entering a phase (a compaction, a redesign, a fix loop): a step whose output exists and passes its check is checked, not redone — an existing worktree, branch, glue file or result file is reused.

After a compaction this router is in context whole; the summary is no evidence. The re-attach note above it says not to re-execute: these rules resume the run in progress the summary names; they start nothing — a fresh start needs `/dp-split-skill` typed now. First action: `<CS> state <target>`. Re-read the current phase file even when you remember it.

## Files

| Path | Holds |
|---|---|
| `phases/01-inventory.md` … `06-prove.md` | one phase each |
| `refs/router-template.md` | the glue a split may add — phases 02–03 |
| `refs/scenarios.md` | resume scenarios for fresh readers — phases 02, 05 |
| `scripts/check-split.py` | `init` · `state` · `refs` · `build` · `verify` · `trace` (Python 3 stdlib); `<CS> <cmd> --help` |
