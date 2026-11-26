---
name: dp-split-skill
description: "Split ONE long Claude Code skill or slash command (body of 10,000 chars or more) into a small router plus parts loaded one at a time, so the procedure survives compaction and a resumed run reads only its current part. Six phases: inventory, design + owner gate, build, verify, review + stress, live proof. Moves text verbatim; rewrites nothing."
argument-hint: "<path to SKILL.md, command .md, or with --doc an imported .md> [--doc] [--new]"
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/check-split.py *), Bash("${CLAUDE_SKILL_DIR}/scripts/check-split.py" *)
---

# Split a skill or command into a router + parts

Skill dir: `${CLAUDE_SKILL_DIR}` · `<CS>` = `"${CLAUDE_SKILL_DIR}/scripts/check-split.py"` (run it directly; it prints JSON or one line per finding).
The line above still shows a variable, not a path → the skill dir is the dir of this SKILL.md.

## Input

```text
$ARGUMENTS
```

The target = the first path above; pass it to `<CS>` as given (a relative path is taken from the main worktree root, never from a cwd inside a worktree). Targets: a `SKILL.md`, a `.md` under a `commands/` dir, or with `--doc` a plain `.md` a target imports — `init` refuses anything else; a runner or pipeline prompt file is out of scope. `--new` = start over: abandon an unfinished work dir for it (the old dir stays on disk).

## Rules (every phase)

1. One target per run.
2. Verbatim: original text moves unchanged — no rewording, condensing, reordering inside a block, no fixes; the one exception is an owner-approved `@`-import → ref transform (phase 02 § 2). Condensing (`md-optimizer`) is a later, separate change, FORBIDDEN on a runner or pipeline prompt.
3. New text is glue only (`refs/router-template.md`); a glue line never repeats an original line.
4. Files — router, parts, refs, the part table, the state script — are written by `<CS> build` from `coverage.json`, never by hand; after the merge, a text edit follows the target repo's rule (dp-forge: `DPF-COMMAND-AUTHORING.md` R7).
5. The original stays intact until phase 06 passes: build in a worktree of the target's own repo when any project links it live — never in that checkout, never through a link; merge only after the proof. `00-original.md` in the work dir is the reference copy.
6. Pinned lines stay where their reader looks: frontmatter and substitution lines (phase 01 § 4) in the router; heading lines a parser or citation binds to as router index lines. An `@` line never sits in a part.
7. Parts never live under a `commands/` dir: each `.md` there registers a slash command.
8. Budgets: split only when the body is ≥ 10,000 chars · router: the whole file in bytes, plus every `@` import it keeps, ≤ 4,500 (hard 5,000) · each part or ref ≤ 12,000 bytes (hard 15,000 = the Read budget).
9. Owner gate (phase 02): a dpf path or local-model input; a router path or `/name` change; a machine-reader update; a run record; an import transform; a location marked owner decision. No owner present → stop at `pending-owner`.

## Phases

`phases/01-inventory.md` · `02-design.md` (ends at the owner gate) · `03-build.md` · `04-verify.md` · `05-review.md` · `06-prove.md`. `<CS> state` decides which is current: each phase's record in the work dir says `STATUS: done` — `02-approval.md` bound to the design hash, `<CS> verify` clean with every WARN `accepted:`, the review's `FINGERPRINT` current.

The work dir `init` makes: `<repo>/notes/tmp/split-<name>-<UTC stamp>/` when `<repo>/notes/tmp` exists, else `<repo>/docs/tmp/…`; `<repo>` = the main worktree of the cwd's repo; `state` also looks in the target's own repo. From a third repo: `<CS> state <target> --repo <that repo>` or `--workdir <wd>` — never `init` over it.

## Resume (fresh start, after a compaction, after an interruption)

1. Run `<CS> state <target>`. Its JSON names `workdir`, `phase`, `read` (the phase file), `fingerprint`, `design`, `reason`. Disk decides — never memory, never a summary.
2. Fresh start (this skill was just invoked; no summary of this run above) with `--new`, or a `stop` for `target changed since init` → `<CS> init <target> --new`; else `workdir: null` → `<CS> init <target>`; `--doc` in the input → pass it to `init` too; then state again.
3. Read only the `read` file with the Read tool, whole, in one call — again after a compaction, even when you remember it. Never another phase file, nor one already done.
4. A phase ends by writing its record, `STATUS:` on line 1; then run state again.
5. `stop` → report the reason. `complete` → report the `06-proof.md` summary; a new run needs `--new`. `state` or `init` exits non-zero → STOP, show its output; never guess a phase.
6. Re-entering a phase: a step whose output exists and passes its check is checked, not redone.

After a compaction the re-attach note says not to re-execute: these rules resume the run the summary names and start nothing.
