# dp-arch: one rule set for planning, review and the architecture snapshot

dp-arch holds what is the same in every project: the rules, the steps of the commands, the check and the review script. A project holds its own facts (kinds, blocks, map, flows, cards, exceptions) and three short command files that attach the shared steps. Nothing starts by itself: every command is typed.

## The flow

| When | Type | It |
|---|---|---|
| Once per project; again to check the set-up | `/dp-arch`, `/dp-arch check` | Links this dir into the project and writes the files that the table "What a project holds" gives to it: only what is missing. With `check` it writes nothing: it compares, proves and reports |
| Before a change of structure | `/dp-arch-plan <goal>` | Grounds the change in the snapshot, settles the structure by the rules, writes a dated plan dir with its plan file, whose steps are checkboxes |
| While coding | nothing | The project's rule file makes a session read the cards of a file before its first edit, run the gate before a commit, and work a plan step as `plan/form.md` says |
| After the change | `/dp-arch-review <range or plan file>` | Reviews the commits against the plan and every structure and design rule. `overview` and `full` review the tree |
| Then | `/dp-arch-snapshot` | Runs the check, refreshes and stamps the stale docs, writes what the change is the first to need |

A command file in the project is a numbered list of the files it attaches; those of plan and snapshot first print the state of the structure. Read it to see what the command does; add or remove a line to change it. When such a print fails (no link, a broken config), the command stops with the script's message: type `/dp-arch check`.

## The parts of this dir

