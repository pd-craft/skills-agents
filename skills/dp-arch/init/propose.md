# Propose and ask: the kinds, then one batch of questions

Only for what step 1 left `missing`. Writes nothing but a draft config in a scratch dir.

Read first, by path: `<dp-arch>/rules/structure.md` and `structure-store.md`; for each language in question `<dp-arch>/profiles/<language>/layout.md` and `presets/README.md`; the config keys in `arch-check.py --help`.

## The kinds
**Greenfield.** The kinds of `<dp-arch>/templates/arch-check.json` with the values, the further kinds and the tree of `layout.md` § Greenfield layout. Drop a kind the project has no use for, from every `may_import_kinds` too. Add one only as `structure.md` § 4 says.

**Brownfield.** Never move a file to fit a kind.
1. Write a draft config in the scratch dir: `repos` as absolute paths, `languages` from the profile with its placeholders filled, one kind per role seen in the existing dirs, `"baseline_file": null`, no `cards`.
2. Run `arch-check.py --config <draft> blocks`, then `cover` and `deps`. Show the blocks, the kinds, the uncovered files, the pure share and the findings counted by rule.
3. Change the draft and repeat, until `cover` reports no `uncovered-file` or the owner names what stays out (the language's `exclude_globs`).

A language without a profile gets the minimum that `templates/README.md` names: no card, no preset.

## The questions
One numbered batch, each question with a recommended answer; then wait. A question whose item is `ok` is left out.

1. The arch dir, where `docs/architecture`, the default of both scripts, does not fit.
2. The kinds: names, dirs, `may_import_kinds` (the state API is a kind of its own), which are `pure`, which wire implementations.
3. Does the project have a store, effects and a functional core? The answer sets `rule_sets` in the config (`templates/README.md`). Without them the config also leaves out the kinds for state and effects.
4. Exemptions, each with its reason.
5. The presets and lint patterns to adopt now, each with the way existing code adopts it (`presets/README.md`; a lint pattern: the known list).
6. `gates`: the project's compile, lint and test commands, in that order.
7. Where the gate runs besides the rule file: a commit hook, CI, both or neither. CI: how the runner gets the common repo.
8. Permission rules for the two scripts in the project's settings, so that a session runs them unasked. Mode `gate` runs the config's `gates` commands, so the rule lets those run too.
9. May this run commit its files? And the link `claude-artifacts/dp-arch`, which holds a path of this host: committed (every worktree and clone on this host has it; another host needs the common repo at the same path) or git-ignored (each clone and each worktree runs `/dp-arch` once).
