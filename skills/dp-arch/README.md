# dp-arch: one rule set for planning, review and the architecture snapshot

dp-arch holds what is the same in every project: the rules, the steps of the commands, the check and the review script. A project holds its own facts (kinds, blocks, map, flows, cards, exceptions) and three short command files that attach the shared steps.

## The concept

The ideas that the rules, the steps and the tables below follow from:

1. **The code is the source.** What the check can print from it (blocks, kinds, APIs, imports) is written in no doc, and a rule that it can check stands in the check config. A doc holds only what the code cannot show; a map or a flow doc carries a stamp, the commit at which it was last compared with the code (`snapshot/files.md`).
2. **One fact has one home**; every other place points to it. A generic rule lives only in a rule file here and is cited by its number: a project never copies one.
3. **One rule has one gate**, the strongest that can hold it. A gate sees only a part of a rule, so review judges every structure and design rule; a code convention is left to its gate (`rules/gates.md`).
4. **The plan settles the structure, so coding decides none.** In a planned step a coder gets the structure rules only through the plan and the cards; a smaller thing that no plan names is placed by `rules/structure.md` § 4 and the map.
5. **Nothing comes from memory.** A plan, a snapshot doc and a review result state only what was run or read for them, and a stale doc is a claim (`parts/ground.md`). A run that judges, a reviewer or the fresh reader of a plan, gets files and never a conclusion.
6. **The owner decides** what the map and the rules leave open in architecture and domain, every exception to a rule and every risk; never a technical detail (`plan/decide.md`).
7. **Nothing starts by itself.** The owner types every command; a session that reaches one in a plan says so and stops.
8. **The project's own wins**: its rule or recorded exception over a rule here, its part over the shared steps of a command.

## The whole in one picture

```text
  the code       check config  <----- the owner decides: kinds, exemptions
     |           kinds table,
     |           exemptions,   <----- profiles/<language>/language.json
     |           patterns, gates
     v                v
  +----------------------------------------------------------------+
  | arch-check.py                                                  |
  |   gate           the code against the config, at each commit   |
  |   stale, stamp   the map and the flow docs against the code    |
  |   status, blocks, digest, cards-for, refs: the ground          |
  +----------------------------------------------------------------+
     |               |               |               |
     v               v               v               v
    plan ---------> steps --------> review -------> snapshot
  [plan.md]          ^            [review.md]     [snapshot.md]
     ^               |               ^               |
     '---------------+---------------'               v
  rules/, the cards of a profile and of the project  map, flow docs:
                                                     true again, stamped
  [...]: the project's part of a command, attached last
```

Read it top-down. The config holds the code: the gate. The code holds the docs: one whose watched files changed is stale until it is compared and stamped again. The kinds table is the one home of the import rules between kinds and blocks (`rules/structure.md` § 6).

## The flow

| When | Type | It |
|---|---|---|
| Once per project; again to check the set-up | `/dp-arch`, `/dp-arch check` | Links this dir into the project and writes the files that the table "What a project holds" gives to it: only what is missing. With `check` it writes nothing: it compares, proves and reports |
| Before a change of structure | `/dp-arch-plan <goal>` | Grounds the change in the snapshot, settles the structure by the rules, writes a dated plan dir with its plan file, whose steps are checkboxes |
| While coding | nothing | The project's rule file makes a session read the cards of a file before its first edit, run the gate before a commit, and work a plan step as `plan/form.md` says |
| After the change | `/dp-arch-review <range or plan file>` | Reviews the commits against the plan and every structure and design rule. `overview` and `full` review the tree |
| Then | `/dp-arch-snapshot` | Runs the check, refreshes and stamps the stale docs, writes what the change is the first to need |

A command file in the project is a numbered list of the files it attaches; those of plan and snapshot first print the state of the structure. Read it to see what the command does; add or remove a line to change it. When such a print fails (no link, a broken config), the command stops with the script's message: type `/dp-arch check`.

## Data flow

Plan, snapshot and each review run start from the ground (`parts/ground.md`): the code and the config as `arch-check.py` prints them (`status`, `blocks`, `digest`; `refs` for a file that moves), the map, the flow docs and the cards. Then:

