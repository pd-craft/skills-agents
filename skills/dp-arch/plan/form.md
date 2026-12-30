# The plan file

The rules for what is inside a plan file and how its progress is tracked. How the plans dir is indexed and when a finished plan is closed as history are the project's docs rules (the skill `dp-docs`, where the project uses it). An older plan form of the project (plan dirs, status tables, logs) holds for the plans written in it, and for a new plan only where the project's part says so.

1. **One plan is one file**: `<plans dir>/<NN>-<slug>.md`. The plans dir is `docs/plans/` unless the project's part names another. `<NN>` is the next free number there; `<slug>` is the plan slug, a few words that no other plan has. No log file, no status file.
2. **The state of a step is its checkbox** and nothing else: `[ ]` open, `[x]` done. The state of a plan is counted from its boxes (`grep -c '^- \[ \]' <plan file>` prints the open ones); it is written nowhere else.
3. **An id is a label**: given once, never renumbered, never used again. A new step takes the next free number. The order of the list is the order of work: to change it, move lines.
4. **`after:`** names the steps that must be ticked before a step starts; without it a step waits for the line above. Steps that wait for the same steps and edit no file in common can be done at the same time. A step that cannot start without the owner's answer names the question in the same way (`after: Q1`).
5. **The change that completes a step ticks its box**, and its commit subject ends with `(<plan slug> <step id>)`. A plan in another repo than the code: the tick is a commit there, with the same ending.
6. **The plan says what is true now**; git keeps how it got there. A deviation changes the plan's text, and its reason goes into the commit body. A dropped step is removed, with every `after:` that named it. An owner's answer is written in place in Decisions and ticked; until then the work goes by the question's default.
7. **Size is advice, never a limit.** With more than about 15 open steps or about 12 KB a plan is hard to keep true: tell the owner, and offer groups of steps under `###` headings or a following plan. The owner decides.
8. **A plan is done when every box is ticked.**

- A deviation that changes what the Architecture section settles goes back to the owner, who types `/dp-arch-plan <plan file>`.
- A plan file as the command's argument: change it by these rules. A ticked step stays as it is; what must change after it is a new step.
- When the file is written, tell the owner its path, the questions that are still open and what rule 7 asks for.
