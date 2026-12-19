---
name: dp-fan-out-subagents
description: Route work to the subagent that does it well, and run it — Claude Haiku or Opus by default; free local Ornith, Qwen 27B or Inkling 2 Mini (vLLM) only when the user explicitly asks for a local route. Load it BEFORE any Agent/subagent call, and whenever the user says fan out, use subagents, delegate, use ornith, use inkling, use haiku, use local, local agent, or do it for free. Covers which model and effort fit, the local server state, session size and splitting, result files, parallel limits and the temporary review counts. Not for the subagent calls inside a running repo pipeline command such as `/dpf.*`: those run as the command says.
allowed-tools: Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/local.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/local-status.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/run-dir.sh:*), Bash(/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents/scripts/reviews.py:*), Bash(local-status.sh:*), Bash(run-dir.sh:*), Bash(reviews.py:*)
compatibility:
  tools:
    - claude (Claude Code CLI), jq, python3, flock
    - Ornith (start_ornith_35b_vllm_rad.sh), Qwen 27B (vllm.sh) or Inkling 2 Mini (start_inkling2_mini_iq4r_rad.sh) on 127.0.0.1:8000 for the local routes
---

# Fan out to subagents

`S=/home/dev/work/dippe/skills-agents/skills/dp-fan-out-subagents`

`run-dir.sh`, `local-status.sh` and `reviews.py` are on PATH (symlinks in `~/.local/bin` to `<S>/scripts/`); call them by bare name. `local.sh` is not (it finds this file from its own dir): call it as `$S/scripts/local.sh`.

For delegated work the main session is the orchestrator: it routes, writes briefs and reads result-file summaries.
It doesn't pre-investigate or read the source material; the worker reads its inputs and writes a file.
Out of scope: the subagent calls a repo pipeline command makes while it runs (`/dpf.specify`, `/dpf.plan`, `/dpf.tasks`, `/dpf.implement`, `/dpf.phase` and the like). They are the product's: each runs at the model and effort the command or its agent file sets, and this skill adds no route, local model, review pass or parallel cap to them.
This skill is the only place that sets workers, models, efforts and parallel caps; repo files don't (a repo's selection
guide only names agent types). A worker the user names wins; if the table disagrees, say so once.

## 1. Pick the worker

**Default: the row's Claude worker (Haiku or Opus).** A local model (vLLM: Ornith, Qwen 27B, Inkling) only when the
user explicitly asks for a local route for this task or session ("use local", "use ornith", "use inkling", "vllm",
"do it for free"); a server that is up is no reason to use it. Without that request: no `local-status.sh`, no
`local.sh`, and the Local column, §2 and the local parts of §3–§5 don't apply. The user says no local for the session →
the same for the rest of it.

With a local request: local models are free (the GPU, no token bill); Claude bills every token. **One local model runs at a time** (each
fills the card): route by what is up, never switch servers to fit a task.

