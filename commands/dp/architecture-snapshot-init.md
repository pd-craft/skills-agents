---
description: "Set a project up with the architecture snapshot (skill dp-architecture-snapshot): language servers, check config, digest, map, cards, compiler and linter presets, loader hook, commit gate. Overwrites nothing; with `check`, or on a project already set up, it only checks and reports."
argument-hint: "[check] [<project dir>]"
disable-model-invocation: true
---

# Set up the architecture snapshot

Arguments: `$ARGUMENTS`. `check`: Phases 1, 6 and 7 only, nothing written. A dir: the project; none: the session's dir.

## Principles
1. **Overwrite nothing.** An item that exists is compared and its difference shown; the owner decides. A line or entry missing from an existing shared file (agent instructions, settings, build file, hook) is added beside what is there, after the owner saw it and said yes.
2. **Safe to run again.** Every item of Phase 5 is `ok`, `missing` or `differs`; only `missing` ones are created.
3. **Say what is unproven**: `unverified: <why>` in the report.
4. **Nothing outside the project** (host tool, user setting) is installed or changed without the owner's yes in this run; never with root rights.
5. **The owner decides the project's rules**: kinds, exceptions, optional rules, gates. Ask in one batch (Phase 4).

Stop the run when: the skill dir is not found; the project is no git repository and the owner wants none (`stale`, `stamp` and the hook need git).

## Names used below
- `<skill>`: `~/.claude/skills/dp-architecture-snapshot` when `test -f` finds its `SKILL.md`, else ask. A shell variable does not outlive one Bash call: write paths out in every command.
- `<config>`: `docs/architecture/arch-check.json` in the docs repo, unless the project has one elsewhere.
- `<check> <mode>`: `python3 -I <skill>/scripts/arch-check.py --config <config> <mode>`.

Read before Phase 1: `<skill>/SKILL.md`, `conventions.md`, `templates/README.md`, and the docstring of `scripts/arch-check.py` (config keys). Before Phase 3: `layout.md` and `presets/README.md` of each profile in question.

## Phase 1: Look
Trigger: always. Writes nothing.

| Find | How |
|---|---|
| Repos | `git rev-parse --show-toplevel`; one repo, or a docs repo beside a code repo: ask when unclear |
| Languages | `git ls-files -co --exclude-standard \| sed -n 's/.*\.//p' \| sort \| uniq -c \| sort -rn \| head -15`, matched with `extensions` in each profile's `language.json` |
| Build, compiler and linter configs | the files that each `presets/README.md` names under "Goes to", the project's build files, CI files, `git rev-parse --git-path hooks/pre-commit` |
| Import boundaries already held by a linter | its config; the owner chooses one gate per rule (`SKILL.md` § 6) |
| Existing snapshot | `<config>`, or `git ls-files '*arch-check.json'`; the files it names |
| Agent instructions | `CLAUDE.md`, `AGENTS.md`, `.claude/settings.json` in the dir where sessions start |

Output: a short table of these, with **greenfield** (no or almost no source) or **brownfield**. A language without a profile: the minimum of `templates/README.md`, no card, no preset, `unverified: no profile`.

Next: a config that loads (`<check> blocks` exits 0) → Phase 6. A config that does not load → show the error, ask. No config: `check` → report every item `missing`, stop; else Phase 2.

## Phase 2: Language servers
Trigger: each language found or planned. Source: `layout.md` § Language server of its profile.

1. Run the proving command there, then the LSP proof (tool `LSP`; deferred: `ToolSearch select:LSP`). A greenfield project has no code to ask about: `unverified: no source yet`.
2. Missing or silent: show the install steps of that section and of the skill it names; ask; on yes run them, then step 1 again. A plugin loads at the next session start: the LSP proof stays `unverified: needs a new session`.
3. No working server in a brownfield project: go on only when the owner says so, and report it.

