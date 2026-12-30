---
description: "Plan a change against the architecture: ground it in the snapshot, settle the structure by the shared rules, write the plan in the project's plan form."
disable-model-invocation: true
argument-hint: "<goal, or the plan file to change>"
allowed-tools: Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json status), Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json digest), Bash(python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json blocks)
---
# Plan a change against the architecture

Goal: $ARGUMENTS

The structure as it is, printed by `arch-check.py` (`status`, `digest`, `blocks`) when this command was typed; none of the three is run again unless a file changed since:

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json status`

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json digest`

!`python3 claude-artifacts/dp-arch/scripts/arch-check.py --config <arch dir>/arch-check.json blocks`

Do the steps in order. Each line attaches the file that says how. The project's part, when there is one, wins. A step before the last whose file is not attached: stop, and tell the owner to type `/dp-arch check` (the link `claude-artifacts/dp-arch` leads nowhere here).

1. Ground: @claude-artifacts/dp-arch/parts/ground.md
2. Structure rules: @claude-artifacts/dp-arch/rules/structure.md @claude-artifacts/dp-arch/rules/structure-store.md
3. Design rules: @claude-artifacts/dp-arch/rules/design.md @claude-artifacts/dp-arch/rules/design-store.md
4. Gates and findings: @claude-artifacts/dp-arch/rules/gates.md
5. Decide: @claude-artifacts/dp-arch/plan/decide.md @claude-artifacts/dp-arch/snapshot/files.md
6. Cut the steps: @claude-artifacts/dp-arch/plan/steps.md
7. Write the plan file: @claude-artifacts/dp-arch/plan/form.md @claude-artifacts/dp-arch/plan/template.md
8. The project's part: @<arch dir>/plan.md
