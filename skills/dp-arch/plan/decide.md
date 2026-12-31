# Decide: what the plan settles

A plan settles the structure, so that implementing decides none: a coder gets the structure rules only through the plan and the cards. Each decision goes into the plan's Architecture section (`template.md`). What crosses steps (a signature, a saved format, the owner of a state field, a rule or value that two steps must agree on) is fixed there, never in a step, and written out whole: every member and parameter with its type and unit. A `…` in a signature is a decision left open.

Before deciding, read the API files of the blocks in scope (`arch-check.py blocks --json` lists each file with its kind and block), and an implementation only as deep as a decision needs.

| Line of the section | Settle and name | By |
|---|---|---|
| Blocks and files | Each kind and block that is added, moved or removed; the dir and name of each new file, test files too; each new import from one block to another | `structure.md` § 2 for the kind, § 4 for the block, § 3 for the name; then the map |
| APIs | The types and the contract of each new or changed API: operations, inputs, results, failures; what a signature cannot show; a saved format. A public type or function that another block or a later step uses is an API here, in a block of pure logic or rendering too | `structure.md` rules 1.4 and 1.10 to 1.12; `structure-store.md` rule 1.8 |
| State and threads | Who owns what: each new or changed state field with its owner, its writer and its thread | The map's table of owners; `structure-store.md` § 2 |
| Variants | Where the change gives a thing its second variant (or a further one while no one type tells them apart), or adds a case to a type that several blocks branch on: each place outside the variants' own files that must tell them apart, found with the language server and, for what it does not see, a search, never from memory; and the one type or API from which it learns the variant. When that type comes first: `steps.md` | `structure.md` rules 5.1 and 5.4; `parts/ground.md` |
| Kept | What must not get lost. Of a part that the change replaces, bypasses, doubles (a second part beside it in the same role) or moves to another thread or another point of a flow: each thing it guarantees to its callers or to what surrounds it. Of a design or spec that the plan is made from, named by its path: each risk, limit, unmeasured point and test that it lists, and what it asks for that the plan leaves out. Each with the step or check that holds it, or why it is dropped; a long list is a file in the plan's dir | The comments at the part and at its callers; the rows of the project's decisions doc, the map lines and the flow docs that name it (`arch-check.py refs`, and a search for its names); its tests; `structure.md` rule 1.11 |
| Rules | How the design rules apply here: where the effects sit, how state flows, what gets a test, what is measured. Only a rule that needs a decision, with the decision: what a card or the gate holds is not retold | `design.md`, `design-store.md`; `structure.md` rule 5.3 |
| Snapshot | The config entry, map section, flow doc or card that changes or is first needed | `snapshot/files.md` |

- A rule of a `*-store.md` file holds where the config's `rule_sets` names `store` (`arch-check.py digest` prints the sets).
- The form of a block and its API in the project's language, and the tree of a project that has no code yet: `profiles/<language>/layout.md`.
- No plan is needed for a change that fits in one commit and adds, moves or removes no block, kind, API or file place (the line of the project's rule file). Say so, name its files and its check, and write no file.

## What the owner is asked
In one batch, each question with its options, what each option makes easy or costly later, and the recommended one:
- **Architecture** that the map and the rules leave open: where the boundary of a block runs; a new block, kind (always asked: `structure.md` § 4) or mechanism; the contract of an API that other blocks will build on; who owns a state, a flow or a saved format; an exception to a rule (`gates.md`); two structures that both pass the rules and differ in what they make easy later. The map leaves a choice open also where two of its rules point to different places, or none covers the thing.
- **Domain**: what the product does or means, what happens in a case that the request leaves open, scope. A change of what the product does that the goal did not ask for (an output, an error text, a default; in an edge case too) is left out of the plan, or asked.
- **Risk**: lost data, a hole in security, a step that cannot be taken back.

How:
- Never a question: a technical detail (a name, a path, the form of an import, where a test lies, the order of steps, a tool's option), and what the map, a rule or the code already answers. The planner decides it and writes it into the Architecture section with its reason in a clause, so the owner sees it without being asked.
- In the owner's terms: what is decided, in one sentence that needs no file name to be understood; file names only as evidence.
- Once, after the ground read and before the steps are cut: an answer changes the steps. The owner answers or lets the recommended answers stand. Each question stands in the plan's Decisions: answered, with its answer and ticked; or open, with the recommended answer as its default, and the steps that rest on it name it in `after:`.
- In doubt whether a choice is architectural or domain: ask it. In doubt whether it is a technical detail that the code answers: read the code first.
