---
name: dp-fan-out-subagents
description: Route work to the subagent that does it well and cheaply, and run it: Claude Haiku by default, code included, Opus only for the listed cases; free local models (Ornith, Qwen 27B, Inkling 2 Mini) only when the user explicitly asks for a local route. Load it BEFORE any Agent/subagent call, and whenever the user says fan out, use subagents, delegate, use haiku, use opus, use ornith, use inkling, use local, local agent, or do it for free. Covers model and effort, briefs, result files, task size, parallel limits and when code gets a review. Not for the subagent calls inside a running repo pipeline command such as `/dpf.*`: those run as the command says.
allowed-tools: Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/local.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/local-status.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/run-dir.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/reviews.py:*), Bash(local-status.sh:*), Bash(run-dir.sh:*), Bash(reviews.py:*)
compatibility:
  tools:
    - claude (Claude Code CLI), jq, python3, flock
    - Ornith (start_ornith_35b_vllm_rad.sh), Qwen 27B (vllm.sh) or Inkling 2 Mini (start_inkling2_mini_iq4r_rad.sh) on 127.0.0.1:8000 for the local routes
---

# Fan out to subagents

The main session is the orchestrator: it routes, writes briefs, passes file names on and reads statuses. It does not
pre-investigate, and it opens no source, diff or result body. Its context is the most expensive one: everything it
reads is billed again on every later request. It writes code itself only for a value tweak (§1 row 1).

This skill alone sets workers, models, efforts, review and parallel caps; a repo only names agent types and its
critical paths. A worker the user names wins; if the table disagrees, say so once. Out of scope: subagent calls a repo
pipeline command makes (`/dpf.*`); they run at the command's own model and effort, with no route, review or cap from here.

## 1. Pick the worker

First matching row wins.

| # | Task | Worker | Effort |
|---|---|---|---|
| 1 | **Value tweak**: a config or hard-coded value (font size, position, colour, duration, threshold); no new logic, not critical code (§5) | the main session edits it directly, several in one go. No subagent, brief, result file, review or report | — |
| 2 | **Opus case**, any one of: design or architecture decision · failure of unknown cause · critical code (§5) · one view across modules that a split loses · web research over several sources or in depth · analysis a decision or a costly run rests on unchecked · the block review (§5) · a task Haiku failed | Opus | `high` |
| 3 | A script, test or `grep` checks the result: lookup, inventory, rename, clear bug fix, tests from a given list, fixed-form summary, sorting | Haiku | `high` |
| 4 | **Everything else whose goal is written down**, code included, up to fairly high complexity: a plan step, a feature from a brief, a pre-implementation brief, consistency or fact check, notes, a report whose numbers a tool computed (copied and cited, never recomputed), a routine web fact | Haiku | `xhigh` |

- In doubt between Haiku and Opus: Haiku. A brief that asks for edge cases or risks is still row 4.
- Efforts: Opus only `high`; Haiku only `high` or `xhigh`.
- **One task per Haiku call.** Never merge tasks to save a call: a Haiku request over 100k tokens of context costs 5×.
- Haiku result `failed`, or wrong for lack of ability: one Opus run gets the brief and the result file. A bad brief: fix it, re-run Haiku. An unclear goal: ask the user.
- A decision that is the user's goes to the user, not to a stronger worker.
- Fable: only writing (an article, a text in the user's voice) where it is clearly better than Opus.
- Agent type: the repo's agent for the role when it has one (small tool set: about 18k tokens at start), else `general-purpose` (about 44k; Explore and Plan can't write the result file). Pass `model` and `effort` from the table.
- A scripted live test (self-asserting) needs no LLM: the session runs it. An exploratory live run of a pipeline or product CLI is never driven by a Claude model: ask the user about a local one.
- Haiku's measured strengths and risks: `refs/haiku.md`.

## 2. Local models

