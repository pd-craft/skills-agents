# Write: what is missing, and nothing else

Create the `missing` items in this order. Copy with `cp -n`, and never redirect into a file that exists. `<arch dir>` is `docs/architecture` unless step 2 settled another. How a template is filled: `templates/README.md`, attached with this step. Paths in the column "From" count from `<dp-arch>`.

| # | Item | From | `ok` when |
|---|---|---|---|
| 1 | The link `claude-artifacts/dp-arch` | `mkdir -p claude-artifacts && ln -s "$(realpath <dp-arch>)" claude-artifacts/dp-arch` | It leads to the dir that `realpath <dp-arch>` names |
| 2 | The check config `<arch dir>/arch-check.json` | `templates/arch-check.json`, the profile's `language.json`, the agreed kinds | `arch-check.py blocks` exits 0, and each `languages` entry equals its `language.json` but for filled placeholders and what the owner added or removed |
| 3 | The command files `.claude/skills/dp-arch-{plan,review,snapshot}/SKILL.md` | `templates/skeleton-{plan,review,snapshot}.md` | Each equals its template with `<arch dir>` filled; the plan command file has its `*-store.md` paths exactly when the config's `rule_sets` names `store` |
| 4 | The agent link `.claude/agents/dp-arch-reviewer.md` | `mkdir -p .claude/agents && ln -s ../../claude-artifacts/dp-arch/review/reviewer.md .claude/agents/dp-arch-reviewer.md` | `readlink` prints that target, and the file can be read |
| 5 | The rule file `.claude/rules/dp-arch.md` | `templates/rules-dp-arch.md` | It equals the template without its fill line, filled as that line says |
| 6 | The presets that step 2 settled | `profiles/<language>/presets/`, to the places its `README.md` names | `diff` with the shipped file shows only filled placeholders |
| 7 | The gate outside a session, where the owner wants one | `templates/gate-lines.md` | The hook or the CI step runs mode `gate` with this config |
| 8 | The permission rules, where the owner wants them | `"Bash(arch-check.py:*)"` and `"Bash(arch-review.py:*)"` in `permissions.allow` of `.claude/settings.json` | Both entries are there, or in `.claude/settings.local.json` |

**1.** A link that leads to another copy of dp-arch `differs`: say where it leads. Git-ignored by the owner's answer: the line `/claude-artifacts/dp-arch` in `.gitignore`.

**2.** Beyond `templates/README.md`:
- Greenfield: a kind that the template lacks also needs `repo` and `language`. Brownfield: the agreed draft, its `repos` relative again.
- Add the exemptions, forbidden imports and patterns per kind that `layout.md` asks for.

**3, 5.** Compare with `sed -e 's|<arch dir>|<its value>|g' <template> | diff - <file>`; the rule file with `-e 1d` before that `-e`, for the fill line. The plan command file of a config without the rule set `store`: `-e 's| @[^ ]*-store\.md||'` too.

**4.** The target is relative, so the project's link decides where it leads.

**6.** Fill the placeholders from the kinds. Existing code adopts a preset as its `README.md` says.

Set-up writes nothing else: no map, no flow doc, no card, no known list, no part of a command, no line in `CLAUDE.md`, no source dir. Each comes when first needed (`<dp-arch>/snapshot/files.md`).
