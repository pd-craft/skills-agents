# Reference: the check's config, the card loader, profiles, files

Read from `SKILL.md` § 8 when one of these is edited or does not work. `<S>` is `${CLAUDE_SKILL_DIR}/scripts`; `<check>` as in `SKILL.md`.

## The check
The header of `<S>/arch-check.py` is the one home of the config keys the check reads, their syntax and the exact exit codes (the two keys that only the review reads: the table's last row); read it before editing a config. What the key groups are for:

| Keys | Purpose |
|---|---|
| `repos`, `languages` | Where code and docs are; how files and imports of a language are recognised; what counts as impure |
| `kinds` | The structure rules, one entry per kind. `required_globs` names files each block must hold: by default an implementation's API, and the API's entry file where the language has one (`typescript`: `api/index.ts`). A project may add any file, a test or fake too |
| `forbidden_patterns` (of a language or a kind) | Text no source line may hold. `"lint": true` marks a code convention (`SKILL.md` § 6): mode `lint` finds it, not `text`. Known findings are kept by mode, so marking a pattern later turns its known entries into fixed ones and its findings into new ones: `baseline --add` |
| `exemptions` | Intended exceptions by file, with reasons |
| `cards` | Where cards are, which docs are watched, size caps |
| `profiles` | The language profiles in force |
| `gates` | The project's own commands for the gate: compile, lint, tests |
| `baseline_file` | Where the known list is |
| `hot_globs`, `critical` | Hot paths and critical files, read only by the architecture review, which needs both: the header of `<S>/arch-review.py` |

- `status --json`: `clean`, `modes` (new and known per mode), `fixed`, `stale`, `watched` and `line` (the text form, which the card loader shows) are the structure's. `lint` is what makes mode `lint` fail: its new findings and its fixed known entries.
- Outside a session (a git hook, CI, a project tool) the plugin's `bin/` is not on PATH: there the name `arch-check.py` comes from the link that the install script makes (`README.md` § Install of the common repo, which holds this plugin). `arch-review.py` has no such link: only a session's review command calls it.
- A gate command started from a git hook inherits `GIT_DIR` and `GIT_INDEX_FILE`: a command that runs git in another repo must unset them or set its own.

## Card loader

`<S>/card-loader.py` is a Claude Code hook. The plugin's `hooks/hooks.json` runs it on the three events below; a project's settings only enable the plugin, and a loader hook of their own would send every card twice. Its docstring says how it finds the config; without `card_globs` in the `cards` section it sends no card.

| Event | Does |
|---|---|
| `PreToolUse` on `Read`, `Edit`, `Write` | Adds the cards whose `paths:` match the file, each once per session and agent |
| `SessionStart` | Forgets what was sent; adds the status line when the structure is not clean; lint findings add none |
| `PreCompact` | Forgets what was sent |

- Order: project cards, then profile cards. A project card replaces a profile card of the same file name.
- A card's `include:` names Markdown files of this skill's dir (`code-rules.md`): each goes out once per session and agent, before the first card that names it. A project card that replaces a language card names `code-rules.md` to keep the generic code rules, or leaves it out and states its own.
- One hook call sends at most `HOOK_CONTEXT_LIMIT_CHARS` characters (`<S>/arch_common.py`). Cards that do not fit go out with the next matching call; a card or an included file longer than the limit is never sent, and `cards` reports it. So keep a card well under the limit, and split a long one by path.
- A hook failure is one line on stderr and no card: after an expected card did not come, read it by hand.
- No card and no status line in any session: the plugin is not loaded, and Claude Code does not say so. Either the host does not know the marketplace (`claude plugin marketplace list --json` lacks `dp-skills`: `README.md` § Install of the common repo), or the session did not start in the dir whose settings enable the plugin.
- What was sent is kept in the plugin's data dir, one small file per session and agent; files of old sessions stay and may be deleted.

## Languages and profiles
- The check and the loader know no language. A language is a `languages` entry in the config, plus the cards of the profiles the config names.
- A profile (`profiles/<name>/`; shipped: `kotlin`, `cpp`, `typescript`) is the place for the language's config entry (`language.json`), `layout.md` (how a block and its API are written, known traps, the language server and the command that proves it answers), a rule card, and compiler and linter presets.
- A profile's card holds the language form of the rules of `code-rules.md`, which it includes, and of `conventions.md` rule 1.14, and nothing else: a line without a keyword, type, idiom or tool of the language only repeats a rule and is deleted. Any other language rule enters a profile only when it names no project noun, has a recorded reason, a second project has used it, and the owner said yes to it.

## Files of this skill
Beside those of `SKILL.md` § 8:

| Path | Holds |
|---|---|
| `scripts/` | The check, the card loader, what they share, the script of the architecture review, and their tests (`python3 -m unittest discover -s <S>/tests`) |
| `templates/` | Skeletons of the snapshot files (`templates/README.md`) |
| `profiles/<name>/` | § Languages and profiles |
| `commands/init.md` of the plugin | The init command `/dp-architecture-snapshot:init`: sets a project up, or checks one that is set up |
| `commands/review.md`, `agents/reviewer.md` of the plugin | The architecture review `/dp-architecture-snapshot:review` and the agent of its runs, `dp-architecture-snapshot:reviewer`. A project adds what names it in `review.md` beside its check config, optional (`templates/review.md`) |