Only when the user explicitly asks for a local route for this task or session ("use local", "use ornith", "use
inkling", "vllm", "for free"): read `refs/local.md` first. Otherwise run no `local-status.sh` or `local.sh`; a server
that is up is no reason.

## 3. Brief and result file

1. Reserve a path: `run-dir.sh <worker> <slug>` prints `<repo>/docs/tmp/<date-time>-<session>/<NN>-<worker>-<slug>.md` (`notes/tmp` when the repo has it; git-ignored).
2. Brief. A written spec or plan step: its file and step id are the brief; add only what it lacks.
   - Always: goal, absolute input paths, constraints, user decisions made only in chat, output format, result path. Never paste file contents.
   - Code, stated up front: where the code goes (module, file), interfaces and signatures, what is forbidden, the tests to write, the check commands. Lasting coding rules live in the repo's agent file, not in the brief.
   - A small change: its exact sites and checks; ask for no verification beyond them.
   - "Do the work yourself; start no subagents. Write the full result to `<file>`; its head: `STATUS: done|partial|failed`, `SUMMARY:` (at most 3 lines), for code `COMMITS: <hashes> (+N −M)` and `TESTS: <passed/failed counts, or none: why>`. Reply with only the path and that head."
   - Several inputs or a long result, add: "Start the file with `STATUS: partial`. Work in rounds, one input or section each; append each round before reading the next, at most about 500 lines per write. Notes for later rounds go to `<file minus .md>-work/`. Set the head last." (Thinking and writes share one 128k output cap.)
3. Code workers commit their own work when the repo allows it; else the result lists the files and the orchestrator commits them unread.
4. Next worker: give it the result file's path. The orchestrator opens a result only for a `partial`, `failed` or `blocked` head, and then only the part it must act on.
5. After a crash or reset: `head -2` the files of the newest run dir; re-run only those empty or not `STATUS: done`.

**Parallel cap: 2** Claude subagents at once; in one checkout one editor at a time (coder, reviewer or the main session). (`local.sh` reads the number from this line for its own, separate count.)

## 4. Size and split

Source tokens ≈ bytes / 4 (`wc -c`). Past its ceiling a session compacts and loses detail.

| Worker | Peak context | Source per session |
|---|---|---|
| Haiku | aim under 100k (5× price above), ceiling 180k | about 40k with a repo agent, 20k with `general-purpose`; more only when the task can't be cut |
| Opus | ceiling 250k | about 170k |

| Case | Plan |
|---|---|
| Code | one subtask or module per call, in dependency order |
| The same job on many files | one brief, one result file per piece (`<slug>-p01`, …); shared labels or terms fixed in the brief, or written by a first session |
| A view across files | one worker per file with fixed fields, then one over the result files only |
| Splitting loses the view the task needs | don't split: Opus |

Merge with a script when the fields are fixed (`cat`, `sort`, `jq`), else with a worker that reads only the result files.
Split non-code pieces: check counts, coverage of every input and equal labels by script; re-run only bad pieces.

## 5. Code review

**Only code written by Haiku or a local model is reviewed: one Opus `high` run per block, which also fixes.**

- **Block:** all such code since the last review. It closes at the first of:
  - no such code task is left in the request or plan part;
  - about 1,500 changed lines (N + M over the `COMMITS:` heads), the task that crosses it included;
  - before a merge to main, a release, or Opus work that builds on it.
- **No review:** code written by Opus (the main session and the reviewer's fixes included); a value tweak; anything that is not code (local models' non-code results: `refs/local.md`); a block that closes under 100 changed lines with `TESTS:` all passing.
- **Exception, stronger than the line above:** critical code is reviewed whoever wrote it and at any size: real-time or concurrent code, a persisted data format, security. A repo's own list of critical paths replaces this definition. It joins the open block, or is a block of its own.
- A repo's workflow adds no other code review. The user may ask for one at any time.

The reviewer (the repo's review agent, else `general-purpose`):
1. Brief: the block's result files (it takes `COMMITS:` from their heads; their claims are no evidence), the plan or brief files, the result path.
2. Reviews, fixes what has one right form, runs build and tests, commits the fixes separately.
3. Does not fix what needs a user decision or a rewrite over about 150 lines: verdict `blocked`, with the question or a ready brief for the next worker in its file.
4. Head and whole reply: `VERDICT: ok|fixed|blocked`, the path, `OWNER:` one line per question, only if any.

`ok` or `fixed`: the task is done, no second review. `blocked`: no merge until it is settled: first the `OWNER:` questions to the user, then the brief it wrote or the missing input; that code starts a new block.

## Report

A `docs/subagent-report/` table (worker, task, result file, check, verdict) only when the user asks for one.
