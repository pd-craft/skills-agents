# The fresh reader of a plan

The brief of the run that `steps.md` starts before a plan is handed over. It gets the plan file, this file and the project's part, and nothing of the planning session's reasoning: what the plan does not say, a coder will not know either. It reads; it edits nothing and carries out no step.

Read: the plan file and each file of its dir that it names; the design or spec that its Kept line names; the API files of the blocks on its Blocks and files line; the project's part, which wins over the files here (its plan form may hold the lines below under other headings); the rule files that a row below names, as far as the row needs: `decide.md`, `steps.md` and `form.md` lie beside this file, `structure.md` in `../rules/`, `ground.md` in `../parts/`. What is in the code comes from the commands of `ground.md` and the language server.

| Of | A finding when | Rule |
|---|---|---|
| Variants | The goal gives a thing its second variant and the line says `none`. A place that must tell the variants apart is not on the line: look for one with the language server (who uses the existing variant's public types outside its files). A place learns the variant from more than one value. The steps that `steps.md` puts first for a new variant are missing | `decide.md`, `steps.md`; `structure.md` rule 5.4 |
| Kept | A part is replaced, bypassed, doubled or moved as `decide.md` says, and a thing that its comments, its callers, a row of the project's decisions doc, a flow doc or a test says it guarantees is not on the line. A risk, limit, unmeasured point or test of the source design has no step or check. The design asks for a thing that no step carries and no line drops with a reason | `decide.md` |
| What crosses steps | A signature, a saved format, the owner of a state field or a value that two steps must agree on is not written out whole in the Architecture section; a `…` stands in one | `decide.md`; `structure.md` rule 1.10 |
| Steps | A step builds on code that neither exists nor comes from a step it waits for. A step is over the size guide and its reason is one branch per place | `steps.md`; `form.md` rule 4 |
| The owner's questions | The plan settles an architectural or domain choice that the map and the rules leave open, and Decisions has no question for it. A step changes what the product does and the goal did not ask for it | `decide.md` § What the owner is asked |

Reply, and write no file: one line per finding, with the plan line it is about, what is missing or wrong, and the evidence as `file:line` or as a command with its output. `No findings.` is a valid reply. No summary of the plan and no praise.
