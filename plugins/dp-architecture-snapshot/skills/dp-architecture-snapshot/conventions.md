# Conventions: structure rules for every language

Read when planning, when placing something a plan did not, and at review; never sent while coding: the plan carries what a step needs of them. The rules for the code itself are `code-rules.md`, which a language card brings to the coder. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, which reports a break by itself once the project has turned it on: a part of the structure check. A gate sees only a part of a rule: review checks every rule, with or without a bracket.

- **Block**: the files of one concern, in one dir. **Kind**: the role a block or a part of it plays, with its import rules.
- **API**: the public part of a block, in a dir and kind of its own; the rest is its **implementation**. **Port**: an API in front of IO, the platform or another system.
- **Composition root**: the one place that builds implementations and hands them out. **Rig**: a named test set-up that wires real implementations.
- **Hot path**: code the project lists as such, with a limit on time or allocation.

## 1. Structure
1. A source file belongs to exactly one block, and the block's parent dir names its kind. [structure check: coverage]
2. A block has one concern, and so does a type: one sentence without "and" says what it is for.
3. State, rendering, IO and pure logic live in different kinds. [structure check: pure kind, import direction]
4. A block with state or side effects is used only through its API. A block of pure logic may be used directly. [structure check: API boundary]
5. An API imports nothing from its block's implementation. [structure check: API boundary]
6. Imports point only where the project's kind table allows, and form no cycle. [structure check: import direction, cycles]
7. Only the composition root and rigs import or build an implementation; all other code receives it as a parameter. [structure check: wiring]

## 2. Placing: what a thing does decides its kind

| It… | Goes to the kind for |
|---|---|
| computes a result from its inputs alone | pure logic |
| holds state that other blocks read or change | state: one owner per piece of state |
| reads or writes a file, network, database, device, clock, random source or the platform | IO, behind a port |
| starts a side effect because an event or a state change happened | effects |
| turns values into what the user sees | rendering |
| builds and connects implementations | composition root |

- Code that fits two rows is two things: split it.
- A row for something the project does not have is skipped: a library without UI has no rendering kind.

## 3. Naming
1. A dir path says the role first, then the topic.
2. A file is named after its main type; a file of functions only, after what they compute or do.
3. Types of one role share one prefix or suffix, which the project's map lists.
4. Tests mirror their block: the same path under the test root, the tested file's name plus the test suffix. [structure check: required file]

## 4. Adding
- **A file**: find its kind in § 2, then the block of that kind whose one-sentence concern covers it. Code outside the block needs it: it goes to the API. No block covers it: add a block.
- **A block**: write its concern in one sentence, make its dir under the kind's dir, write the API before the implementation when rule 1.4 asks for one, wire it in the composition root, add its tests. The files the structure check requires of a block (an API with its fake and contract tests) go in one change.
- **A kind**: only when the import rules of no existing kind fit, and with the project owner's yes. Its dir, import rules and placing rule are recorded in the same change as its first file.

## 5. Across all blocks
1. **Every feature is removable**: it has its own block or blocks, is wired in one place, and is gone when its files and that wiring are deleted.
   - A runtime switch exists only for a named reason: staged release, kill switch, experiment, edition or device ability.
   - It is listed in the central config place with that reason and an end date or `permanent`.
2. **A tunable**, a value a person may want to set or tune easily, lives in the project's one central config place, as typed code of the project's language, not a data file by default.
   - A block states the shape of the config it needs as a type in its API; the wiring hands the values over, from the central code, the central state or a file, and the block cannot tell which.
   - A value used across languages or by the build is generated from one source.
3. **Measuring and tracing are part of the design.**
   - A flow with a budget names it in its flow doc.
   - Each end of a flow records the values that cross it, so a defect is placed in one layer: a wrong value in, the caller; a right value in and a wrong value out, this pure code, reproduced by a test with the recorded input; a right value out and a wrong effect, the end.
   - A plan step that touches a flow with a budget names its measurement before code.

## 6. Gates
One rule has one gate, the strongest that can hold it: compiler setting, then linter rule, or a lint pattern of the check where the language has no such rule, then structure check, then boundary test. A code convention has only the first two. No rule is enforced twice.
