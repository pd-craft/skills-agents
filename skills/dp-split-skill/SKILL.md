---
name: dp-split-skill
description: "Split ONE long Claude Code skill or slash command (body of 10,000 chars or more) into a small router plus parts loaded one at a time, so the procedure survives compaction and a resumed run reads only its current part. Six phases: inventory, design + owner gate, build, verify, review + stress, live proof. Moves text verbatim; rewrites nothing."
argument-hint: "<path to SKILL.md or command .md> [--new]"
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/check-split.py *)
---

# Split a skill or command into a router + parts

Skill dir: `${CLAUDE_SKILL_DIR}` · `<CS>` = `${CLAUDE_SKILL_DIR}/scripts/check-split.py` (run it directly; it prints JSON or one line per finding).

## Input

```text
$ARGUMENTS
```

The target = the first path above. `--new` = abandon an unfinished work dir for it and start over (the old dir stays on disk).

## Rules (every phase)

1. One target per run.
2. Verbatim: original text moves unchanged — no rewording, condensing, reordering inside a block, no fixes. Condensing (`md-optimizer`) is a later, separate change, and FORBIDDEN on a runner or pipeline prompt.
3. New text is glue only: router sections, part header and footer, pointers (`refs/router-template.md`). A glue line never repeats an original line.
4. Files are written by `<CS> build` from `coverage.json`, never typed or pasted by hand.
5. The original stays intact until phase 06 passes: build on a branch or worktree when any project links the target live; merge only after the proof. `00-original.md` in the work dir is the reference copy.
6. Pinned lines stay where their reader looks: frontmatter, substitution lines (`$ARGUMENTS`, `$N`, `${CLAUDE_…}`, `` !`…` ``) in the router — they expand only in the invoked file; heading lines a parser or citation binds to as router index lines.
7. Parts never live under a `commands/` dir: each `.md` there registers a slash command.
8. Budgets: split only when the body is ≥ 10,000 chars · router body ≤ 6,000 chars (hard 8,000) · each part or ref ≤ 12,000 bytes (hard 15,000 = the Read budget).
9. Owner gate (phase 02): the target is on a dpf path or local-model input, or the router path, the `/name`, a machine reader or a new on-disk record changes. A session with no owner present stops there.

## Phases

| Phase | Read (one at a time) | Done when — `<CS> state` checks |
|---|---|---|
| 01 Inventory | `phases/01-inventory.md` | `01-inventory.md` `STATUS: done` (`VERDICT: no-split` → stop) |
| 02 Design + owner gate | `phases/02-design.md` | `02-design.md` `STATUS: done` and `02-approval.md` `STATUS: approved` or `not-required` |
| 03 Build | `phases/03-build.md` | `03-build.md` `STATUS: done` and `coverage.json` present |
| 04 Verify | `phases/04-verify.md` | `<CS> verify` exits 0 (state re-runs it) |
| 05 Review + stress | `phases/05-review.md` | `05-review.md` `STATUS: done`, its `FINGERPRINT` current |
| 06 Live proof + land | `phases/06-prove.md` | `06-proof.md` `STATUS: done` — final, the run is complete |

Paths are relative to the skill dir; records live in the work dir (`<repo>/docs/tmp/split-<name>-<stamp>/`, `notes/tmp` when the repo has one).

## Resume (fresh start, after a compaction, after an interruption)

1. Run `<CS> state <target>`. Its JSON names `workdir`, `phase`, `read` (the phase file), `fingerprint`, `reason`. Disk decides — never memory, never a summary.
2. `workdir: null` → `<CS> init <target>` (with `--new` when the input has it), then state again.
3. Read only the `read` file, whole, in one Read call. Never read another phase file, nor one already done.
4. A phase ends by writing its record, `STATUS:` on line 1; then run state again.
5. `stop` → report the reason. `complete` → report the `06-proof.md` summary. `state` exits non-zero → STOP and show its output; never guess a phase.

After a compaction this router is in context whole; the summary is no evidence. First action: `<CS> state <target>`. Re-read the current phase file even when you remember it.

## Files

| Path | Holds |
|---|---|
| `phases/01-inventory.md` … `06-prove.md` | one phase each |
| `refs/router-template.md` | the glue a split may add — phases 02–03 |
| `refs/scenarios.md` | resume scenarios for fresh readers — phase 05 |
| `scripts/check-split.py` | `init` · `state` · `refs` · `build` · `verify` · `trace` (Python 3 stdlib); `<CS> <cmd> --help` |
