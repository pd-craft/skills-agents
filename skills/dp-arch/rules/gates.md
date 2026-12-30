# Gates and findings

How a rule is held, and what happens with a break of one. The rules themselves are in the other files of this dir, in the cards and in the project's check config.

## Three groups of rule

| Group | Is | Stands in |
|---|---|---|
| Structure | Where a thing lives and what it may depend on: kinds, blocks, APIs, import direction, cycles, the purity of a kind, wiring, the place of a port, a switch or the config, and a text pattern that keeps every dependency visible to the check | `structure.md`, `structure-store.md`, the check config, the map |
| Design rule | What shapes logic, effects, state flow, tests and measuring | `design.md`, `design-store.md`, each card line that is no code convention |
| Code convention | How a line or a type is written inside its place: absence, null and expected failure, pointers, the mutability of a type, a mutable static (a service reached through one breaks a design rule), literals, user-visible text | `code.md`, the card lines under a heading that says so |

A code convention that stands elsewhere in a card is a convention all the same.

## One rule, one gate
- A rule has one gate, the strongest that can hold it (`structure.md` § 6); the structure check there is `arch-check.py`. It alone holds the import rules between blocks and kinds; a tool of the language holds only what the kinds table cannot express: same section.
- A line of a rule file or of a card ends with its gate in brackets: the gate that reports a break by itself, where the project has turned it on (a preset adopted, a pattern in the config). A gate sees only a part of a rule (imports, file names, single lines), so review checks every line of structure and of a design rule, with or without a bracket.
- A plain ban is stated once, with the setting that holds it (a compiler or linter preset, a pattern of the config). A card repeats it only as the pattern to write instead.
- A text pattern marked `lint` is the linter of last resort: for a convention that no compiler setting and no linter rule of the language holds.
- The architecture state (modes `all` and `status`) counts structure only. The `; lint <n>` of `status` is for the next commit, no input to a plan; planning reads the code conventions only to write the types it names.
- Code conventions are checked only by mode `gate`, at a commit and in CI: never while planning or by hand. While coding, the language server's diagnostics and the cards guide.
- Every mode reads the working tree, not the git index: the files that git tracks and the untracked ones that it does not ignore, so a commit whose staged content differs from the working copy is judged by the working copy. `exclude_globs` is for what git does not ignore but the check must not read.

## Findings and the known list
- A finding is fixed, or the project's owner calls it intended. Intended: a config rule changes, or an exemption is added with its reason. An agent proposes either and never decides it.
- The known list (the config's `baseline_file`) is a to-do list that only shrinks. It is no rule, permission or precedent: new code never copies what it lists.
- A project starts without one (`"baseline_file": null`). When the owner first lets a finding wait, the key gets its path and `arch-check.py baseline --add` writes the file.
- Only `baseline --add` puts findings on the list, and only with the owner's yes.
- The list holds structure findings and, counted apart, those of `lint` patterns; each entry names its mode. A fixed finding fails that mode until `arch-check.py baseline` takes it off the list; commit the list with the fix.
- A pattern that is marked `lint` later changes its mode: its known entries count as fixed and its findings as new, until `baseline --add` is run.
- What a compiler or linter reports in existing code never goes on the list: it is adopted as the preset's `README.md` says (the tool's own baseline, changed lines only, or one setting or target after the other). A break of an import rule of the kinds table is the check's finding, also where a tool still has a copy of the rule: it waits on the known list only.
