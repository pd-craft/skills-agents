# Haiku

Claude Haiku 5.5 as an Agent-tool subagent. When to use it and at which effort: SKILL.md §1. Measured, mostly `n=1`.
Evidence: `/home/dev/work/pd-craft/amd/docs/findings/workers/2026-11-06-0930-haiku-manual.md`;
`xhigh` vs `max`: `/home/dev/work/pd-craft/dp-forge/docs/analysis/2026-11-26-dependency-researcher-model-comparison.md`.

## Effort and cost

- Strong on one well-described task, code included, up to fairly high complexity; weaker on open analysis. Of 28 Haiku results Opus reviewed, 15 were `major`, all analysis or documents; the few code results had none.
- A request over 100k tokens of context costs 5×; 43 of 44 ZENEZING code runs crossed it, and that surcharge was 78% of their cost (2026-12-22). Small tasks, small tool set, one task per call.
- `max` is not used: on dependency research it cost 3× `xhigh` and scored lower (6.5 vs 7.5; Opus `medium` 7.5), and a 4-file, 844-line job thought past the 128k output cap 4 times and wrote nothing.

## Where it beats Ornith

| Area | Haiku | Ornith |
|---|---|---|
| Error classes, 340k log | 21 of 21 | 16, 16, 21 |
| Paths in finding text | .94–.97 | .57–.76 |
| Full config in notes | 8 of 8 | 4 of 8 |
| Incidents in footnotes or hedged text | 4–6 of 6 | 0 of 3 |
| Cross-document conflicts | 1/1, 4/4 valid | 0 valid |
| Retyping 6k | 242 s, no loss | 480 s, 2 runs unfinished |

Ties: facts on the exact line (0 invented by either). Ornith is better on bug labels (.795 vs .718 at 9k).

## Risks

| Risk | Guard |
|---|---|
| Overclaiming: "best", "only", "rules out" where the source hedges | Compare against the source's certainty words |
| False critical flags when grading (5 of 6 Haiku-only flags didn't hold) | Check each flag at its line |
| Unstable judgement scores (10/12, then 8/12 on the same notes) | Count a gap under 4 of 18 as a tie |
| Own system prompt and tools, not the caller's | State paths and rules in the brief |

The orchestrator opens no result: a guard goes into the brief of the worker that uses the result.
Give fixed output fields, and have it write the result file, not prose in the reply.
