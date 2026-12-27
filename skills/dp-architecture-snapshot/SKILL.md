---
name: dp-architecture-snapshot
description: Topology-agnostic architecture boundary, coverage, rule-card, and staleness check script (`scripts/arch-check.py`).
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/arch-check.py:*)
---

# Architecture check (`dp-architecture-snapshot`)

`S=${CLAUDE_SKILL_DIR}/scripts`

Runs the topology-agnostic checker against a project's versioned JSON config (`config_version: 1`; schema documented in the header comment of `$S/arch-check.py`).

## Commands

| Command | Checks | Exit code |
|---|---|---|
| `python3 $S/arch-check.py --config <cfg> deps` | Kind import direction, `has_api_dir` cross-block boundary, `can_wire_impl` exemptions, cycles, `forbidden_imports`, `forbidden_blocks`, `file_rules` | 0 clean, 1 violations, 2 config error |
| `python3 $S/arch-check.py --config <cfg> cover` | Every non-excluded source file matches a configured kind/block | 0 clean, 1 uncovered, 2 config error |
| `python3 $S/arch-check.py --config <cfg> cards` | Path-card globs match files, block-kind cards are disjoint, size caps hold, `.claude/rules/` has no dangling symlinks | 0 clean, 1 violations, 2 config error |
| `python3 $S/arch-check.py --config <cfg> stale` | Reports watched descriptive cards whose `watch:` paths changed since `checked: <sha>` | 0 always (report) |
| `python3 $S/arch-check.py --config <cfg> blocks` | Report only: the blocks from the code, with their kinds, files, API and imports | 0 always (report) |
| `python3 $S/arch-check.py --config <cfg> baseline` | Writes `baseline_file` (the known findings still to fix): creates it, drops fixed keys; `--add` also records new findings | 0 when it left nothing out, 1 when it left findings out, 2 config error |
| `python3 $S/arch-check.py --config <cfg> stamp <doc>...` | Sets `checked:` of the named watched docs to the short HEAD of their repo; changes no other line | 0 when every doc is stamped, 2 error |
| `python3 $S/arch-check.py --config <cfg> status` | One line on the snapshot's state (new findings, fixed, stale, known); `--json` gives the counts | 0 always (report) |
| `python3 $S/arch-check.py --config <cfg> all` | Runs all four modes | 0 clean, 1 violations, 2 config error |

Add `--json` for machine-readable output.

## Tests

```bash
python3 -m unittest discover -s "$S/tests" -v
```
