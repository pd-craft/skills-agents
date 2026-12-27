<!-- fill: copy these lines into the project's always-loaded agent instructions, replace each <…> and delete this line -->
@<digest file, relative to this file>
- The architecture snapshot is `<digest file>` (always loaded) with `<map file>`, the flow docs in `<flows dir>/` and the rule cards in `<cards dir>/`; its check config is `<config file>`.
- Load skill `dp-architecture-snapshot:dp-architecture-snapshot` before planning or designing against the architecture, before a step that adds, moves or removes a file, block, kind or boundary that its plan does not name, before reviewing a block of commits or a pull request, and before editing a snapshot doc, a rule card or the check config.
- Before a commit, run the gate `arch-check.py --config <config file> gate` and commit only at exit 0.
- A gate finding is fixed; it is never added to the known list `<known-findings file>` without the owner's yes.
