<!-- fill: copy these lines into the project's always-loaded agent instructions, replace each <…> and delete this line -->
@<digest file, relative to this file>
- The architecture snapshot is `<digest file>` (always loaded) with `<map file>`, the flow docs in `<flows dir>/` and the rule cards in `<cards dir>/`; its check config is `<config file>`.
- Load skill `dp-architecture-snapshot:dp-architecture-snapshot` before planning or designing against the architecture, before a step that adds, moves or removes a file, block, kind or boundary that its plan does not name, before reviewing a block of commits or a pull request, and before editing a snapshot doc, a rule card or the check config.
- Workflow, one row per moment; the home holds the detail (a moment the project does not have: delete its row; no home file: "this file"):

  | Moment | Who | What runs | Home |
  |---|---|---|---|
  | Plan | <who plans> | reads the snapshot; settles kinds, blocks, APIs and file places in the plan | <planning rules> |
  | Code | <who codes> | the cards load when a file is opened | <coding rules> |
  | Commit | whoever wrote the code | the gate (next line) | <git rules> |
  | Review | <who reviews, and when> | structure and design rules; for a code convention only the gate's result | <review rules> |
  | Push | <who, and when> | <what runs> | <git rules> |
- Before a commit, run the gate `arch-check.py --config <config file> gate` and commit only at exit 0.
- A gate finding is fixed; it is never added to the known list `<known-findings file>` without the owner's yes.