| Part | Responsible for |
|---|---|
| `SKILL.md`, `init/` | The command `/dp-arch`: sets a project up, or checks one that is set up |
| `rules/structure.md`, `structure-store.md` | Structure rules: where a thing lives and what it may depend on; placing, naming, adding. The `-store` files hold the part for an architecture with a store, effects and a functional core: the rule set `store`, in force where the config's `rule_sets` names it |
| `rules/design.md`, `design-store.md` | Design rules: logic, effects, state flow, tests, measuring |
| `rules/code.md` | Code conventions: how a line or a type is written |
| `rules/gates.md` | What the three groups are; one rule, one gate; findings and the known list |
| `parts/ground.md` | What plan, snapshot and review run and read before they decide |
| `plan/` | The steps of `/dp-arch-plan`: decide, cut the steps, the form of a plan's dir and file; `reader.md`, the brief of the fresh reader that `steps.md` starts |
| `review/` | The steps of `/dp-arch-review` (scope, slice runs, report) and `reviewer.md`, the agent of its runs |
| `snapshot/` | The steps of `/dp-arch-snapshot`: the check, refreshing a stale doc, what each snapshot file holds |
| `profiles/<language>/` | One language (shipped: `kotlin`, `cpp`, `typescript`, `python`): `language.json` (how the check reads its files and imports), `layout.md` (blocks, APIs, traps of the check, the language server), `cards/` (the rules in the language's form), `presets/` (compiler or type checker and linter settings). The check itself knows no language: a project has one by the `languages` entry of its config, copied from `language.json`, and by the profile's name in `profiles` |
| `templates/` | What a project's files are made from; its `README.md` says how to fill one |
| `scripts/arch-check.py` | Prints the block map and the kind table, checks the rules of the config, is the commit gate, names the stale docs, the cards of a file and what imports or names a file. Its `--help` is the one home of the modes and the config keys |
| `scripts/arch-review.py` | Clones the commit under review, cuts the slices, holds the coverage gate, joins the report. Its `--help`: the modes and the three config keys that only it reads |

In a session both scripts are called by bare name: the install script of the common repo links them into `~/.local/bin` (`README.md` § Install there). A git hook calls `arch-check.py` through the project's link (`templates/gate-lines.md`).

## What a project holds

`<arch dir>` is `docs/architecture` unless the project chose another. Nothing is made as an empty skeleton: a file is written when there is something to put in it. "Mode" is a mode of `arch-check.py`.

| File | Created | Changed | Written by | Checked by |
|---|---|---|---|---|
| `claude-artifacts/dp-arch`, a link to this dir | `/dp-arch`; where the owner has it git-ignored, again in each clone and worktree | never | – | `/dp-arch` |
| `.claude/skills/dp-arch-{plan,review,snapshot}/SKILL.md`, the command files | `/dp-arch`, from `templates/skeleton-*.md` | the owner: a line added or removed | – | `/dp-arch` |
| `.claude/agents/dp-arch-reviewer.md`, a link to `review/reviewer.md` | `/dp-arch` | never | – | `/dp-arch` |
| `.claude/rules/dp-arch.md`, always loaded | `/dp-arch`, from `templates/rules-dp-arch.md` | the owner | – | `/dp-arch` |
| `<arch dir>/arch-check.json`, the check config | `/dp-arch`, from `templates/arch-check.json` and the profile's `language.json`; the owner decides the kinds and the exemptions | whoever does a plan step that changes the structure; a rule or an exemption only with the owner's yes | – | every mode (exit 2 on an error) |
| The known list (the config's `baseline_file`) | whoever gets the owner's yes for the first finding that waits | whoever fixes a finding; a new one only with the owner's yes | modes `baseline`, `baseline --add` | every check mode (`baseline:fixed`) |
| `<arch dir>/map.md` | whoever does the plan step that decides its first fact, from `templates/map.md` | whoever does a plan step that changes what it states; `/dp-arch-snapshot` when it is stale | mode `stamp`, its `checked:` line | mode `stale`; the review |
| `<arch dir>/flows/<name>.md` | as the map, from `templates/flow.md` | as the map | mode `stamp` | mode `stale`; the review |
| `<arch dir>/cards/<name>.md` | whoever does the step that settles a block's contract or trap, once the block has a file: from `templates/card.md` | whoever changes that contract, in the same step | – | mode `cards`; read through mode `cards-for` |
| `<arch dir>/plan.md`, `review.md`, `snapshot.md`, the project's part of a command | the owner, when the project needs a procedure of its own; `review.md` from `templates/review.md` | the owner | – | – |
| A plan's dir with its plan file, `00-plan.md` | `/dp-arch-plan` | whoever does a step ticks it; what else belongs to the plan is added to the dir | – | `/dp-arch-review <plan file>` |
| A review's run dir and its report | `/dp-arch-review` | never | `arch-review.py scope` and `report`; the reviewer's runs | `arch-review.py gate` |
| Compiler and linter presets | `/dp-arch`, those that its step 2 settled, from `profiles/<language>/presets/` | the owner | – | the config's `gates` commands, run by mode `gate` |
| A git `pre-commit` hook, a CI step | `/dp-arch`, where the owner wants one, from `templates/gate-lines.md`; the hook again in each clone | – | – | `/dp-arch` runs the hook |
| Permission rules for the two scripts, in `.claude/settings.json` | `/dp-arch`, where the owner wants them | the owner | – | `/dp-arch` |

A project's own rules (map, cards, config) hold for every command. Its own procedure for one command is its part, attached by the last line of that command's file; it wins over the shared steps.

## One rule set, three readers

| Rule file | Planning | Coder | Review |
|---|---|---|---|
| `structure.md`, with the set `store` also `structure-store.md` | attached by the plan command | only through its plan step or a card | every rule is judged |
| `design.md`, with the set `store` also `design-store.md` | attached by the plan command | with the language card | every rule is judged |
| `code.md` | with the cards, for the types the plan names | with the language card | by-catch only: its gates hold it |
| `gates.md` | attached by the plan command | – | read |
| Cards, the project's and the profile's | of the files the plan touches | of the file it edits, before the first edit | of the files of each slice |

The cards come from `arch-check.py cards-for <file>`, which prints a card, then the rule files its `include:` names, with their part in each rule set of the config.

- A generic rule lives only in a rule file here. A project never copies one; its own rule or recorded exception wins. A rule file is cited for one rule, by its number.
- Planning settles structure, so implementing decides none.
- What the check can print (blocks, kinds, imports) is written in no doc.
