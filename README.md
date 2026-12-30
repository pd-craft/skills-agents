# skills-agents

Shared Claude Code skills, slash commands and subagents. The `dp-*` skills, the two scripts of `dp-arch` and the commands
listed in `COMMAND_LINKS` are the ones a host installs; the rest is reference text.

## What this repo holds

| Path | Holds | Linked by `install.sh` |
|---|---|---|
| `skills/` | Skill dirs. `dp-*` dirs are the shared skills. | `dp-*` dirs only; of `dp-arch` also its two scripts |
| `commands/` | Slash command files, grouped in dirs (`claude/`, `consider/`, `dp/`, `research/`). | the `COMMAND_LINKS` entries only |
| `agents/` | Subagent definition files. | no |
| `artifacts/` | Rule texts and init files (`agent-rules/`, `python-init-files/`). | no |

Skills (`skills/`):

| Skill | Purpose |
|---|---|
| `dp-arch` | One rule set for planning a change, reviewing it and keeping the architecture snapshot true. Its command `/dp-arch` sets a project up with the project's own commands `/dp-arch-plan`, `/dp-arch-review` and `/dp-arch-snapshot`; `arch-check.py` is the structure check and the commit gate. Its parts and what a project holds: `skills/dp-arch/README.md`. |
| `dp-clangd-lsp` | C and C++ through the clangd LSP tool: when to use it over `rg`, setup and repair. |
| `dp-digest` | Bounded digest of a large file, read by a cheap subagent so the file stays out of the main context. |
| `dp-docs` | Layout and upkeep of a project's `docs/` dir: kind dirs, INDEX files, append-only files, moves, closed documents, reference check. |
| `dp-fan-out-subagents` | Routes work to a subagent (Haiku by default, Opus for listed cases, local models on request); briefs, result files, review. |
| `dp-kotlin-lsp` | Kotlin through the kotlin-lsp LSP tool: when to use it over `rg`, setup and repair. |
| `dp-session-code-review` | Reviews only what this session changed, from six perspectives; runs only when the user asks. |
| `dp-split-skill` | Splits one long skill or slash command into a router plus parts loaded one at a time. |

## Install

Prerequisites: `python3`, `git`. Claude Code (`claude` on PATH) is used only to look for an old plugin (below).

Run from the repo root:

```sh
./install.sh
```

It does three things:

1. Links every `skills/dp-*` dir into `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/`.
2. Links the commands listed in `COMMAND_LINKS` (a named value at the top of `install.sh`; today `consider/`, `dp/md-optimizer.md` and `dp/md-check.md`) into `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/commands/`, so every project of the host gets them.
3. Links `~/.local/bin/arch-check.py` and `~/.local/bin/arch-review.py` to the scripts in `skills/dp-arch/scripts/`.

Each run prints one line per item (`ok`, `linked`, `differs`, `skipped`), then a summary. It never
deletes or overwrites: a clash is `differs`, and a `differs` line makes the exit code 1. A second
run changes nothing. It also warns when `~/.local/bin` is not on `PATH`.

Check it worked:

```sh
arch-check.py --help
arch-review.py --help
```

Then type `/dp-arch` in a project: it sets the project up, or checks one that is set up
(`skills/dp-arch/README.md`). The project reaches the shared files through one link,
`claude-artifacts/dp-arch`, which `/dp-arch` makes.

A host that had the plugin `dp-architecture-snapshot`, which `dp-arch` replaces: the script reports what is left of it and
removes nothing. An old skill link and an installed plugin are `skipped`, the plugin with its `claude plugin uninstall`
command. A script link into the old plugin dir is `differs`: remove it and run the script again. The old marketplace entry
is not reported: `claude plugin marketplace remove dp-skills`.

A project that was set up with that plugin, before `/dp-arch` is typed in it:
- `.claude/settings.json`: remove the plugin's entry from `enabledPlugins`; else its hooks, its skill and its commands stay active beside the new ones.
- The agent instructions (`CLAUDE.md`): remove the import of the digest file and the lines that name the plugin's skill. Delete the digest file and its `size_caps` entry in the check config.
- A card's `include:` and the project's own citations take the new names: `conventions.md` is `rules/structure.md`, `architecture-conventions.md` `rules/structure-store.md`, `code-rules.md` `rules/design.md`, `architecture-code-rules.md` `rules/design-store.md`, `code-conventions.md` `rules/code.md`, `agents/reviewer.md` `review/reviewer.md`. An old name in `include:` is reported as `unknown-include`.
- The check config of a project with a store, effects and a functional core gets `"rule_sets": ["store"]`: without the key `cards-for` prints no `*-store.md` file.
- `arch-check.py baseline` where the check prints `baseline:fixed`.
- Planning rules of its own (a planning skill, a plan template): a new plan takes the form of `skills/dp-arch/plan/form.md`; what of the older rules still holds is said in `<arch dir>/plan.md`.

