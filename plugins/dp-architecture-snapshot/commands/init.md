---
description: "Set a project up with the architecture snapshot (skill dp-architecture-snapshot): language servers, check config, digest, map, cards, compiler and linter presets, plugin entry, commit gate. Overwrites nothing; with `check`, or on a project already set up, it only checks and reports."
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

Stop the run when: this host does not know the marketplace (Phase 1, first row; with `check`, report item 9 as `missing` and go on); the project is no git repository and the owner wants none (`stale`, `stamp` and the hook need git).

## Names used below
- `<skill>`: `${CLAUDE_PLUGIN_ROOT}/skills/dp-architecture-snapshot`. A shell variable does not outlive one Bash call: write paths out in every command.
- `<config>`: `docs/architecture/arch-check.json` in the docs repo, unless the project has one elsewhere. Snapshot dir: the config's dir; unless the project names them otherwise it holds `digest.md`, `map.md`, `cards/`, `flows/` and `known-findings.json`.
- `<check> <mode>`: `arch-check.py --config <config> <mode>`, by bare name: the plugin's `bin/` is on the Bash tool's PATH.
- Common repo: the repo that holds this plugin; its `README.md` § Install sets a host up.

Read before Phase 1: `<skill>/SKILL.md`, `conventions.md`, `architecture-conventions.md`, `code-rules.md`, `architecture-code-rules.md`, `code-conventions.md`, `reference.md`, `templates/README.md`, and the docstring of `scripts/arch-check.py` (config keys). Before Phase 3: `layout.md` and `presets/README.md` of each profile in question.

## Phase 1: Look
Trigger: always. Writes nothing.

| Find | How |
|---|---|
| Marketplace on this host | `claude plugin marketplace list --json` names `dp-skills`. If not: point to § Install of the common repo; without it the plugin is missing from every session and no message says so |
| Repos | `git rev-parse --show-toplevel`; one repo, or a docs repo beside a code repo: ask when unclear |
| Languages | `git ls-files -co --exclude-standard \| sed -n 's/.*\.//p' \| sort \| uniq -c \| sort -rn \| head -15`, matched with `extensions` in each profile's `language.json` |
| Build, compiler and linter configs | the files that each `presets/README.md` names under "Goes to", the project's build files, CI files, `git rev-parse --git-path hooks/pre-commit` |
| Import boundaries already held by a linter | its config; propose to drop these linter rules, since the structure check holds import boundaries (`conventions.md` § 6) |
| Existing snapshot | `<config>`, or `git ls-files '*arch-check.json'`; the files it names |
| Agent instructions | `CLAUDE.md`, `AGENTS.md`, `.claude/settings.json`, `.claude/settings.local.json`, `.claude/agents/` in the dir where sessions start |

Output: a short table of these, with **greenfield** (no or almost no source) or **brownfield**. A language without a profile: the minimum of `templates/README.md`, no card, no preset, `unverified: no profile`.

Next: a config that loads (`<check> blocks` exits 0) → Phase 6. A config that does not load → show the error, ask. No config: `check` → report every item `missing`, stop; else Phase 2.

## Phase 2: Language servers
Trigger: each language found or planned. Source: `layout.md` § Language server of its profile.

1. Run the proving command there, then the LSP proof (tool `LSP`; deferred: `ToolSearch select:LSP`). A greenfield project has no code to ask about: `unverified: no source yet`.
2. Missing or silent: show the install steps of that section and of the skill it names; ask; on yes run them, then step 1 again. A plugin loads at the next session start: the LSP proof stays `unverified: needs a new session`.
3. No working server in a brownfield project: go on only when the owner says so, and report it.

## Phase 3: Propose
Trigger: Phase 2 done. Writes only a draft in a scratch dir.

**Greenfield**: the kinds of `templates/arch-check.json` with the values, the extra kind, the tree and the config place of `layout.md` (§ Greenfield layout, § Central config place). Drop a kind the project has no use for, from every `may_import_kinds` too; add one only by `conventions.md` § 4.

