---
name: dp-arch
description: "Set a project up with dp-arch, or check its set-up: the link to the shared dir, the check config, the commands /dp-arch-plan, /dp-arch-review and /dp-arch-snapshot, the reviewer agent, the rule file, presets and a commit gate. Overwrites nothing; with `check` it only looks, proves and reports."
disable-model-invocation: true
argument-hint: "[check] [<project dir>]"
---
# Set a project up with dp-arch, or check its set-up

Arguments: $ARGUMENTS

- `check`: steps 1, 4 and 5. Step 3 is read for its table only; nothing is written.
- A dir: the project dir, where the project's sessions start. None: this session's dir. Every path below counts from it, and every command runs in it.
- `<dp-arch>` is this dir: `${CLAUDE_SKILL_DIR}`. Write paths out in every command: a shell variable does not outlive one call.

Principles:
1. Overwrite nothing. What exists is compared and its difference shown; the owner decides. A line or entry that is missing from a file that exists (settings, build file, hook, `.gitignore`) is added beside what is there, after the owner saw it and said yes.
2. Safe to run again. Every item is `ok`, `missing` or `differs`; only a `missing` one is created.
3. Say what is unproven: `unverified: <why>` in the report.
4. Nothing outside the project (a host tool, a user setting) is installed or changed.
5. The owner decides the kinds, the exemptions and each change to what exists. Step 2 asks for these in one batch, decides the rest and lists it.

Do the steps in order. Each line attaches the file that says how.

1. Look: @${CLAUDE_SKILL_DIR}/init/look.md
2. Propose and ask: @${CLAUDE_SKILL_DIR}/init/propose.md
3. Write what is missing: @${CLAUDE_SKILL_DIR}/init/write.md @${CLAUDE_SKILL_DIR}/templates/README.md
4. Prove: @${CLAUDE_SKILL_DIR}/init/prove.md @${CLAUDE_SKILL_DIR}/rules/gates.md
5. Report: @${CLAUDE_SKILL_DIR}/init/report.md