## Phase 3: Propose
Trigger: Phase 2 done. Writes only a draft in a scratch dir.

**Greenfield**: the kinds of `templates/arch-check.json` with the values, the extra kind, the tree and the config place of `layout.md` (§ Greenfield layout, § Central config place). Drop a kind the project has no use for; add one only by `conventions.md` § 4.

**Brownfield**:
1. Draft config in the scratch dir: `repos` as absolute paths, `languages` from the profile (placeholders filled, see Phase 5), one kind per role seen in the existing dirs, `"baseline_file": null`, no `cards`. Never move a file to fit a kind.
2. `python3 -I <skill>/scripts/arch-check.py --config <draft> blocks`, then `cover` and `deps`. Show blocks, kinds, uncovered files, the pure share and the findings by rule.
3. Change the draft and repeat until `cover` reports no `uncovered-file`, or the owner names what stays out (`exclude_globs` of the language).

## Phase 4: Ask
Trigger: a proposal. One numbered batch, each with a recommended answer; wait.

1. Kinds: names, dirs, `may_import_kinds`, which are `pure`, which wire implementations.
2. Exemptions, each with its reason; `required_globs` (tests and fakes per block); `cards.conventions`: false only when always-loaded rules already hold `conventions.md`.
3. Presets to adopt now, each with the way existing code adopts it (`presets/README.md`).
4. `gates`: the project's compile, lint and test commands, in that order.
5. Where the gate runs: commit hook, CI, or both. CI: how the runner gets the skill dir.
6. Whether this run may commit its files.

## Phase 5: Write
Trigger: the answers. Create only `missing` items, in this order; copy with `cp -n`. The notes below have the same numbers.

| # | Item | From | `ok` when |
|---|---|---|---|
| 1 | Check config | `templates/arch-check.json` | `<check> blocks` exits 0; each `languages` entry equals its `language.json` but for filled placeholders and the owner's additions |
| 2 | Known list | a file holding `[]` | it is a JSON list |
| 3 | Digest | `templates/digest.md` | one row per kind of the config, under the size cap |
| 4 | Map | `templates/map.md` | its front matter has a real `watch:` and `checked:` |
| 5 | Cards | `templates/card.md`, one per kind that needs one | `<check> cards` exits 0 |
| 6 | Dirs and central config place (greenfield) | `layout.md` | the config place exists |
| 7 | Presets the owner chose | `<skill>/profiles/<profile>/presets/`, to the places its `README.md` names | `diff` with the shipped file shows only filled placeholders |
| 8 | Agent instructions | `templates/claude-md-lines.md` | every line is there, and the digest is imported |
| 9 | Loader hook | below | all three events run `card-loader.py`, and its path exists |
| 10 | Gate | `templates/gate-lines.md` | the hook or CI step runs mode `gate` with `<config>` |

**1.** Fill the template as `templates/README.md` says. Then:
- `repos`: from the config's dir; for the default place in one repo both are `../..`.
- `kinds`: greenfield: lay each object of `layout.md` over the template kind of the same name; a kind that the template lacks also needs `repo` and `language`. Brownfield: the agreed draft. Add the exemptions, forbidden imports and per-kind patterns that `layout.md` asks for.
- Placeholders inside a profile's `language.json`: values in `layout.md` § Block and API and from the project.
- `profiles`, `gates` (`name`, `command` as a list, `cwd` a repo alias): set.

**2.** Create it before any `baseline` run: without the file, `baseline` records every finding unasked.

**3–5.** Fill in only what was decided. A section without a decision keeps its `<!-- fill: … -->` line and goes into the report. Map `watch:`: the dirs of the API and wiring kinds. No card for a kind without a decided contract or trap.

**6.** The config place is a source file with an empty object. It is needed for a green gate: with no source file, `cards` fails with `empty-card` for the profile card. git keeps no empty dir: name them in the report.

**7.** Fill the placeholders from the kinds. Existing code adopts a preset as its `README.md` says, never through the known list.