**Brownfield**:
1. Draft config in the scratch dir: `repos` as absolute paths, `languages` from the profile (placeholders filled, see Phase 5), one kind per role seen in the existing dirs, `"baseline_file": null`, no `cards`. Never move a file to fit a kind.
2. `arch-check.py --config <draft> blocks`, then `cover` and `deps`. Show blocks, kinds, uncovered files, the pure share and the findings by rule.
3. Change the draft and repeat until `cover` reports no `uncovered-file`, or the owner names what stays out (`exclude_globs` of the language).

## Phase 4: Ask
Trigger: a proposal. One numbered batch, each with a recommended answer; wait.

1. Kinds: names, dirs, `may_import_kinds` (the state API is a kind of its own), which are `pure`, which wire implementations.
2. Exemptions, each with its reason.
3. Presets and lint patterns to adopt now, each with the way existing code adopts it (`presets/README.md`; a lint pattern: the known list).
4. `gates`: the project's compile, lint and test commands, in that order.
5. Where the gate runs: commit hook, CI, or both. CI: how the runner gets the common repo.
6. Whether this run may commit its files.

## Phase 5: Write
Trigger: the answers. Create only `missing` items, in this order; copy with `cp -n`. The notes below have the same numbers.

| # | Item | From | `ok` when |
|---|---|---|---|
| 1 | Known list | a file holding `[]` | it is a JSON list |
| 2 | Check config | `templates/arch-check.json` | `<check> blocks` exits 0; each `languages` entry equals its `language.json` but for filled placeholders and the owner's additions and removals |
| 3 | Dirs and central config place (greenfield) | `layout.md` | the config place exists |
| 4 | Digest | `templates/digest.md` | one row per kind of the config, under the size cap |
| 5 | Map | `templates/map.md` | its front matter has a real `watch:` (`checked:` is set in Phase 6, step 5) |
| 6 | Cards | `templates/card.md`, one per block that needs one | `<check> cards` exits 0 |
| 7 | Presets the owner chose | `<skill>/profiles/<profile>/presets/`, to the places its `README.md` names | `diff` with the shipped file shows only filled placeholders |
| 8 | Agent instructions | `templates/claude-md-lines.md` | every line is there, and the digest is imported |
| 9 | Plugin entry | below | the marketplace is on this host, `enabledPlugins` holds the line, and no hook in the project's or the user's settings runs `card-loader.py` |
| 10 | Gate | `templates/gate-lines.md` | the hook or CI step runs mode `gate` with `<config>` |

**2.** Fill the template as `templates/README.md` says. Then:
- `repos`: from the config's dir; for the default place in one repo both are `../..`.
- `kinds`: greenfield: lay each object of `layout.md` over the template kind of the same name; a kind that the template lacks also needs `repo` and `language`. Brownfield: the agreed draft. Add the exemptions, forbidden imports and per-kind patterns that `layout.md` asks for.
- Placeholders inside a profile's `language.json`: values in `layout.md` § Block and API and from the project.
- `profiles`, `gates` (`name`, `command` as a list, `cwd` a repo alias): set.

**3.** The config place is a source file with an empty object. It is needed for a green gate: with no source file, `cards` fails with `empty-card` for the profile card. git keeps no empty dir: name them in the report.

**4–6.** Fill in only what was decided. Map § Naming and § Where a thing goes: from the tree of `layout.md` § Greenfield layout. A section without a decision keeps its `<!-- fill: … -->` line and goes into the report. Map `watch:`: the dirs of the API and wiring kinds. No card for a block without a decided contract or trap.

**7.** Fill the placeholders from the kinds. Existing code adopts a preset as its `README.md` says (`SKILL.md` § 5).

**8.** The template's `@` line stays on a line of its own and without backticks: only that import makes the digest always loaded.

