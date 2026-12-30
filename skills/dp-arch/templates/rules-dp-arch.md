<!-- fill: <arch dir> in the last line. A check config that is not `docs/architecture/arch-check.json` under the project root: write `arch-check.py --config <arch dir>/arch-check.json` in the first two lines, and end the last line with: Every call of `arch-check.py` and `arch-review.py` takes `--config <arch dir>/arch-check.json`. Delete this line -->
# Architecture (dp-arch)

- Before a session's first edit of each source file, run `arch-check.py cards-for <file>` in the project root and read each file it prints, once.
- Before a commit, run `arch-check.py gate` there; commit only at exit 0. A finding is fixed; it goes on the known list only with the owner's yes.
- A change that adds, moves or removes a block, a kind, an API or a file place is planned first: ask the owner to type `/dp-arch-plan`. A smaller thing that no plan names, such as a new file in a block that exists, is placed by `claude-artifacts/dp-arch/rules/structure.md` § 4 and the map.
- A step of a plan file is worked as `claude-artifacts/dp-arch/plan/form.md` rules 4 to 6 say: what may start, the tick, the commit subject that ends with `(<plan slug> <step id>)`, a deviation.
- The shared rules are in `claude-artifacts/dp-arch/` (`rules/`, the language cards in `profiles/`), the project's own in `<arch dir>/` (the check config and, once written, the map, `flows/` and `cards/`). The project's own win.
