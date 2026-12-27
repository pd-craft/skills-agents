# Conventions: structure rules for every language

Read when planning, when placing something a plan did not, and at review; a coder gets them only through the plan, rule 1.14 also by the card. The rules for the code itself: `code-rules.md`. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, a part of the structure check or the compiler; review checks every rule.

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
7. Only the composition root and rigs import or build an implementation; all other code receives it as a parameter. [structure check: wiring]
8. An API's signatures hold only its own types, types of pure logic and the language's value, collection and stream types; a type that two APIs share is pure logic. The state API is pure: the app-wide state type, the events, the transition and the interface that shows the state and takes events; its implementation holds the state. The state type is never in pure logic or a service or effect API. [structure check: import direction, pure kind]
9. A service does not import the state kind. An effect's implementation may: it turns state changes into calls and results into events. Logic worth reusing sits in a service or in pure logic. [structure check: import direction]
10. An API is complete in types before its implementation starts: operations, inputs, results, failures as named cases. The plan step carries it. A later change starts at the API too.
11. An API states what a signature cannot show, one line each and only where it matters: thread, call order, who owns or frees what, what a failure leaves behind.
12. An API takes the smallest form that holds: one interface file is enough. An effect's API is the least that its starter needs, often only start and stop; the state API and the services it uses are parameters of its factory.
13. On a hot path an API passes primitives or existing objects: the boundary allocates nothing.
14. Only a block's API is visible outside it: a type that implements an API, a fake apart, is private to its file and leaves it through one function whose return type is the API. The block's other files take the narrowest visibility the language has. [compiler]

## 2. Placing: what a thing does decides its kind

| It… | Goes to the kind for |
|---|---|
| computes a result from its inputs alone | pure logic |
| holds state that other blocks read or change | state, behind an API (rule 1.8): one owner per piece of state |
| reads or writes a file, network, database, device, clock, random source or the platform | IO, behind a port |
| starts a side effect because an event or a state change happened | effects, behind an API |
| turns values into what the user sees | rendering |
| builds and connects implementations | composition root |

- Code that fits two rows is two things: split it.
- A row for something the project does not have is skipped: no UI, no rendering kind; no state, no state kind.

## 3. Naming
1. A dir path says the role first, then the topic.
2. A file is named after its main type; a file of functions only, after what they compute or do.
3. Types of one role share one prefix or suffix, which the project's map lists.
4. Tests mirror their block: the same path under the test root, the tested file's name plus the test suffix.

## 4. Adding
- **A file**: find its kind in § 2, then the block of that kind whose one-sentence concern covers it. Code outside the block needs it: it goes to the API. No block covers it: add a block.
- **A block**: write its concern in one sentence, make its dir under the kind's dir, write the API first when rule 1.4 asks for one, wire it in the composition root, test it as `code-rules.md` rule 4 says.
- **A kind**: only when the import rules of no existing kind fit, and with the project owner's yes. Its dir, import rules and placing rule are recorded in the same change as its first file.

## 5. Across all blocks
1. **Every feature is removable**: it has its own block or blocks, is wired in one place, and is gone when its files and that wiring are deleted.
   - A runtime switch exists only for a named reason: staged release, kill switch, experiment, edition or device ability.
   - It is listed in the central config place with that reason and an end date or `permanent`.
2. **A tunable**, a value a person may want to set or tune easily, lives in the project's one central config place, as typed code of the project's language, not a data file by default.
   - A block states the shape of the config it needs as a type in its API and cannot tell where the values come from: the central code, the central state or a file. How they reach it: `code-rules.md` rule 7.
   - A value used across languages or by the build is generated from one source.
3. **Measuring and tracing are part of the design.**
   - A flow with a budget names it in its flow doc.
   - Each end of a flow records the values that cross it, so a defect is placed in one layer: wrong in, the caller; right in and wrong out, this pure code, reproduced by a test with the recorded input; right out and a wrong effect, the end.
   - A plan step that touches a flow with a budget names its measurement before code.

## 6. Gates
One rule has one gate, the strongest that can hold it. A structure or design rule: compiler setting, then linter rule, then structure check (its text gate too), then boundary test; import boundaries only in the structure check. A code convention: compiler setting, then linter rule, then, where the language has no such rule, a lint pattern of the check.