**9.** Only when the first row of Phase 1 holds. In `.claude/settings.json` of the dir where sessions start (a session started in a subdirectory does not apply it):
```json
{"enabledPlugins": {"dp-architecture-snapshot@dp-skills": true}}
```
- Hook entries that run `card-loader.py` come out in the same change: the plugin brings the loader, and both together send every card twice. Name a loader file left without a caller in the report.
- A link or dir `~/.claude/skills/dp-architecture-snapshot` lists the skill a second time: report it for removal.
- Config not at the default place below the session's dir: add `"env": {"DP_ARCHITECTURE_SNAPSHOT_CONFIG": "<path from that dir>"}`.
- An agent file that preloads the skill names it in full: `skills: [dp-architecture-snapshot:dp-architecture-snapshot]`.

**10.** The hook goes into the code repo, with `<config>` from that repo's root. It is not committed: each clone repeats this item. It finds the check through the link of the install script, never through the plugin: Phase 6 step 4 shows whether the link is there.

## Phase 6: Prove
Trigger: Phase 5 done, or a config found in Phase 1. In the second case first compare every item of the Phase 5 table and run Phase 2 step 1; without `check`, a yes for a `missing` item runs its row of Phase 5.

1. `<check> cards`, `<check> cover`, `<check> blocks`, then `<check> gate`. Exit 2, or a Python traceback, is a config error: fix what this run wrote, else ask.
2. Findings in two groups, structure first: `<check> all`, counts by rule, then examples. Then lint apart: `<check> lint`, counts by pattern message, never added to the structure count (`SKILL.md` § 6). The owner chooses per group of findings (`SKILL.md` § 5); `check` only shows them:

   | Choice | Do |
   |---|---|
   | Fix now | fix, run `gate` again |
   | Intended | a config rule or an exemption with its reason |
   | Known list | last, when the other groups are settled: `<check> baseline --add` records **all** that is left, structure and lint, so show that list and get the yes for it |

   A failing `gates` command: show its output. Fix it, use the tool's own baseline, or leave the gate out with the owner's yes.
3. Loader, from the session's dir, for one real source file `F` (relative path). It prints the card names of each call until none is left:
   ```sh
   D=$(mktemp -d); F=<file>
   while out=$(printf '{"session_id":"init","hook_event_name":"PreToolUse","tool_name":"Read","cwd":"%s","tool_input":{"file_path":"%s"}}' "$PWD" "$(realpath "$F")" | CLAUDE_PROJECT_DIR="$PWD" python3 -I <skill>/scripts/card-loader.py --state-dir "$D"); [ -n "$out" ]; do echo call; printf '%s\n' "$out" | grep -o '<!-- card: [^>]*-->'; done
   ```
   Expected: the project cards that match, then `include:code-rules.md`, `include:architecture-code-rules.md`, `include:code-conventions.md` and the profile card; a second call only when they pass the hook limit (`reference.md` § Card loader). Config elsewhere (item 9): set `DP_ARCHITECTURE_SNAPSHOT_CONFIG` for the call too. This proves the script, not the plugin: test item 9 again, and the owner sees in `/hooks` of a new session that the plugin's loader is there; until then `unverified`.
4. Commit hook, without the plugin's `bin/` on PATH, as it runs outside a session. It exits as `gate` does; `arch-check.py: not found`: the link is missing (§ Install of the common repo):
   ```sh
   PATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -vxF '${CLAUDE_PLUGIN_ROOT}/bin' | paste -sd:) git hook run pre-commit
   ```
5. Not with `check`. With the owner's yes from Phase 4: commit the files by path, then `<check> stamp <map> <flow docs>` for each doc compared with the code in this run, and commit the stamp. The map before its first stamp: `templates/README.md`. Without the yes both go to the owner's list.

## Phase 7: Report
1. One table, the language servers and the ten items of Phase 5: item → `ok` | `created` | `differs (left as is)` | `missing (owner said no)` | `unverified: <why>`.
2. Open fill markers: `grep -rn 'fill:' <snapshot dir>`, and every `<…>` left in the config and presets. What stays by design: `templates/README.md`.
3. Known list: structure count by rule, lint count apart (each key starts with its mode), or empty.
4. By hand: the sections to fill, a new session for plugins, the hook in each clone, § Install of the common repo on each other host, unverified presets (`presets/README.md`, column Verified), the card lines whose preset was not adopted (until then review alone holds a design rule, nothing a code convention), commits and stamps left open.
