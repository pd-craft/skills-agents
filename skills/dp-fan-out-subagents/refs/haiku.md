# Haiku

Claude Haiku 5.5 as an Agent-tool subagent (`model: haiku`, `effort: xhigh`; `max` only where its row says). Use it where completeness or
judgement matters and as Ornith's fallback after the local coder; not for mechanical work Ornith ties for free. Measured,
mostly `n=1`.
Evidence: `/home/dev/work/pd-craft/amd/docs/findings/workers/2026-11-06-0930-haiku-manual.md`;
`xhigh` vs `max`: `/home/dev/work/dippe/dp-forge/docs/analysis/2026-11-26-dependency-researcher-model-comparison.md`.

## Effort

| Effort | Use for | Measured |
|---|---|---|
| `xhigh` (default and floor) | The Checkable row (SKILL.md §1) when no local model can run (lookups outside the web, mechanical work); very simple web search (one routine source; depth or detail asked → Opus `high`), full lists, paths, full configs, incident lists, notes over several documents, small code changes (one file or module), Focused analysis (SKILL.md §1: briefs, re-checks, connections, consistency, logical gaps), reviewing local workers' non-code results (SKILL.md §5) | Dependency research, 2 tasks: mean score `xhigh` 7.5, Opus `medium` 7.5, `max` 6.5, $0.34 vs `max` $1.13, 4–5× faster than `max` |
| `max` | Serious thinking on a relatively small task (one file or module) | As a grader closer to Opus than `high` on several fields; one blind grading took 227.5k tokens and 462 s. Deeper thinking grows the context: 30 of 47 requests past 100k, billed 5× |

- **`max` gets one file or module per call.** A 4-file, 844-line extraction at `max` spent 128k thinking tokens without writing, 4 times in a row, and failed with no output. Brief it to write in rounds (SKILL.md §3); a bigger job is split per file or goes to Opus `high` (SKILL.md §1).
- At `high` (the floor before 2026-11-27): 92k–114k tokens for a 219–303-line extraction; best incident recall and verdicts at 4 reports, every per-file extraction finished.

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

Give fixed output fields, and have it write the result file, not prose in the reply.
