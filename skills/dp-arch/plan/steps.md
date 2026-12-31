# Cut the steps

A step is one task for one worker and one commit, and it leaves the build and the tests green.

| A step | How |
|---|---|
| Says its outcome | What is true when it is done. How to code it is the worker's, by the cards |
| Names its files | The files or dirs it edits, by estimate from the map and the ground read: no code is read only to fill this. Also the map, flow doc, card or config entry that it changes or is the first to need (`snapshot/files.md`) |
| Names its check | The cheapest that proves it: a named test, the build, a command with its expected output. A change meant to change nothing: the build and the tests that exist. A fix: a check that fails before and passes after. On a flow with a budget: its measurement (`structure.md` rule 5.3) |
| Is small | About three lines of the plan: a longer one is probably too big, or lacks a decision that belongs in the Architecture section. As a guide it edits about six files and 400 lines; its tests count and stay in the step. A bigger one says why it cannot be cut |

How to split:
- A part with a new interface or saved format starts with a step that adds its types and signatures as the Architecture section gives them, compiling (`structure.md` rule 1.10); a body fails loudly until its step fills it. That step designs none.
- New code beside the old, then the switch, then the removal: each is a step.
- A new variant with three or more places that must tell the variants apart, and no one type that tells them (the Variants line): first the steps, meant to change nothing, that give those places the one type or API with what exists as its only cases; then the new variant, as one more case. "One branch per place" is no reason for a step over the size guide: it is the sign that these steps are missing.
- Unrelated fixes: one step each.
- A step builds only on code that exists or that the steps it waits for add (`form.md` rule 4). If it needs more, a step or an `after:` is missing.
- Work that shares no file is cut into steps that can run at the same time (`form.md` rule 4).

What is proven before the plan is handed over: a plan is written from what was run or read, and its steps are not carried out to write it; a step's own check runs when the step is worked. At most, prove by the cheapest means that the steps can be carried out:
- each text that a step names to be replaced occurs exactly once;
- where files move across blocks: the type check or build of the touched blocks, on a scratch copy;
- the tests that reach the changed files, never a whole suite.

The project's part may narrow this and name its commands.

A plan that gives a thing a new variant (the Variants line; a new case of a type that already tells the variants apart does not count), or that has more than about ten steps, is then read by a fresh reader before it is handed over: one read-only run of an agent with a new context, whose whole brief is three paths: the plan file, `claude-artifacts/dp-arch/plan/reader.md` and the project's part where there is one. A finding that its evidence bears out changes the plan; a choice that is the owner's joins the plan's questions. It runs once for a hand-over; when the plan is changed later (`form.md`), again only where the Architecture section changes.

The last steps:
- **Review**, after the last code steps: `/dp-arch-review <the plan file>`. Done when its report is in the plan's dir (`review/scope.md`) and each finding is fixed or decided by the owner. One more review step only after a step that fixes a saved format or an API on which three or more later steps build, or where the owner asks for one.
- **Close**, after the review: `/dp-arch-snapshot`. Done when the check is clean and the stale docs are stamped.
- Both are commands, and only the owner types a command: a worker that reaches one says so and stops.
