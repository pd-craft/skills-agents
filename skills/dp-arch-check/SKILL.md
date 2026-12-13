---
name: dp-arch-check
description: Topology-agnostic architecture boundary, coverage, rule-card, and staleness check script (`scripts/arch-check.py`).
allowed-tools: Bash(/home/dev/work/dippe/skills-agents/skills/dp-arch-check/scripts/arch-check.py:*)
---

# Architecture check (`dp-arch-check`)

`S=/home/dev/work/dippe/skills-agents/skills/dp-arch-check/scripts`

Runs the topology-agnostic checker against a project's versioned JSON config (`config_version: 1`; schema documented in the header comment of `$S/arch-check.py`).

## Commands

| Command | Checks | Exit code |
|---|---|---|
| `python3 $S/arch-check.py --config <cfg> deps` | Kind import direction, `has_api_dir` cross-block boundary, `can_wire_impl` exemptions, cycles, `forbidden_imports`, `forbidden_blocks`, `file_rules` | 0 clean, 1 violations, 2 config error |
| `python3 $S/arch-check.py --config <cfg> cover` | Every non-excluded source file matches a configured kind/block | 0 clean, 1 uncovered, 2 config error |
| `python3 $S/arch-check.py --config <cfg> cards` | Path-card globs match files, block-kind cards are disjoint, size caps hold, `.claude/rules/` has no dangling symlinks | 0 clean, 1 violations, 2 config error |
| `python3 $S/arch-check.py --config <cfg> stale` | Reports watched descriptive cards whose `watch:` paths changed since `checked: <sha>` | 0 always (report) |
| `python3 $S/arch-check.py --config <cfg> all` | Runs all four modes | 0 clean, 1 violations, 2 config error |

Add `--json` for machine-readable output.

## Tests

```bash
python3 -m unittest discover -s "$S/tests" -v
```
