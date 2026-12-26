# Local models (only on the user's request)

Free (the GPU, no token bill), but their results still cost checking; no benchmark beside a local run. **One local model
runs at a time**: route by what is up, never switch servers to fit a task. The user says no local: back to Claude for the
rest of the session.

## Worker

`<skill>` is the skill directory (SKILL.md names it); call `<skill>/scripts/local.sh` by that path (it finds SKILL.md from its own dir).
`<amd>` is the R9700 repo: `<skill>/scripts/amd-repo.sh` prints its path (it looks beside the skills-agents checkout; `AMD_REPO` overrides).

| Local model | `local-status.sh` label | `local.sh --model` | Takes (SKILL.md §1) |
|---|---|---|---|
| Ornith | `rad-ornith` | `ornith` | row 3 |
| **The local coder**: Qwen 27B, or Inkling 2 Mini (in its place, quality under test) | `sly-27b`, `rad-27b` · `rad-inkling` | `27b` · `inkling` | rows 3 and 4, except web |

- While that model is up it takes its rows: a task waits in the local queue and never moves to Claude because the slots are busy. The Claude worker takes it only when no local worker of the row is up, or work outside `local.sh` uses the server.
- Row 2 stays with Opus. The local route has no web tools.
- An exploratory live run of a repo's pipeline or CLI: a fixed driver script, only that script allowed (`--allowedTools "Bash(<driver>:*)"`).
- If this session itself runs on a local model, `opus`, `sonnet` and `haiku` map to it or fail with `model_not_found`: use `local.sh` or work inline, don't retry, skip the reviews.
- Details: `ornith.md` (fit, limits, checks, briefs in `briefs/`), `local-27b.md`.

## Server

Before a local route, run `local-status.sh` and show its line to the user. Never start, stop or switch a server without the user's yes.
Server labels: `sly-27b` (the 27B on Sly), `rad-27b` (the 27B IQ4 on radiance), `rad-inkling` (Inkling 2 Mini on radiance), `rad-ornith` (Ornith on radiance), `other (<served name>)`, `none`.

| State | Action |
|---|---|
| The task's local worker is up, and no work outside `local.sh` uses the server | Run; when the slots are full (this session's runs or other sessions'), `local.sh` waits for one: queue, never switch to Claude |
| Other work uses the server: `vllm` shows requests but no run is listed as via local.sh, or headless runs not via local.sh are listed (a pipeline, a benchmark) | Add no local run and no agent that polls the server: use the Claude worker of SKILL.md §1, or ask |
| Nothing up | Ask: start a local model, or use the Claude worker of SKILL.md §1 |
| Ornith is up and the task's local worker is the coder (judgement, code) | Use the Claude worker of SKILL.md §1; leave the server as it is |
| `other (<served name>)` on :8000, another GPU engine, or a benchmark run | Ask before starting anything: the starters unload llama-swap and refuse when VRAM is short |

The session's focus picks the local model to start: agentic coding → the local coder (the user picks the 27B or Inkling), bulk text and data → Ornith. Ask once if unclear, then keep the answer for the session.
Ornith: `<amd>/stack/serve/radiance/start_ornith_35b_vllm_rad.sh start|stop` (about 45 s, fills the card).
27B: `~/.config/claude/local_vllm_direct/vllm.sh serve|stop` (`serve` boots the server only, about 3–5 min; `start` also opens a Claude session).
Inkling: `<amd>/stack/serve/radiance/start_inkling2_mini_iq4r_rad.sh serve|stop` (`serve`: server only; `start` also opens a Claude session).

## Run

- `<skill>/scripts/local.sh --model ornith|27b|inkling --profile read|data|code --out <file> "<brief>"` (`run_in_background` if over about 2 min; `cd` into the repo for `code`). Profiles: `read` lookups and notes, `data` counts and JSON, `code` code. A repo's agent type: `--agent <name>` in place of `--profile` (`local-27b.md`).
- The brief names the tools its profile offers (`local.sh` header) and says no other exists.
- Size: ceiling 180k, about 100k of source per session, or the task's lower limit (`ornith.md`). `local.sh` marks a run that compacted `STATUS: partial`: re-run it in smaller pieces.
- Split jobs: one background loop per slot (Ornith 2, the local coder 1), each running its pieces one after another.

## Check

- Code: SKILL.md §5, the same block rule as Haiku's.
- Non-code: the free check first (`ornith.md`: script, test, `grep`, count), then Haiku `xhigh` reviews it; of a split job 1 piece in 5, at least the largest and every re-run piece, and all of them after a `major`. The reviewer gets brief, sources and result, and writes `<result minus .md>-review.md`: `VERDICT: ok|minor|major`, then `ISSUES:` with line references. On `major` it also fixes the result.
- Log the non-code review (code: SKILL.md §5): `reviews.py add --worker ornith|27b|inkling --reviewer haiku|opus --task <short class> --tokens <source bytes / 4> --review-tokens <the reviewer's subagent_tokens> --result <file> --review <file>`; pass any `NOTICE:` line to the user. `reviews.py status` shows the counts.
