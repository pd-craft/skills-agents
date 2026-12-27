<!-- fill: copy these lines into the project's always-loaded agent instructions, replace each <…> (the gate command: gate-lines.md beside this template) and delete this line -->
@<digest file, relative to this file>
- The architecture snapshot is `<digest file>` (always loaded) with `<map file>`, the flow docs in `<flows dir>/` and the rule cards in `<cards dir>/`; its check config is `<config file>`.
- Load skill `dp-architecture-snapshot` before planning or designing against the architecture, before a step that adds, moves or removes a file, block, kind or boundary, and before editing a snapshot doc, a rule card or the check config.
- Before a commit, run the gate `<gate command>` and commit only at exit 0.
- A gate finding is fixed; it is never added to the known list `<known-findings file>` without the owner's yes.
