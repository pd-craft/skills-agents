<!-- LLM-PRIMARY: dp-split-skill phase 05 — one fresh Opus reviewer, fresh-reader resume scenarios given only the router, and the md check. -->

# Phase 05 — Review + stress

Input: the built files, `coverage.json`, `00-original.md`, `01-inventory.md`, `02-design.md`. Output: `05-review.md`. Every subagent: read-only, fresh context, routed by the project's subagent rule (dp-forge: the `dp-fan-out-subagents` skill), result written to a file in the work dir.

## 1. Reviewer — Opus, effort xhigh, one run

`05-review-opus.md` exists → it is the result; never a second run.

Brief: the paths of `00-original.md`, every built file, `coverage.json`, `01-inventory.md`, `02-design.md`; the task below; the result file `05-review-opus.md`. MUST NOT hold the verify output or this session's conclusions.
Task — find what the split loses or breaks that a line-level check cannot see:

- a rule in one part that governs a step in another part, with no ref or router copy;
- a step its part cannot run without text left in another part;
- done evidence the part's own text does not guarantee (a resume loop), or that an earlier run's artifact satisfies (a false skip);
- router rules a reader could follow two ways, or that conflict with a reader's own instruction (a caller that names one section);
- a reader of `01-inventory.md` whose binding the split breaks;
- a loop part whose steps need a step outside the loop, or a sub-step part whose items need the lead line it lacks;
- a row check the part's own text does not make pass, or a `locate` / `phases` command that writes;
- original wording changed anywhere.

Output: `| # | file:line | finding | fix: glue · boundary · design · owner |`, or `none`.

## 2. Scenario readers

Format and scenarios: `<skill dir>/refs/scenarios.md`. Models: Haiku for every target; a local model only where `02-design.md` § Proof plan names it — it runs alone, this session idle until its result lands (the project's GPU rule, e.g. dp-forge `CLAUDE.md` rule 4). Expected answers stay in `02-design.md`. A `--doc` target: S6 only.
Pass per scenario: the expected calls and part (or `section`, `complete` / `STOP`), only the router and the files the state line names opened, no stall, guess, double answer or dead reference.

## 3. md check

Read the project's `.claude/commands/dp/md-check.md` and follow it over the built files with `--for "split <target> into a router + parts, text verbatim"`. MUST NOT invoke it through the Skill tool or as a slash command. Absent → record `md check: n/a`.

| Finding in | Action |
|---|---|
| glue | fix (phase 03 build) |
| original text (moved unchanged) | MUST NOT fix in this change — record for the owner; a dpf-path or local-model file is never rewritten here |

## 4. Fix loop

Fix through glue or a boundary: rebuild (phase 03 step 4), then `<CS> state` sends you through phase 04 again and back here. Re-run only the failed scenarios; no second reviewer run. A finding that needs original wording changed → owner Findings.

## 5. Record `05-review.md`

Line 1 `STATUS: done`, line 2 `FINGERPRINT: <fingerprint from <CS> state>`, then: reviewer findings with disposition · `| scenario | model | expected | answered | files opened | pass |` · the md check line · findings for the owner. Run `<CS> state <target>`.
