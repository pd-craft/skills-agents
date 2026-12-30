# Ground: what is there, before anything is decided

A plan, a snapshot doc and a review result state only what was run or read for them. Run the commands in the project root; take nothing about the structure from memory or from an earlier session. The command file may have printed the first three already.

| Run or read | Gives |
|---|---|
| `arch-check.py status` | The structure's state on one line: new, fixed, stale and known findings, the number of kinds without a file and of block cycles that an exemption hides. Not clean: `arch-check.py all` names each |
| `arch-check.py blocks` | The blocks as the code has them: kinds, file count, API, purity, imports. A derived fact comes from here, never from a doc |
| `arch-check.py digest` | The kind table of the check config: each kind's dirs and what it may import, the blocks and kinds that a kind or some of its files may never import (`forbidden_blocks`, `file_rules`), the kinds and exempted files that may wire implementations, the project's rule sets, the map's path |
| The map | The project's rules for placing and naming, who owns which state and thread, the intended exceptions |
| The flow docs of the paths that the work touches (`flows/` in the arch dir) | Hops, threads, failure branches, measuring points, budgets |
| `arch-check.py cards-for <file>…` for the files in question, also one that does not exist yet | The cards of those files and the rule files that belong to them: read each once |
| `arch-check.py refs <file>…` for a file that moves, is renamed or removed, or whose API changes | What it touches: its block and kind, whether it is API, the files that import it, the watched docs and config entries that match it, each line of a tracked file that names its path. A text that names it by its bare file name or a relative path is not among them |

- **None is an answer.** A project has a map, a flow doc or a card only once one was needed (`snapshot/files.md`). Where there is none, say "none" and go by the rule files and the code.
- **A stale doc is a claim.** For one that `status` counts and the work rests on: read what changed in its watched files since its `checked:` commit and use only what still holds. Refreshing and stamping it is the work of `/dp-arch-snapshot`.
- **A finding** in what the work touches is named in the result, with what `gates.md` says happens to it.
- **Callers and types come from the language server**, not from a text search, which misses them; `refs` answers at file level only. Each language of the project has a working one: which, and the command that proves it answers, is in `profiles/<language>/layout.md` § Language server. Without one, say what stays unproven.
