---
name: dp-architecture-snapshot
description: Keeps a project's architecture snapshot true (block map printed from the code, structure rules checked at a commit gate, digest, map, flows and rule cards that say when they were last checked). Load before planning or designing against the architecture; before a step that adds, moves or removes a file, block, kind or boundary; when a commit gate or `arch-check.py` reports a finding; when a session starts with "Architecture snapshot not clean" or a snapshot doc is stale; before editing a snapshot doc, a rule card or the check config; and when setting a project up with a snapshot.
allowed-tools: Bash(arch-check.py:*)
---

# Architecture snapshot

`<S>` is `${CLAUDE_SKILL_DIR}/scripts`.
`<check> <mode>` below is `arch-check.py --config <config> <mode>`; `<config>` is the project's check config, by default `docs/architecture/arch-check.json`. Call the script by bare name, the form this skill's permission rule matches: in a session the plugin's `bin/` is on the Bash tool's PATH. A git hook, CI or a project tool does not get that PATH; there the name comes from the link that the install script makes (`README.md` § Install of the common repo, which holds this plugin).

The project's CLAUDE.md wins. This skill holds the method, the generic rules, the check and the card loader; everything about one project stays in that project.

## 1. Three classes of fact

| Class | What | Kept true by |
|---|---|---|
| Derived | Blocks, their kinds, files, APIs and imports | Printed from the code by mode `blocks`; never written into a doc |
| Checked | Which kind may import what, API boundaries, wiring, forbidden text, required files | Rules in the check config; mode `gate` at every commit |
| Described | What code cannot show: digest, map, flows, cards | `watch:` and `checked:` in the front matter of the watched docs (map, flows), compared with the code by mode `stale`; `paths:` in a card, which mode `cards` checks to match files |

A fact that can be derived is not described; a rule that can be checked is not left to a doc.

## 2. Snapshot files

| File | Holds | Never holds |
|---|---|---|
| Check config | The checked rules; exemptions, each with its reason | A finding that is still to be fixed |
| Known list | Findings still to be fixed | Anything intended |
| Digest (always loaded) | One row per kind: dir, boundary, what it may import; a pointer to the map | Reasons, values, block names |
| Map | What places new work: rules across kinds; naming and placing rules; how to add a file, a block, a kind and a flow doc; who owns which state and thread; the budget of each flow that has one; intended exceptions the config cannot express, with reasons; pointers to flows, cards and decisions | An inventory (blocks, files, symbols, state fields), a feature description, plan content, a finding, a rule of `conventions.md` |
| Flow (one per end-to-end path) | The hops between blocks and API dirs, the thread of each hop, the failure branches, the measuring points | Steps inside one block |
| Card (one per block or language) | What matters only while editing the files its `paths:` match: contracts, traps, each rule with its gate | Import rules, values that the project's decisions doc holds |