| Stage | Reads | Writes | Read next by |
|---|---|---|---|
| Plan: decide | the rule files; the API files of the blocks in scope; the owner's answers to one batch of questions | the Architecture section of the plan file, which fixes what crosses steps (its lines: `plan/template.md`); Decisions | every step; the review |
| Plan: cut the steps | that section; for a plan with a new variant or many steps, the findings of a fresh reader, who gets the plan file and none of the reasoning | Steps, each with its outcome, files and check; the last two: review, snapshot | whoever works a step |
| A step, no command | its line and the Architecture section; the cards of each file it edits, with the rule files they include (`cards-for`) | code; the config entry, map section, flow doc or card it names; its tick; one commit, after `gate` passed, whose subject ends with `(<plan slug> <step id>)` | the review: it finds the plan's commits by that ending |
| Review | a clone of the commit under review, cut into slices (`arch-review.py scope`); per reviewer run a slice read whole, the rule files, the cards, the map, the flow docs, the plan | a result per slice; what no run read (`arch-review.py gate`); after a merge run, one report (`arch-review.py report`), for a plan in the plan's dir | the owner: each finding is fixed or decided |
| Snapshot | `all`; for each doc that `stale` names, what changed in its watched files since its stamp | that doc, made true and stamped; the map, flow doc or card that the change is the first to need | the ground of the next plan |

## Expectations

### What dp-arch is built to hold

The ideas of § The concept, and:

| Requirement | Held by |
|---|---|
| A review of the whole, in any project: how the blocks, their APIs and their connections fit; of the tree, a range or a plan | `review/scope.md`; `review/reviewer.md` § Boundaries, § Checks |
| Several languages, each by its profile | the row `profiles/<language>/` of § The parts of this dir |
| One concern per file; what several commands need is attached by each with an `@` line, never copied | § The parts of this dir |
| No session hook: between commands a session acts only by the project's always-loaded rule file | `templates/rules-dp-arch.md` |
| A plan is one dated dir that holds all of it; its file has one template, and the state of a step is its checkbox | `plan/form.md` rules 1 and 2, `plan/template.md` |
| A size is advice | `plan/form.md` rule 7, `plan/steps.md` |
| Planning is short in model time: no code is read only to name a step's files, and no step is carried out to write the plan. Tool time goes where it raises quality: the language server, one fresh reader | `plan/steps.md`, `plan/decide.md` |
| Simple for the owner: four commands, and the questions of a plan in one batch, each with a recommended answer | § The flow; `plan/decide.md` |
| Nothing before it is needed | § What a project holds; `snapshot/files.md` § Written when first needed |

### What it expects, and what it does not do

It expects:
- of the host: `python3`, `git`, both scripts on PATH;
- of the project: a git repository; kinds that cover every source file; its own compiler, linter and tests, named in the config's `gates`; a working language server per language. dp-arch ships settings and proves that a tool answers; it installs none;
- of the owner: to type each command, to answer a plan's questions, and to say yes before a kind, an exemption or an entry of the known list is recorded;
- of a session: to follow the project's rule file, and to say "none" or "unproven" where nothing was run or read.

It does not:
- see more than its gates see: each profile's `layout.md` § Traps of the structure check lists what the check misses, and a code convention without a gate is held by nothing;
- review single lines: correctness, style and test detail stay with the project's code review. The review is static and reads only what is committed;
- stop a commit by itself: without a git hook or a CI step, the gate runs only where a session follows the rule file;
- fix or decide: a review reports, and an agent proposes an exception, never decides it;
- notice a doc that turned false while none of its watched files changed.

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

In a session both scripts are called by bare name: the install script of the common repo links them into `~/.local/bin` (`README.md` § Install there). A git hook and the prints of a command file call `arch-check.py` through the project's link (`templates/gate-lines.md`, `templates/skeleton-plan.md`).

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

A project's own rules (map, cards, config) hold for every command. Its own procedure for one command is its part, attached by the last line of that command's file.

## One rule set, three readers

| Rule file | Planning | Coder | Review |
|---|---|---|---|
| `structure.md`, with the set `store` also `structure-store.md` | attached by the plan command | only through its plan step or a card | every rule is judged |
| `design.md`, with the set `store` also `design-store.md` | attached by the plan command | with the language card | every rule is judged |
| `code.md` | with the cards, for the types the plan names | with the language card | by-catch only: its gates hold it |
| `gates.md` | attached by the plan command | – | read |
| Cards, the project's and the profile's | of the files the plan touches | of the file it edits, before the first edit | of the files of each slice |

The cards come from `arch-check.py cards-for <file>`, which prints a card, then the rule files its `include:` names, with their part in each rule set of the config.
