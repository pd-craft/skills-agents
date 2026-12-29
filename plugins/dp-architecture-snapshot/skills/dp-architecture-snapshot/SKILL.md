---
name: dp-architecture-snapshot
description: Keeps a project's architecture snapshot true (block map printed from the code, structure rules checked at a commit gate, digest, map, flows and rule cards that say when they were last checked). Load before planning or designing against the architecture; before a step that adds, moves or removes a file, block, kind or boundary that its plan does not name; before reviewing a block of commits or a pull request against the architecture; when a commit gate or `arch-check.py` reports a finding; when a session starts with "Architecture snapshot not clean" or a snapshot doc is stale; before editing a snapshot doc, a rule card or the check config; and when setting a project up with a snapshot.
allowed-tools: Bash(arch-check.py:*)
---

# Architecture snapshot

`<check> <mode>` below is `arch-check.py --config <config> <mode>`; `<config>` is the project's check config, by default `docs/architecture/arch-check.json`. Call the script by bare name, the form this skill's permission rule matches: in a session the plugin's `bin/` is on the Bash tool's PATH (outside a session: `reference.md` § The check).

The project's CLAUDE.md wins. This skill holds the method, the generic rules, the check and the card loader; everything about one project stays in that project.

## 1. Three classes of fact

| Class | What | Kept true by |
|---|---|---|
| Derived | Blocks, their kinds, files, APIs and imports | Printed from the code by mode `blocks`; never written into a doc |
| Checked | Which kind may import what, API boundaries, wiring, text that hides a dependency, required files where asked for | Rules in the check config; mode `gate` at every commit |
| Described | What code cannot show: digest, map, flows, cards | `watch:` and `checked:` in the front matter of the watched docs (map, flows), compared with the code by mode `stale`; `paths:` in a card, which mode `cards` checks to match files |

A fact that can be derived is not described; a rule that can be checked is not left to a doc.

## 2. Snapshot files

| File | Holds | Never holds |
|---|---|---|
| Check config | The checked rules; exemptions, each with its reason | A finding that is still to be fixed |
| Known list | Findings still to be fixed | Anything intended |
| Digest (always loaded) | One row per kind: dir, boundary, what it may import; a pointer to the map | Reasons, values, block names |
| Map | What places new work: rules across kinds; naming and placing rules; what adding a file, a block, a kind or a flow doc takes beyond `conventions.md`; who owns which state and thread, once there is more than one owner; intended exceptions the config cannot express, with reasons; pointers to flows, cards and decisions | An inventory (blocks, files, symbols, state fields), a feature description, plan content, a finding, a value, a rule of a rule file of this skill (§ 8) |
| Flow (one per end-to-end path) | The hops between blocks and API dirs, the thread of each hop, the failure branches, the measuring points, the flow's budget or the pointer to it | Steps inside one block |
| Card (one per block or language) | What matters only while editing the files its `paths:` match: contracts, traps, patterns to follow, each with its gate in brackets when it has one | Import rules, values that the project's decisions doc holds |