**8.** Beside the template lines add, on a line of its own and without backticks, `@<path of the digest, relative to this file>`: only that import makes the digest always loaded.

**9.** In `.claude/settings.json` of the dir where sessions start; append to existing event lists:
```json
{"hooks": {
  "PreToolUse": [{"matcher": "Read|Edit|Write", "hooks": [{"type": "command", "command": "<loader>"}]}],
  "SessionStart": [{"hooks": [{"type": "command", "command": "<loader>"}]}],
  "PreCompact": [{"hooks": [{"type": "command", "command": "<loader>"}]}]
}}
```
`<loader>`: `python3 -I \"$HOME/.claude/skills/dp-architecture-snapshot/scripts/card-loader.py\"`; a skill found elsewhere: its absolute path. Config not at the default place below the session's dir: add `--config \"$CLAUDE_PROJECT_DIR/<path>\"`.

**10.** The hook file is what `git rev-parse --git-path hooks/pre-commit` prints in the code repo; `chmod +x`. In it write the skill dir as `"$HOME/…"` and `<config>` from that repo's root. It is not committed: each clone repeats this item.

## Phase 6: Prove
Trigger: Phase 5 done, or a config found in Phase 1. In the second case first compare every item of the Phase 5 table and run Phase 2 step 1; without `check`, a yes for a `missing` item runs its row of Phase 5.

1. `<check> cards`, `<check> cover`, `<check> blocks`, then `<check> gate`. Exit 2, or a Python traceback, is a config error: fix what this run wrote, else ask.
2. Findings: show counts by rule, then examples. The owner chooses per group (`SKILL.md` § 5); `check` only shows them:

   | Choice | Do |
   |---|---|
   | Fix now | fix, run `gate` again |
   | Intended | a config rule or an exemption with its reason |
   | Known list | last, when the other groups are settled: `<check> baseline --add` records **all** that is left, so show that list and get the yes for it |

   A failing `gates` command: show its output. Fix it, use the tool's own baseline, or leave the gate out with the owner's yes.
3. Loader, from the session's dir, for one real source file `F` (relative path). It prints the card names of each call until none is left:
   ```sh
   D=$(mktemp -d); F=<file>
   while out=$(printf '{"session_id":"init","hook_event_name":"PreToolUse","tool_name":"Read","cwd":"%s","tool_input":{"file_path":"%s"}}' "$PWD" "$(realpath "$F")" | CLAUDE_PROJECT_DIR="$PWD" python3 -I <skill>/scripts/card-loader.py --state-dir "$D"); [ -n "$out" ]; do echo call; printf '%s\n' "$out" | grep -o '<!-- card: [^>]*-->'; done
   ```
   Expected: the project cards that match, the profile card, `conventions.md` unless turned off; several calls are normal (`SKILL.md` § 8). Add the hook's `--config`, if it has one. The owner sees in `/hooks` that Claude Code loaded the hook; until then `unverified`.
4. Commit hook: `git hook run pre-commit` exits as `gate` does.
5. Not with `check`. With the owner's yes from Phase 4: commit the files by path, then `<check> stamp <map> <flow docs>` for each doc compared with the code in this run, and commit the stamp. Before the first commit `stamp` fails, and `stale` reports an error for the map. Without the yes both go to the owner's list.

## Phase 7: Report
1. One table, the language servers and the ten items of Phase 5: item → `ok` | `created` | `differs (left as is)` | `missing (owner said no)` | `unverified: <why>`.
2. Open fill markers: `grep -rn 'fill:' <snapshot dir>`, and every `<…>` left in the config and presets. `<name>` in the digest's dir column and `(?P<block>` in the config are no markers.
3. Known list: count by rule, or empty.
4. By hand: the sections to fill, a new session for plugins, the hook in each clone, unverified presets (`presets/README.md`, column Verified), commits and stamps left open.