- One fact has one file; the others point to it. The digest's kind table repeats the config: change both in the same step.
- Digest, map and flows name kinds, blocks and API dirs, never a file or a symbol. A doc that needs a file name to be understood shows a missing naming or placing rule: write the rule.
- Size: only what is always loaded needs a cap (the digest, a skill's main file). Map, flows and cards get one only when the project sets it. A card must also fit the hook limit (§ 8).

## 3. Who reads what
- **Planning** reads the snapshot: digest, map, `blocks`, the flows it touches, `conventions.md`. It settles which kinds and blocks change, who owns what and where new files go. How a plan is written stays with the project's planning rules.
- **Implementing** reads the card of the block it edits, which the loader brings, and the project's decisions doc for values. `gate` checks the result.
- A fact needed only while editing one block goes to that block's card or to the decisions doc, never to the map.

## 4. Moments

| Trigger | Action |
|---|---|
| Session starts with "Architecture snapshot not clean: …" | Planning or structure work ahead: run `<check> all` for the details. Other work: go on |
| Plan or design | 1. `<check> status`. 2. For each stale doc the plan rests on: refresh it (below). 3. Ground the plan in `<check> blocks`, the digest, the map and the flows it touches. 4. Read `conventions.md` of this skill dir. 5. Name in the plan each kind and block that is added, moved or removed; a new kind or an exception goes to the project's owner |
| A step adds, moves or removes a file, block, kind or boundary | Edit the config and the docs that describe it in the same step; then `<check> all` |
| Commit | `<check> gate`; commit only on exit 0. It reads the working tree, not the git index |
| Work closes | `<check> stale`; refresh each doc it names |

**Refresh** a stale doc: read what changed in the watched files since its `checked:` commit, correct the doc and, with the code committed, run `<check> stamp <doc>`. `stale` compares commits: a doc stamped before its code is committed turns stale at that commit. Never stamp a doc that was not compared with the code.

**Language server first**: before a snapshot is created or refreshed, each language of the project has a working language server; text search misses callers and types. Which one and how to prove it answers: the profile's `layout.md` (§ 9).

## 5. Findings
- A finding is fixed, or the project's owner calls it intended. Intended: a config rule changes, or an exemption is added with its reason. An agent proposes either and never decides it.
- The known list is a to-do list that only shrinks. It is no rule, permission or precedent: new code never copies what it lists.
- A fixed finding fails the check until `<check> baseline` takes it off the list; commit the list with the fix.
- `<check> baseline --add` puts new findings on the list: only with the owner's yes.

## 6. One rule, one gate
- `conventions.md` § 7 says which gate a rule gets; the structure check there is this script.
- The rule's line in its card names that gate, or says it has none.
- Import boundaries are checked here and in no linter.

## 7. The check

Every mode exits 2 on a usage or config error. `--json` works with every mode but the last.

| Mode | Answers | Exit |
|---|---|---|
| `deps` | Does an import break a direction, an API boundary, wiring, purity or a ban, or close a cycle? | 1 on a finding |
| `cover` | Does every source file belong to a kind, and does every block hold its required files? | 1 on a finding |
| `cards` | Do card paths match files without overlap, do sizes hold, can the loader send every card? | 1 on a finding |
| `text` | Does a source line match a forbidden pattern? | 1 on a finding |
| `stale` | Which watched docs describe files that changed since they were checked? | 0 |
| `all` | The five above in one run | 1 on a finding; a stale doc is none |
| `status` | How many new, fixed, stale and known findings, on one line? | 0 |
| `blocks` | Which blocks exist, with kinds, file count, API, purity and imports? | 0 |
| `baseline` | Writes the known list: creates it, later drops what is fixed; `--add` also records new findings | 1 when it left a finding out |
| `stamp <doc>…` | Sets `checked:` of the named docs to the current commit | 0 when all are stamped |
| `gate` | May this be committed? The four checks, then the project's own commands in order, stopping at the first failure; stale docs are only reported | 1 on a finding, else the failed command's code |

The header of `<S>/arch-check.py` is the one home of the config keys, their syntax and the exact exit codes; read it before editing a config. What the key groups are for:

| Keys | Purpose |
|---|---|
| `repos`, `languages` | Where code and docs are; how files and imports of a language are recognised; what counts as impure |
| `kinds` | The structure rules, one entry per kind |
| `exemptions` | Intended exceptions by file, with reasons |
| `cards` | Where cards are, which docs are watched, size caps, the switch for `conventions.md` as a card |
| `profiles` | The language profiles in force |
| `gates` | The project's own commands for the gate: compile, lint, tests |
| `baseline_file` | Where the known list is |

A gate command started from a git hook inherits `GIT_DIR` and `GIT_INDEX_FILE`: a command that runs git in another repo must unset them or set its own.

## 8. The card loader

`<S>/card-loader.py` is a Claude Code hook. The plugin's `hooks/hooks.json` runs it on the three events below; a project's settings only enable the plugin, and a loader hook of their own would send every card twice. Its docstring says how it finds the config; without `card_globs` in the `cards` section it sends no card.

| Event | Does |
|---|---|
| `PreToolUse` on `Read`, `Edit`, `Write` | Adds the cards whose `paths:` match the file, each once per session and agent |
| `SessionStart` | Forgets what was sent; adds the status line when the snapshot is not clean |
| `PreCompact` | Forgets what was sent |

- Order: project cards, profile cards, then `conventions.md`. A project card replaces a profile card of the same file name.
- `conventions.md` goes out with the first file that a project or profile card matches. A project whose always-loaded rules already hold its content sets `cards.conventions` to false.
- One hook call sends at most `HOOK_CONTEXT_LIMIT_CHARS` characters (`<S>/arch_common.py`). Cards that do not fit go out with the next matching call; a card longer than the limit is never sent, and `cards` reports it. So keep a card well under the limit, and split a long one by path.
- A hook failure is one line on stderr and no card: after an expected card did not come, read it by hand.
- No card and no status line in any session: the plugin is not loaded, and Claude Code does not say so. Either the host does not know the marketplace (`claude plugin marketplace list --json` lacks `dp-skills`: `README.md` § Install of the common repo), or the session did not start in the dir whose settings enable the plugin.
- What was sent is kept in the plugin's data dir, one small file per session and agent; files of old sessions stay and may be deleted.

## 9. Languages and profiles
- The check and the loader know no language. A language is a `languages` entry in the config, plus the cards of the profiles the config names.
- A profile (`profiles/<name>/`, § 10) is the place for the language's config entry, `layout.md` (how a block and its API are written, known traps, the language server and the command that proves it answers), a rule card, and compiler and linter presets.
- Promotion: a rule enters a profile only when it names no project noun, has a recorded reason, a second project has used it, and the owner said yes to it. The language forms of the principles in `conventions.md` need no promotion.

## 10. Files of this skill

| Path | Holds |
|---|---|
| `conventions.md` | The generic structure and code rules; a project never copies them |
| `scripts/` | The check, the card loader, what they share, and their tests (`python3 -m unittest discover -s <S>/tests`) |
| `templates/` | Skeletons of the snapshot files |
| `profiles/<name>/` | § 9; `kotlin`, `cpp`, `typescript` |
| `commands/init.md` of the plugin | The init command `/dp-architecture-snapshot:init`: sets a project up, or checks one that is set up |
