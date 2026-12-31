# Conventions: structure rules for every language

Read when planning, when placing something a plan did not, and at review; a coder gets them only through the plan, rule 1.14 also by the card. The rules for the code itself: `design.md`. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, a part of the structure check or the compiler (§ 6); review checks every rule.
Rules 1.7 to 1.9, 1.13 and 5.2 and two rows of § 2 are in `structure-store.md`: the structure rules of the architecture with a store, effects and a functional core.

- **Block**: the files of one concern, in one dir. **Kind**: the role a block or a part of it plays, with its import rules.
- **API**: the public part of a block, in a dir and kind of its own where rule 1.4 asks for one; the rest is its **implementation**. **Port**: an API in front of IO, the platform or another system.
- **Composition root**: the one place that builds implementations and hands them out. **Rig**: a named test set-up that wires real implementations.
- **Hot path**: code the project lists as such, with a limit on time or allocation.

## 1. Structure
1. A source file belongs to exactly one block, and the block's parent dir names its kind. [structure check: coverage]
2. A block has one concern, and so does a type: one sentence without "and" says what it is for.
3. Holding state, rendering, IO and pure logic live in different kinds. [structure check: pure kind, import direction]
4. A block that holds state others read or change, does IO or starts side effects has an API and is used only through it, even when only the composition root uses it. A block of pure logic or rendering needs no interface: its typed public functions are its API. [structure check: API boundary, coverage]
5. An API imports nothing from its block's implementation. [structure check: API boundary]
6. Imports point only where the project's kind table allows, and form no cycle. [structure check: import direction, cycles]

Rules 7 to 9: `structure-store.md`.

10. An API is complete in types before its implementation starts: operations, inputs, results, failures as named cases. The plan step carries it. A later change starts at the API too.
11. An API states what a signature cannot show, one line each and only where it matters: thread, call order, who owns or frees what, what a failure leaves behind.
12. An API takes the smallest form that holds: one interface file is enough. An effect's API is the least that its starter needs, often only start and stop; the state API and the services it uses are parameters of its factory.

Rule 13: `structure-store.md`.

14. Only a block's API is visible outside it: a type that implements an API, a fake apart, is private to its file and leaves it through one function whose return type is the API. The block's other files take the narrowest visibility the language has. [compiler]

## 2. Placing: what a thing does decides its kind

| It… | Goes to the kind for |
|---|---|
| computes a result from its inputs alone | pure logic |
| reads or writes a file, network, database, device, clock, random source or the platform | IO, behind a port |
| turns values into what the user sees | rendering |
| takes a request from outside and gives its answer: an HTTP route, a command, a message handler | entry |
| is the file through which a library is used | public entry |
| builds and connects implementations | composition root |

- Code that fits two rows is two things: split it.
- An entry and a public entry need no API of their own (rule 1.4): nothing in the project calls them. They use blocks only through their APIs.
- A row for something the project does not have is skipped: no UI, no rendering kind; no state, no state kind.
- The rows for state and for side effects: `structure-store.md` § 2.

## 3. Naming
1. A dir path says the role first, then the topic.
2. A file is named after its main type; a file of functions only, after what they compute or do.
3. Types of one role share one prefix or suffix, which the project's map lists.
4. Tests mirror their block: the same path under the test root, the tested file's name with the language's test prefix or suffix.

## 4. Adding
- **A file**: find its kind in § 2, then the block of that kind whose one-sentence concern covers it. Code outside the block needs it: it goes to the API. No block covers it: add a block.
- **A block**: write its concern in one sentence, make its dir under the kind's dir, write the API first when rule 1.4 asks for one, wire it in the composition root, test it as `design.md` rule 4 says.
- **A kind**: only when the import rules of no existing kind fit, and with the project owner's yes. Its dir, import rules and placing rule are recorded in the same change as its first file.

## 5. Across all blocks
1. **Every feature is removable**: it has its own block or blocks, is wired in one place, and is gone when its files and that wiring are deleted.
   - A runtime switch exists only for a named reason: staged release, kill switch, experiment, edition or device ability.
   - It is listed in the central config place with that reason and an end date or `permanent`.

Rule 2: `structure-store.md`.

3. **Measuring and tracing are part of the design.**
   - A flow with a budget names it in its flow doc.
   - Each end of a flow records the values that cross it, so a defect is placed in one layer: wrong in, the caller; right in and wrong out, this pure code, reproduced by a test with the recorded input; right out and a wrong effect, the end.
   - A plan step that touches a flow with a budget names its measurement before code.
4. **A variant is one value.** Where a thing has two or more variants (a second input device, protocol, storage or output format), a place that must tell them apart learns it from one type with a case per variant; a place that need not uses one API that each variant implements.
   - Never from several values that state one fact, or from flags that can contradict each other.
   - One place chooses the variant (rule 5.1).

## 6. Gates
One rule has one gate, the strongest that can hold it. A structure or design rule: compiler setting, then linter rule, then structure check (its text gate too), then boundary test. A code convention: compiler setting, then linter rule, then, where the language has no such rule, a lint pattern of the check.

A boundary rule goes by its home, not by which gate is stronger: it has one home and is never written in two gates.
- The kinds table of the check config is the home of the import rules between blocks and kinds, because planning and review read it (`blocks`, `digest`). The structure check holds them.
- A stronger tool of the language holds only what the table cannot express: for example a file cycle inside one block, on-demand loading, `export *`, third-party packages, files the check does not read. The `presets/README.md` of the language's profile names such tools. It runs where the project's other gates run: the config's `gates`, or a commit hook the project already has.
- Where a project already has a rule in both, its map says which gate holds what, and the copy in the tool goes when the tool's config is next changed.
- Known breaks stand in one list, where the rule lives: the known list of the check, or the tool's own baseline.