| Local model | `local-status.sh` label | `local.sh --model` | Takes |
|---|---|---|---|
| Ornith | `rad-ornith` | `ornith` | the Checkable row |
| **The local coder**: Qwen 27B, or Inkling 2 Mini (owner 2026-11-27: in the 27B's place, quality under test) | `sly-27b`, `rad-27b` · `rad-inkling` | `27b` · `inkling` | every row with a local worker below |

**With a local request, a row's local worker takes it while that model is up**: the task waits in the local queue (§3 cap) and never moves to
Claude because `local.sh`'s slots are busy. The row's Claude worker takes it only when no local worker of that row is
up, or work outside `local.sh` uses the server (§2).
Free still costs review tokens (§5) and the GPU: no benchmark beside a local run.

Classify the task by the Task column, then take the row's worker:

| Row | Task | Local (user request only) | Claude (default) | Effort |
|---|---|---|---|---|
| Checkable | A script, test or `grep` checks the result: lookups outside the web, JSON/log questions, code inventory, writing tests from a given list, renames, a clear bug fix, fixed-form summaries or notes, grouping, splitting or sorting documents | Ornith or the coder, whichever is up | Haiku | `high` |
| Focused | One task, module or document set, its goal known, judgement or completeness no script checks: a pre-implementation brief (refine: sites, patterns, tests, risks), a plan row re-checked against the tree, connections, consistency, logical gaps; every path, config value or incident; a fact-check of a document against its sources (values, their conditions, the same quantity in several places, whether a claim is in the source; owner 2026-12-04: Haiku compares values better than Opus); retyping; notes across many documents; a report, baseline or Log draft whose numbers a tool already computed (key tables, summaries, run files: copied and cited, never computed; owner 2026-12-19: Haiku drafted a measurement report and baseline update right); a small, clearly specified code change (one file or module) | the coder | Haiku | `xhigh`; `max` for one file or module that needs serious thinking |
| Simple web | One routine source, a fact or a page | — | Haiku | `xhigh` |
| Implementation | Agentic coding from a brief or a clear spec: one or a few tasks, TDD against a given test list | the coder | Opus | `high` |
| Opus | Any one of: a code review or grading (§5) · web research over several sources, or asked in depth · a failure whose cause is unknown · a design decision (architecture, module boundary, new mechanism) · code whose edge cases must be found, not given (parser, concurrency, security, state machine) · one view across modules that a per-module split (§4) loses · a blocker on the critical path, or analysis a token-heavy run (pipeline, benchmark, runner) acts on unreviewed | — | Opus | `high` |

- **The criteria decide, not the brief's words**: a brief that asks one task's edge cases, failure modes or risks is
  Focused; a risk that needs a decision goes to the user, not to a stronger worker. A real tie (two rows' criteria
  hold) → the stronger row: a weak result costs more to review and fix than the price gap.
- A task bigger than one file or module, or mixing rows: split per file or per row (§4); a split that loses the view
  the task needs → Opus.
- Fable: only for writing (an article, a text in the owner's voice) where the result will be clearly better than Opus's; never for lookups, checks or reviews (owner 2026-12-04).
- Haiku: never below `high`; `max` only where its row says. On dependency research `max` cost 3× `xhigh` and scored
  lower (prompts past 100k bill 5×); a 4-file, 844-line job at `max` thought past the 128k output cap and wrote nothing.
- Local run: the row's profile, `read` for lookups and notes, `data` for counts and JSON, `code` or `--agent <type>`
  for code (§3). The local route has no web tools.
- **Live run tests** (a repo's pipeline, runner or product CLI run against the model) are never driven by Opus, Sonnet
  or Haiku. A scripted test (self-asserting, the repo's testing guide) needs no LLM: the session runs it. Only an
  exploratory run, and only on the user's local request (else ask), goes to the local model via `local.sh`, with a fixed driver script and only that script allowed
  (`--allowedTools "Bash(<driver>:*)"`); the repo's testing guide sets how the driver signals processes.
- Claude workers use `subagent_type: general-purpose` (Explore and Plan can't write the result file). A repo's selection guide picks the agent type for its roles: use that type with the model and effort from this table; on a local model, `local.sh --agent <type>`. Repo pipelines (e.g. `/dpf.*`) are out of scope (above).
- If this session itself runs on a local model, `opus`, `sonnet` and `haiku` map to it or fail with `model_not_found`: use `local.sh` or work inline, don't retry, and skip the reviews.
- Details: Ornith `refs/ornith.md` (fit, limits, checks, tested briefs in `refs/briefs/`), Haiku `refs/haiku.md`, the local coder `refs/local-27b.md`.

## 2. Local server

Before a local route, run `local-status.sh` and show its line to the user. Never start, stop or switch a server without the user's yes.
Server labels: `sly-27b` (the 27B on Sly), `rad-27b` (the 27B IQ4 on radiance), `rad-inkling` (Inkling 2 Mini on radiance), `rad-ornith` (Ornith on radiance), `other (<served name>)`, `none`.

| State | Action |
|---|---|
| The row's local worker is up, and no work outside `local.sh` uses the server | Run; when the slots are full (this session's runs or other sessions'), `local.sh` waits for one: queue, never switch to Claude |
| Other work uses the server: `vllm` shows requests but no run is listed as via local.sh, or headless runs not via local.sh are listed (a pipeline, a benchmark) | Add no local run and no agent that polls the server: use the row's Claude worker, or ask |
| Nothing up | Ask: start a local model, or use the row's Claude worker |
| Ornith is up and the row's local worker is the coder (Focused, Implementation) | Use the row's Claude worker; leave the server as it is |
| `other (<served name>)` on :8000, another GPU engine, or a benchmark run | Ask before starting anything: the starters unload llama-swap and refuse when VRAM is short |

The session's focus picks the local model to start: agentic coding → the local coder (the user picks the 27B or Inkling), bulk text and data → Ornith. Ask once if unclear, then keep the answer for the session.
Ornith: `/home/dev/work/dp-craft/amd/stack/serve/radiance/start_ornith_35b_vllm_rad.sh start|stop` (about 45 s, fills the card).
27B: `/home/dev/.config/claude/local_vllm_direct/vllm.sh serve|stop` (`serve` boots the server only, about 3–5 min; `start` also opens a Claude session).
Inkling: `/home/dev/work/dp-craft/amd/stack/serve/radiance/start_inkling2_mini_iq4r_rad.sh serve|stop` (`serve`: server only; `start` also opens a Claude session).

## 3. Brief and result file

Every worker writes a result file, so a crash or reset loses no finished work.

1. Reserve a path: `run-dir.sh <worker> <slug>` prints `<repo>/docs/tmp/<date-time>-<session>/<NN>-<worker>-<slug>.md` (`<repo>`: where the session started; `notes/tmp` instead when the repo has it; the dir ignores itself in git).
2. Brief: goal, absolute input paths, constraints, output format, and: "Write the full result to `<file>`. Start it with `STATUS: done|partial|failed` and `SUMMARY:` (at most 3 lines). Do the work yourself; start no subagents. Reply with only the path and the summary." A Claude worker with several inputs or a long result also gets: "Work in rounds, one input or one section each. Start `<file>` with `STATUS: partial`; after each round append its result (`cat >> <file> <<'EOF'` or Edit) before reading the next input, at most about 20k tokens (about 500 lines) per write. Notes later rounds need go to `<file minus .md>-work/`: read them back, don't carry them in mind. Set `STATUS` and `SUMMARY` last." Why: the thinking and the writes of one response share one output cap (128k); a worker that plans the whole result before its first write can hit it and write nothing. Workers read their inputs; never paste file contents into a brief. A local brief names the tools its profile offers (`local.sh` header) and says no other exists: unnamed, Inkling called an unoffered `Bash` and returned the raw call as its result (2026-11-27). A small change names its exact sites and checks; ask for no verification beyond them (an unasked "prove it live" cost one 28-line Haiku edit 185k tokens).
3. Run:
   - Local: `$S/scripts/local.sh --model ornith|27b|inkling --profile read|data|code --out <file> "<brief>"` (Bash; `run_in_background` if over about 2 min; `cd` into the repo for `code`). A repo's agent type: `--agent <name>` in place of `--profile` (`refs/local-27b.md`).
   - Claude: Agent tool, `model` and `effort` from the table.
4. Read `head -5` of a result, and beyond it only the parts you must act on (questions, gaps). Hand bulk content to another subagent.
5. After a crash or reset: `head -2` the run dir's files (newest dir: `ls -t <repo>/docs/tmp`, or `<repo>/notes/tmp`) and re-run only those that are empty or not `STATUS: done`.

**Parallel cap: 2** — at most this many Claude subagents and this many local runs at once (the local coder: 1, its server runs
one sequence). This line is the only place that sets it: `local.sh` reads the number from here and enforces it across
sessions. The two counts are separate: Claude slots run Claude-row tasks beside the local runs, never queued local work.

## 4. Size and split

Measure before writing briefs: source tokens ≈ bytes / 4 (`wc -c <files>`; a directory:
`find <dir> -type f -name '*.md' -exec cat {} + | wc -c`). Every session stays under its worker's ceiling: past it the
session compacts and loses detail.

| Worker | Ceiling (peak context) | Source per session |
|---|---|---|
| Ornith, the local coder, Haiku | 180k | About 100k, or the task's lower limit (`refs/ornith.md`). Haiku `max`: one file or module |
| Opus | 250k | About 170k: a new session re-reads its files, and that costs more here than a bigger context |

The rest, about 80k, is for the system prompt, reasoning, tool output and the result. `local.sh` logs each run's peak
context and marks a run that compacted `STATUS: partial`: re-run it in smaller pieces.

Split by what the task needs, not only by size. Common cases:

| Case | Plan |
|---|---|
| The same job on many files, no view across them: summaries, notes, inventories, JSON or log questions | The §1 worker (Ornith for its rows only with a local request), one file per session; batch small files up to about 100k per session. A file over the limit: cut it at its `## ` sections or time windows, or use a brief that greps it (`log`) |
| Results must line up across sessions: same labels, terms, format | Fix them in the brief. If they come from the material, a first session writes a shared file (label list, glossary) that every later session reads. Or keep the job in one session if it fits |
| A view across files: duplicates, conflicts, grouping, consistency | Two passes: the §1 worker per file with fixed fields (a detailed summary already shows most duplicates), then Haiku `xhigh` or Opus over the result files only; over budget, merge them in groups first |
| Code and thinking tasks: bug fix, implementation, investigation | Split by subtask, not size: one module per call. If it can't be cut without losing the view it needs, move up a row instead |

Anything else: plan it. Ask what each session must know from the others and what splitting loses; if that is a lot,
don't split.

Running a split job:
1. One result file per piece (`run-dir.sh <worker> <slug>-p01`, `-p02`, …), the same brief and fields for each.
2. Independent pieces run in parallel up to the cap; the rest queue. Local queue: one background loop per slot (Ornith 2,
   the local coder 1), each running its pieces one after another; `local.sh` also holds any extra run until a slot frees. A piece
   that needs an earlier one runs after it and reads a short carry file (the shared list), not the earlier results.
3. Check each piece, then merge: a script when the fields are fixed (`cat`, `sort`, `jq`), else a worker that reads only
   the result files. Re-run only the pieces that are not `STATUS: done`.

## 5. Review (temporary, until the user drops it)

Every code review is Opus `high`.
Haiku never reviews code; it reviews only local workers' non-code results.

| Worker | Reviewer | Effort | Dropped for tasks |
|---|---|---|---|
| Ornith or the local coder, non-code result (`read` or `data` profile) | Haiku | `xhigh` | — |
| Ornith or the local coder, complex code result (`code` profile or `--agent`) | none per task: one final review covers them | — | — |
| local coder complex code result (`code` profile or `--agent`) | Opus | `xhigh`| — |
| Haiku, code change or Focused analysis (§1) | none per task: one final review covers them | — | a pre-implementation brief (refine): its writer's failing-first tests, the orchestrator's diff check and the final review cover it (owner 2026-11-27) |
| Opus | none per task: one final review covers them | — | all |

One final Opus `high` review over the combined changes (the session's or the plan range's, e.g. `dp-session-code-review` or
`dp-range-review`) covers them. A repo's per-row or per-batch review applies to local-model output only; Opus 
rows go to that final review. Ideas for later: `IDEAS.md`.

**Split jobs (§4) whose pieces share one brief:** review a sample, 1 piece in 5 and at least one: the largest, plus any
piece that needed a re-run. Each review gets one piece's brief, sources and result, so it fits one session. On a `major`,
review the other pieces too: they ran the same brief. Nothing reviews the whole against all the sources; it wouldn't fit,
which is why the job was split. The whole gets the free checks (every input in a piece, counts add up, the same labels
in every piece), and a merge or cross-file pass done by a worker is a result of its own, reviewed by its row. Pieces with
different briefs (code subtasks) are separate tasks: each one is reviewed.

1. Run the free check first (`refs/ornith.md`: script, test, `grep`, count). If it fails, re-run or fix before reviewing.
2. The reviewer gets the brief, the source paths and the result file, and writes `<result minus .md>-review.md`
   starting with `VERDICT: ok|minor|major` (ok: nothing to change; minor: fixes that change no conclusion;
   major: a wrong or missing item that changes a decision), then `ISSUES:` with line references. Reviews are not reviewed.
3. Log it: `reviews.py add --worker ornith|27b|inkling|haiku --reviewer haiku|opus --task <brief tag or short class> --tokens <source bytes / 4> --review-tokens <the reviewer's subagent_tokens> --result <file> --review <file>` (for a Haiku worker add `--worker-tokens`).
4. Pass any `NOTICE:` line to the user. On `major`, the reviewer's model fixes the result from the review file.

`reviews.py status` shows the counts. To drop a review for some tasks, list them in its row; to drop it fully, delete the row.

## Report

Save into docs/subagent-report as a table which worker did what, the result file, how it was checked, and the final or immediate review verdict, successful/partial/failed. 
