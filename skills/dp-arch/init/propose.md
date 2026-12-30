# Propose: the kinds, then one message with what is decided and what is asked

Only for what step 1 left `missing`. Writes nothing but a draft config in a scratch dir.

Read first, by path: `<dp-arch>/rules/structure.md` and `structure-store.md`; for each language in question `<dp-arch>/profiles/<language>/layout.md` and `presets/README.md`; the config keys in `arch-check.py --help`.

## The kinds
**Greenfield.** The kinds of `<dp-arch>/templates/arch-check.json` with the values, the further kinds and the tree of `layout.md` § Greenfield layout. Drop a kind the project has no use for, from every `may_import_kinds` too. Add one only as `structure.md` § 4 says.

**Brownfield.** Never move a file to fit a kind.
1. Write a draft config in the scratch dir: `repos` as absolute paths, `languages` from the profile with its placeholders filled, one kind per role seen in the existing dirs, `"baseline_file": null`, no `cards`.
2. Run `arch-check.py --config <draft> blocks`, then `cover` and `deps`. Show the blocks, the kinds, those without a file, the uncovered files, the pure share and the findings counted by rule.
3. Change the draft and repeat, until `cover` reports no `uncovered-file` and names no kind without a file but a planned place. What stays out goes into the language's `exclude_globs` (what git ignores is out already) and is settled with the kinds.

A language without a profile gets the minimum that `templates/README.md` names: no card, no preset.

## What is decided, what is asked
Settle every row of the table, but one whose item is `ok`. A row is a question to the owner only in two cases:
- the project's files leave it open;
- its answer changes something outside the project's own new files: a file that exists, a hook, the settings, a commit, an entry on the known list. A kind table that the owner has not seen counts as such a change.

Everything else is decided by the recommended answer.

| # | Settle | Asked |
|---|---|---|
| 1 | The arch dir: `docs/architecture`, the default of both scripts, unless the project keeps such docs elsewhere | When the files leave it open |
| 2 | The kinds: names, dirs, `may_import_kinds` (the state API is a kind of its own), which are `pure`, which wire implementations; what stays out | Always when the table is new: show it |
| 3 | Whether the project has a store, effects and a functional core. The answer sets `rule_sets` in the config (`templates/README.md`). Without them the config also leaves out the kinds for state and effects | When the files do not show it |
| 4 | Exemptions, each with its reason | With the kinds, in the same question; not the one that `layout.md` asks for |
| 5 | Which import rules of a tool the kinds table takes over, as step 1 found; their copy in the tool goes now, or when the tool's config is next changed | When a tool has such a copy |
| 6 | The presets and lint patterns to adopt now, each with the way existing code adopts it (`presets/README.md`; a lint pattern: the known list) | When a file that exists changes, or existing code gets findings |
| 7 | `gates`: the project's compile, lint and test commands, in that order | When the files name none, or several that could be meant |
| 8 | Where the gate runs besides the rule file: a commit hook, CI, both or neither. CI: how the runner gets the common repo | When a hook or a CI step is recommended |
| 9 | Permission rules for the two scripts in the project's settings, so that a session runs them unasked. Mode `gate` runs the config's `gates` commands, so the rule lets those run too | Always |
| 10 | Whether this run commits its files | Always |
| 11 | The link `claude-artifacts/dp-arch`, which holds a path of this host: committed (every worktree and clone on this host has it; another host needs the common repo at the same path) or git-ignored (each clone and each worktree runs `/dp-arch` once) | When it is to be git-ignored: `.gitignore` changes |

One message holds both:
1. The questions, numbered, each with a recommended answer. The changes of rows 5 to 11 are one question that lists each: yes to all, or which not.
2. What is decided, each with its reason in a clause: the owner can change any of it.

Then wait. With no question, go on.
