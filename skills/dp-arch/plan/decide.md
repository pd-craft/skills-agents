# Decide: what the plan settles

A plan settles the structure, so that implementing decides none: a coder gets the structure rules only through the plan and the cards. Each decision goes into the plan's Architecture section (`template.md`). What crosses steps (a signature, a saved format, the owner of a state field, a rule or value that two steps must agree on) is fixed there, never in a step, and written out whole: every member and parameter with its type and unit. A `…` in a signature is a decision left open.

Before deciding, read the API files of the blocks in scope (`arch-check.py blocks --json` lists each file with its kind and block), and an implementation only as deep as a decision needs.

| Line of the section | Settle and name | By |
|---|---|---|
| Blocks and files | Each kind and block that is added, moved or removed; the dir and name of each new file, test files too; each new import from one block to another | `structure.md` § 2 for the kind, § 4 for the block, § 3 for the name; then the map |
| APIs | The types and the contract of each new or changed API: operations, inputs, results, failures; what a signature cannot show; a saved format. A public type or function that another block or a later step uses is an API here, in a block of pure logic or rendering too | `structure.md` rules 1.4 and 1.10 to 1.12; `structure-store.md` rule 1.8 |
| State and threads | Who owns what: each new or changed state field with its owner, its writer and its thread | The map's table of owners; `structure-store.md` § 2 |
| Rules | How the design rules apply here: where the effects sit, how state flows, what gets a test, what is measured. Only a rule that needs a decision, with the decision: what a card or the gate holds is not retold | `design.md`, `design-store.md`; `structure.md` rule 5.3 |
| Snapshot | The config entry, map section, flow doc or card that changes or is first needed | `snapshot/files.md` |

- A rule of a `*-store.md` file holds where the config's `rule_sets` names `store` (`arch-check.py digest` prints the sets).
- The form of a block and its API in the project's language, and the tree of a project that has no code yet: `profiles/<language>/layout.md`.
- A question goes to the owner only when it is the owner's to decide: a new kind or an exception to a rule (`structure.md` § 4, `gates.md`), a risk (lost data, a hole in security, a step that cannot be taken back), a choice of the product or its domain. These go in one batch, each with a recommended answer. Each stands in the plan's Decisions: answered, with its answer and ticked; still open, with the recommended answer as its default.
- A new kind and an exception wait for the answer: the steps that rest on one name its question in `after:`.
- Every other choice is the planner's. It stands in the Architecture section with its reason in a clause, and is no question.
- No plan is needed for a change that fits in one commit and adds, moves or removes no block, kind, API or file place (the line of the project's rule file). Say so, name its files and its check, and write no file.
