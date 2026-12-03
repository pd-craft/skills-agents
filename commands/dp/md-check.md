---
name: md-check
description: "Check a change set of md files (named files or the staged set; a delete or rename counts) for six properties — LLM-condensed, consistent, no logical gap, edge cases stated, no broken incoming reference, minimal — plus a fresh-context reader stress test. Prints `md check: pass` or a findings table; rewrites nothing."
argument-hint: "[--draft] [<file>...] [--for <request>]"
disable-model-invocation: true
---

# md Check

Holds a change set of `.md` files against six checks and a fresh-reader stress test. Reports only: MUST NOT edit, stage, rename or delete any file. Which changes must pass it is the calling project's rule; this command binds no file by itself.

## Input

```text
$ARGUMENTS
```

| Argument | Meaning |
|---|---|
| `<file>...` | the change set; a deleted path named here is a change |
| none | the staged set: every `.md` in `git diff --cached --name-status -M` |
| `--draft` | each named file's new text is a rewrite the caller holds in this session, not yet written; change = on-disk text → draft. For a diff the draft goes into a scratch file outside the project |
| `--for <request>` | the task the change answers (check 6); absent → the task in this session's context; neither, and a file in the set runs check 6 → one finding `request unknown` (File:line `—`, check 6) and check 6 is skipped |

| Case | Outcome |
|---|---|
| No changed `.md` in the set (clean, or draft = disk) | print `md check: no md change`; stop |
| `--draft` with no file | abort: `Usage: /dp:md-check [--draft] [<file>...] [--for <request>]` |
| Non-`.md` file named | skipped |
| Named `.md` path absent, not deleted since HEAD and not a `--draft` | abort: `md check: <path> not found` |
| Run outside a git repo | named files only, each as New; no file named → abort with the usage line above |
| File over the read budget | read the `grep -n '^#'` outline and the changed hunks (the Status row's diff command with `-U30` for `-U0`), then sections by offset; size alone is no finding |

Per file, `D` = the file's own repo dir, a linked dir included: `D=$(dirname "$(realpath -m <f>)")`; a dir that no longer exists → its nearest existing parent.

| Status | Change | Runs |
|---|---|---|
| New or untracked (`--draft`: no file on disk) | whole file | checks 1–6, stress |
| Modified | lines of `git -C "$D" diff HEAD -U0 -- "$(realpath -m <f>)"` (staged run: `--cached`; draft: `diff -U0` of disk and draft) | checks 1–6, stress |
| Deleted | its path and every heading it had (`git show HEAD:<its repo-relative path> \| grep '^#'`, run in its repo) | check 5 |
| Renamed | old path as deleted; new path: its lines changed against the old (`git -C "$D" diff HEAD -M -U0 -- <old> <new>`, both paths absolute; staged run: `--cached`) | check 5 on the old; checks 1–6, stress on the new |

Checks 1–4 and 6 judge the changed lines only. Check 5 and the stress test cite any line the change made wrong; a defect that traces only to unchanged lines is no finding.

## Checks

Standard: the project's md standard, when present (e.g. `claude-artifacts/standards/MARKDOWN-AUTHORING.md`), adds its rules to checks 1–2; this table always runs.

| # | Check | How | Finding when |
|---|---|---|---|
| 1 | LLM-condensed | the patterns of `md-optimizer.md` (this dir) § 2a. Verbosity Detection and § 2d. Keyword Consistency; command K | prose where a table or list fits · a sentence restates another · filler · a rule keyword other than `MUST` / `MUST NOT` / `FORBIDDEN` (quotes, code, external systems excepted; skipped when the project's instructions set another keyword style) |
| 2 | Consistent | per new term or rule noun: command T, then read each hit | one thing under two names · a rule a hit contradicts · heading, list or table style unlike the rest of the file |
| 3 | No logical gap | each trigger (`if`, `when`, `→`) → its action; each path, `@file`, `§` and command or skill name → commands P and S | a trigger with no action · a reference that does not resolve |
| 4 | Edge cases | per changed rule: the empty case, the missing-file case, the case where two rules apply | a case the rule can meet with no stated outcome; a case that cannot arise → n/a |
| 5 | No side effect | per removed or renamed heading (command H) and per deleted or renamed path: command I on the heading text, or on the path's repo-relative form, its basename, and its basename without `.md` (a command or skill is cited as `/dp:<name>`) | an incoming reference that no longer resolves or now means something else |
| 6 | Minimal | each added line ↔ the request; its distinctive phrase → command T | a line that serves no part of the request · text another file already holds |

```bash
grep -nE '\b(NEVER|ALWAYS|Do NOT|Don.t|REQUIRED|PROHIBITED|should not)\b' <f>   # K
git grep -nF '<term>' -- '*.md'          # T; outside git: grep -rnF '<term>' --include='*.md' .
test -e '<path>'                         # P: resolves when it exists from the project root (the session's), from the file's own repo root, or from the file's dir
grep -nE '^#+ .*<heading>' '<target>'    # S: a § with no file → the same file
<the Modified or Renamed row's diff of <f>> | grep -E '^-#+ '   # H: removed or renamed headings
git grep -nF '<name>'; git -C "$D" grep -nF '<name>' -- ':/'   # I: the project and, for a linked file, its own repo from its root
```

## Stress test

One read-only subagent with a fresh context — the worker per the project's subagent routing rule, if any — reads the changed files and opens what they reference as it needs.

| Item | Rule |
|---|---|
| Brief | the changed files' paths (drafts as text) and, per modified file, its changed sections (heading or line range). MUST NOT hold the diff, the request or an expected answer |
| Tasks | derived by the reader: decisions an agent holding only that file must make, each answered by a changed section. Source per file: its `LLM-PRIMARY` line → frontmatter `description` → H1 + first paragraph; none → finding `no purpose line` (check 3), tasks from its headings |
| Count | 1 file: 3–5 · 2 files: 3–4 each · 3–8 files: 8 in all, ≥ 1 per file, the rest by changed-line count · > 8 files: 8 in all, one each for the 8 files with the most changed lines · deleted files: none |
| Cases | one edge case (empty or missing input) and one conflict case (two rules apply) among a file's tasks when it has ≥ 3, else once per change set |
| Report | per task: the answer with `file:line`; every place it stalled, guessed, found two answers or followed a dead reference |

Each stall, guess, double answer or dead reference → a finding, check `stress`.

## dpf path

A file the project's instructions put on a dpf path (e.g. a `CLAUDE.md` rule), local-model input included: the check reports as for any file; a Proposal MUST NOT move text between a Claude-read file and local-model input, nor delete one copy and point at the other. A check-6 duplicate across that line stays a finding; its Proposal is `owner decides`.

## Output

No finding → exactly `md check: pass`. Else only this table:

| # | File:line | Check | Finding | Proposal |
|---|---|---|---|---|
| 1 | `<path>:<line>` | 1–6 or `stress` | what fails, quoted | the smallest fix |
