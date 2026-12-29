# skills-agents

Shared Claude Code skills, slash commands, subagents and plugins. The `dp-*` skills, the commands
listed in `COMMAND_LINKS` and the `dp-architecture-snapshot` plugin are the ones a host installs; the rest is reference text.

## What this repo holds

| Path | Holds | Linked by `install.sh` |
|---|---|---|
| `skills/` | Skill dirs. `dp-*` dirs are the shared skills. | `dp-*` dirs only |
| `plugins/` | Claude Code plugins, one dir each, with `.claude-plugin/plugin.json`. | the check script only |
| `commands/` | Slash command files, grouped in dirs (`claude/`, `consider/`, `dp/`, `research/`). | the `COMMAND_LINKS` entries only |
| `agents/` | Subagent definition files. | no |
| `artifacts/` | Rule texts and init files (`agent-rules/`, `python-init-files/`). | no |
| `.claude-plugin/` | `marketplace.json`: lists the plugins, marketplace name `dp-skills`. | no |

Skills (`skills/`):

| Skill | Purpose |
|---|---|
| `dp-clangd-lsp` | C and C++ through the clangd LSP tool: when to use it over `rg`, setup and repair. |
| `dp-digest` | Bounded digest of a large file, read by a cheap subagent so the file stays out of the main context. |
| `dp-docs` | Layout and upkeep of a project's `docs/` dir: kind dirs, INDEX files, status cells, moves, reference check. |
| `dp-fan-out-subagents` | Routes work to a subagent (Haiku by default, Opus for listed cases, local models on request); briefs, result files, review. |
| `dp-kotlin-lsp` | Kotlin through the kotlin-lsp LSP tool: when to use it over `rg`, setup and repair. |
| `dp-session-code-review` | Reviews only what this session changed, from six perspectives; runs only when the user asks. |
| `dp-split-skill` | Splits one long skill or slash command into a router plus parts loaded one at a time. |

Plugin (`plugins/`):

| Plugin | Purpose |
|---|---|
| `dp-architecture-snapshot` | Rule cards on read and edit, structure check at the commit gate, init command for a project, architecture review (`/dp-architecture-snapshot:review`, agent `dp-architecture-snapshot:reviewer`). Skill: `plugins/dp-architecture-snapshot/skills/dp-architecture-snapshot/`. Its parts and how they connect to a project: `plugins/dp-architecture-snapshot/README.md`. |

## Install

Prerequisites: `python3`, `git`. Claude Code (`claude` on PATH) only for the marketplace registration.

Run from the repo root:

```sh
./install.sh
```

It does four things:

1. Links every `skills/dp-*` dir into `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/`.
2. Links the commands listed in `COMMAND_LINKS` (a named value at the top of `install.sh`; today `consider/`, `dp/md-optimizer.md` and `dp/md-check.md`) into `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/commands/`, so every project of the host gets them.
3. Links `~/.local/bin/arch-check.py` to `plugins/dp-architecture-snapshot/bin/arch-check.py`.
4. Registers this repo as a marketplace (`claude plugin marketplace add`), when `claude` is on PATH and its name `dp-skills` is not registered yet. Claude Code keeps the entry in its user settings.

Each run prints one line per item (`ok`, `linked`, `registered`, `differs`, `skipped`), then a
summary. It never deletes or overwrites: a clash is `differs`, also when `dp-skills` is registered
from another dir. A `differs` line, a failed `claude` call included, makes the exit code 1. A second
run changes nothing. It also warns when `~/.local/bin` is not on `PATH`.

Check it worked:

```sh
arch-check.py --help
claude plugin marketplace list --json
```

The list must hold `dp-skills` with this repo dir as its `installLocation`.

Turn the plugin on in a project: add to its `.claude/settings.json`

```json
{
  "enabledPlugins": {
    "dp-architecture-snapshot@dp-skills": true
  }
}
```

Then run `/dp-architecture-snapshot:init` in a new project, or `/dp-architecture-snapshot:init check`
in one that is set up. If the project has its own card-loader hook, remove it in the same commit:
two loaders send every card twice (§ Card loader of `reference.md` beside the plugin's SKILL.md, whose dir is in the plugin table above).

CI and other tools: check out this repo and put `plugins/dp-architecture-snapshot/bin` on `PATH`;
then `arch-check.py --config <config> gate` is the commit-gate entry point (SKILL.md § 7).

Silent absence: a host without the marketplace registration shows no error. The session has no
cards and no status line. Check `claude plugin marketplace list` first.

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

### Add a language profile to the architecture plugin

1. Create `plugins/dp-architecture-snapshot/skills/dp-architecture-snapshot/profiles/<name>/` with the parts that `reference.md` § Languages and profiles names (beside the plugin's SKILL.md); `profiles/kotlin/` is a model. The promotion rule for profile rules is there too.
2. A project names the profile in its check config (`profiles`; the config keys are in the docstring of `scripts/arch-check.py`).
3. Test: the unit tests (below), then `arch-check.py --config <config> cards` on a project that names it.
4. This README: nothing. The profile list is in `reference.md` § Languages and profiles.

### Add or change a hook of the plugin

1. Edit `plugins/dp-architecture-snapshot/hooks/hooks.json`. Commands use `${CLAUDE_PLUGIN_ROOT}`, never an absolute path.
2. Loader code: `plugins/dp-architecture-snapshot/skills/dp-architecture-snapshot/scripts/card-loader.py`. What each event does is in `reference.md` § Card loader.
3. Test: the unit tests (below), `test_card_loader.py` included.
4. Update `reference.md` § Card loader (the event table). This README: nothing.

### Add a plugin

1. Create `plugins/<name>/.claude-plugin/plugin.json` with `name`, `description` and `author`, as the existing plugin has them.
2. Add an entry to `plugins` in `.claude-plugin/marketplace.json`: `"source": "./plugins/<name>"` and the description.
3. Test: `bash tests/test_install.sh`; then enable the plugin in a scratch project (see Install) and open a session there.
4. This README: add a row to the plugin table. A script the plugin ships that hosts need on `PATH` needs its own link line in `install.sh` (its named values at the top) and a case in `tests/test_install.sh`.

## Maintain

Tests:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s plugins/dp-architecture-snapshot/skills/dp-architecture-snapshot/scripts/tests
bash tests/test_install.sh
shellcheck install.sh tests/test_install.sh   # when shellcheck is installed
```

`test_install.sh` runs `install.sh` in temp homes with a stub `claude`; it never touches the real home.

How a change reaches the projects:

- Linked skills are symlinks into this repo: there is no copy to update.
- The plugin's marketplace is this repo dir (`installLocation`), so the plugin loads from here. A project pins no version; its settings name the plugin only.
- Whether a running session shows an edit at once is not checked here: start a new session to be sure.

What a change must not break:

- A card as sent should stay under the hook limit `HOOK_CONTEXT_LIMIT_CHARS`: of a longer one the loader sends only the path (`reference.md` § Card loader).
- Known-findings keys stay stable: a changed key turns a project's known findings into new ones and stale entries (SKILL.md § 5; mode `baseline` in § 7).
- Both test commands above pass before a commit.

Commits: `git log --oneline -15` shows subjects as `type(scope): summary`, with the types `feat`, `fix`, `docs` and `refactor`. The scope names the area changed, e.g. `dp-architecture-snapshot`. A commit for a plan step ends with the plan and the step in parentheses, e.g. `(blocks-generic D2)`.