CI and other tools: check out this repo and put `skills/dp-arch/scripts` on `PATH`; then
`arch-check.py gate` is the commit-gate entry point (`arch-check.py --help`).

Silent absence: a file that a command should attach and that is not there is skipped without an error. A project whose
link `claude-artifacts/dp-arch` leads nowhere on this host runs its commands without their steps: check the link first.

## Add to the repo

### Add a skill

1. Create `skills/dp-<name>/SKILL.md` with frontmatter `name: dp-<name>` (the dir name, as the others) and a `description`.
2. Run `./install.sh`: expect `linked: skill dp-<name>`.
3. Test: `bash tests/test_install.sh`.
4. This README: add a row to the skills table.

Only `dp-*` dirs are linked by `install.sh`.

### Add a command to every project of a host

1. Create `commands/<group>/<name>.md` with the front matter that the other commands have.
2. Add `<group>/<name>.md` to `COMMAND_LINKS` in `install.sh`, then run `./install.sh`: expect `linked: command <group>/<name>.md`.
3. Test: `bash tests/test_install.sh`.
4. A command that should run only when typed sets `disable-model-invocation: true` in its front matter, because the descriptions of the other commands are loaded into every session.

### Add a language profile to dp-arch

1. Create `skills/dp-arch/profiles/<name>/` with the parts that the row `profiles/<language>/` of `skills/dp-arch/README.md` names; `profiles/kotlin/` is a model.
2. Its card holds the language form of the rules of `rules/design.md`, `rules/design-store.md` and `rules/code.md`, which it includes, and of `rules/structure.md` rule 1.14, and nothing else: a line without a keyword, type, idiom or tool of the language only repeats a rule and is deleted. Any other language rule enters a profile only when it names no project noun, has a recorded reason, a second project has used it, and the owner said yes to it.
3. A project names the profile in its check config (`profiles`; the config keys: `arch-check.py --help`).
4. Test: the unit tests (below), then `arch-check.py cards` on a project that names it.
5. `skills/dp-arch/README.md`: add the name to the shipped profiles of that row. This README: nothing.

## Maintain

Tests:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s skills/dp-arch/scripts/tests
bash tests/test_install.sh
shellcheck install.sh tests/test_install.sh   # when shellcheck is installed
```

`test_install.sh` runs `install.sh` in temp homes with a stub `claude`; it never touches the real home.

How a change reaches the projects:

- Linked skills and scripts are symlinks into this repo: there is no copy to update.
- The shared files of `dp-arch` reach a project through its link `claude-artifacts/dp-arch`: an edit here holds in every project of the host.
- What `/dp-arch` copied into a project does not follow: its three command files, its rule file, the `languages` entry of its check config, its presets. `/dp-arch check` in the project shows what differs.
- Whether a running session shows an edit at once is not checked here: start a new session to be sure.

What a change must not break:

- A file that a project's command file attaches keeps its path (`parts/`, `rules/`, `plan/`, `review/`, `snapshot/` of `skills/dp-arch`): a missing one is skipped without an error.
- Rule numbers of the rule files stay: cards, profiles and projects cite them.
- The head line of a finding and the line `No findings.` in `skills/dp-arch/review/reviewer.md` § Findings stay as `arch-review.py` counts them.
- Known-findings keys stay stable: a changed key turns a project's known findings into new ones and stale entries (`skills/dp-arch/rules/gates.md` § Findings and the known list; mode `baseline`).
- Both test commands above pass before a commit.

Commits: `git log --oneline -15` shows subjects as `type(scope): summary`, with the types `feat`, `fix`, `docs` and `refactor`. The scope names the area changed, e.g. `dp-arch`. A commit for a plan step ends with the plan and the step in parentheses, e.g. `(blocks-generic D2)`.