- One fact has one file; the others point to it. The digest's kind table repeats the config: change both in the same step.
- Digest, map and flows name kinds, blocks and API dirs, never a file or a symbol. A doc that needs a file name to be understood shows a missing naming or placing rule: write the rule.
- Size: only what is always loaded needs a cap (the digest, a skill's main file). Map, flows and cards get one only when the project sets it. A card should also fit the hook limit: of a longer one the loader sends only the path (`reference.md` § Card loader).

## 3. Who reads what
- **Planning** reads what § 4 lists, the coder's rules and cards too. It settles kinds, blocks and file places, who owns what, the types and contract of each new or changed API, and how the design rules apply (effects, state flow, tests, measuring), and writes that into the plan, so that implementing decides no structure. How a plan is written stays with the project's planning rules.
- **Implementing** reads its plan step, what the loader brings for the files it edits (the block's and the language's card, `code-rules.md`, `architecture-code-rules.md` and `code-conventions.md`), and the project's decisions doc for values. `gate` checks the result.
- **Review** checks the code against the plan, the structure rules and the design rules (§ 4). A rule of `conventions.md` or `architecture-conventions.md` reaches the coder only through the plan or a card: a break of one that neither carried is a finding against the plan, not the code.
- A fact needed only while editing one block goes to that block's card or to the decisions doc, never to the map.

## 4. Moments

| Trigger | Action |
|---|---|
| Session starts with "Architecture snapshot not clean: …" | Planning or structure work ahead: run `<check> all` for the details. Other work: go on |
| Plan or design | 1. `<check> status`. 2. For each stale doc the plan rests on: refresh it (below). 3. Ground the plan in `<check> blocks`, the digest, the map and the flows it touches. 4. Read `conventions.md`, `architecture-conventions.md`, `code-rules.md`, `architecture-code-rules.md` and `code-conventions.md` of this skill dir and the cards of the blocks and languages the plan touches (a profile's: `profiles/<name>/cards/`). 5. Name in the plan each kind and block that is added, moved or removed, the dir of each new file, and the config and snapshot docs each step changes; a new kind or an exception goes to the project's owner |
| A step adds, moves or removes a file, block, kind or boundary | Its plan names it: follow the plan. It does not: place it by `conventions.md` § 2 to § 4, `architecture-conventions.md` § 2 and the map. Either way the config and the docs that describe it change in the same step; then `<check> all` |
| Commit | `<check> gate`; commit only on exit 0. It reads the working tree, not the git index. Code conventions are checked only by `gate`, here and in CI (order: § 7); set-up lists them once with mode `lint`. Never at session start, while planning or by hand. While coding, the language server's diagnostics and the cards guide |
| A block of commits or a pull request is reviewed | With its head checked out and clean: 1. `<check> all` and the project's tests. 2. Plan against commits, both ways (`git diff --name-status <base>...<head>`, `<check> blocks`): what the plan names is there, and each file, block, kind and import between blocks that the commits add is one the plan names; so is each change of an API and, where the plan decides names, each other public name. 3. The changed code against the design rules of `code-rules.md`, of `architecture-code-rules.md` and of the cards of the changed files, its structure against `conventions.md`, `architecture-conventions.md`, the digest and the map: every line, also one with a gate (§ 6). Of the code conventions only the result of `gate` at this head, in CI or, without one, run once here: a failure of mode `lint`, the compiler or the linter is listed apart; a gate that stopped before them leaves the conventions "not checked". 4. Digest, map and flows still hold for what changed: `stale` sees only their watched files. How a finding is written and who fixes it stays with the project's review rules |
| The owner or an approved plan step asks for an architecture review of the tree or a range (not the review of a block of commits: the row above) | The command `/dp-architecture-snapshot:review` |
| Work closes | `<check> stale`; refresh each doc it names |

**Refresh** a stale doc: read what changed in the watched files since its `checked:` commit, correct the doc and, with the code committed, run `<check> stamp <doc>`. `stale` compares commits: a doc stamped before its code is committed turns stale at that commit. Never stamp a doc that was not compared with the code.

**Language server first**: before a snapshot is created or refreshed, each language of the project has a working language server; text search misses callers and types. Which one and how to prove it answers: the profile's `layout.md`.

## 5. Findings
- A finding is fixed, or the project's owner calls it intended. Intended: a config rule changes, or an exemption is added with its reason. An agent proposes either and never decides it.
- The known list is a to-do list that only shrinks. It is no rule, permission or precedent: new code never copies what it lists.
- The list holds structure findings and, counted apart, those of `lint` patterns; each entry names its mode. A fixed finding fails that mode until `<check> baseline` takes it off the list; commit the list with the fix. What a compiler or linter reports in existing code never goes on the list: it is adopted as the preset's `README.md` says (the tool's own baseline, changed lines only, or one setting or target after the other).
- Only `<check> baseline --add` puts findings on the list, in a new list too: only with the owner's yes.

## 6. One rule, one gate
- **Structure** is where a thing lives and what it may depend on: kinds, blocks, APIs, import direction, cycles, the purity of a kind, wiring, the place of a port, a switch or the config, and a text pattern that keeps every dependency visible to the check. A **design rule** shapes logic, effects, state flow, tests and measuring: that group of `code-rules.md`, all of `architecture-code-rules.md`, and each card line that is no code convention. A **code convention** is how a line or a type is written inside its place: absence, null and expected failure, pointers, the mutability of a type, a mutable static (a service reached through one breaks a design rule), literals, user-visible text. A card keeps these under a heading that says so; one that stands elsewhere is a convention all the same.
- The architecture state (`all`, `status`, the session-start line) counts structure only. The `; lint <n>` of `status` is for the next commit, no input to a plan; planning reads the code conventions only to write the types it names.
- A text pattern marked `lint` is the linter of last resort: for a convention that no compiler setting and no linter rule of the language holds.
- A rule has one gate, the strongest that can hold it (`conventions.md` § 6); the structure check there is this script.
- A line of a rule file (§ 8) or of a card ends with its gate in brackets: the gate that reports a break by itself, where the project has turned it on (a preset adopted, a pattern in the config). It sees only a part of a rule (imports, file names, single lines), so review checks every line of structure and of a design rule, with or without a bracket.
- A plain ban is stated once, with the setting that holds it (a compiler or linter preset, a pattern of the config). A card repeats it only as the pattern to write instead.

## 7. The check

| Mode | Answers |
|---|---|
| `deps` | Does an import break a direction, an API boundary, wiring, purity or a ban, or close a cycle? |
| `cover` | Does every source file belong to a kind, and does every block hold its required files? |
| `cards` | Do card paths match files without overlap, do sizes hold? Advice, no finding: a card the loader can send only by path. |
| `text` | Does a source line match a forbidden pattern of the structure? |
| `stale` | Which watched docs describe files that changed since they were checked? |
| `all` | The five above in one run, the structure; a stale doc is no finding |
| `lint` | Does a source line match a pattern marked `lint`, a code convention? |
| `status` | How many new, fixed, stale and known findings of the structure, on one line? With a lint pattern in the config, `; lint <n>` follows |
| `blocks` | Which blocks exist, with kinds, file count, API, purity and imports? |
| `baseline` | Writes the known list: creates it, drops what is fixed; `--add` also records new findings |
| `stamp <doc>…` | Sets `checked:` of the named docs to the current commit |
| `gate` | May this be committed? The four structure checks, `lint`, then the project's own commands in order (compiler, linter, tests), stopping at the first failure; stale docs are only reported |

A mode that checks (`deps`, `cover`, `cards`, `text`, `lint`, `all`, `gate`) exits 1 on a finding, and `baseline` when it left one out; `gate` exits with the code of a failed command. 2 is a usage or config error. `--json` works with every mode but `gate`.

## 8. More, read when needed

| File of this skill | Read |
|---|---|
| `conventions.md` | When planning, placing and reviewing: the generic structure rules. A project never copies them |
| `code-rules.md` | When planning and reviewing; while coding it comes with the language card: the generic code rules. A project never copies them |
| `architecture-conventions.md` | With `conventions.md`: the structure rules of the architecture with a store, effects and a functional core |
| `architecture-code-rules.md` | With `code-rules.md`: the design rules of that architecture |
| `code-conventions.md` | With `code-rules.md`: the code conventions |
| `reference.md` | Before editing a check config, when a card or the status line did not come, before editing a profile: config keys, card loader, profiles, files of the skill |
| `profiles/<name>/layout.md` | At set-up and before editing the config of that language: blocks and APIs, traps of the check, the language server |
| `templates/` | When a snapshot file is created: its skeleton |
| `commands/review.md`, `agents/reviewer.md` of the plugin | When an architecture review runs or its rules change: the caller's steps, the reviewer's method, checks and severity |
