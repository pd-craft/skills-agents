---
description: "Bring the architecture snapshot up to date after a change: run the check, settle its findings, refresh and stamp the stale docs, write what the change is the first to need."
disable-model-invocation: true
argument-hint: "[<what changed, or the doc to write>]"
allowed-tools: Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json status), Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json digest), Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json blocks)
---
# Bring the architecture snapshot up to date

What changed: $ARGUMENTS (nothing named: go by what the check reports)

The structure as it is, printed by `arch-check.py` (`status`, `digest`, `blocks`) when this command was typed; none of the three is run again unless a file changed since:

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json status`

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json digest`

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json blocks`

Do the steps in order. Each line attaches the file that says how. The project's part, when there is one, wins. A step before the last whose file is not attached: stop, and tell the owner to type `/dp-arch check` (the link `claude-artifacts/dp-arch` leads nowhere here).

1. Ground: @claude-artifacts/dp-arch/parts/ground.md
2. Check: @claude-artifacts/dp-arch/snapshot/check.md
3. Findings: @claude-artifacts/dp-arch/rules/gates.md
4. Write what is first needed: @claude-artifacts/dp-arch/snapshot/files.md
5. Refresh and stamp: @claude-artifacts/dp-arch/snapshot/refresh.md
6. The project's part: @<arch dir>/snapshot.md
