# Check: does the snapshot hold

Run `arch-check.py all` in the project root: the structure against the rules of the check config, and the watched docs against the code. The modes, the config keys and the exit codes have one home, `arch-check.py --help`.

| It prints | Means | Do |
|---|---|---|
| `OK (…)` | The structure holds and no watched doc is stale | Go on |
| `[deps:…]`, `[cover:…]`, `[cards:…]`, `[text:…]`, exit 1 | A finding: the code or a card breaks a rule of the config | `gates.md` § Findings |
| `[deps:nothing-resolved]` | No import of that language names a file of the project: its resolver settings do not fit the code, so no boundary of the language is checked | Correct the config's `languages` entry (`profiles/<language>/layout.md`) |
| `[deps:unresolved-import]` | An import by an alias, or by the name of a package of the repo, leads to no file: read as a third-party package, it would pass every rule | Correct the path, or add the alias line to `aliases` in the config, as the message says (`profiles/typescript/layout.md` § Traps). Text that only looks like an import: reword it, else `gates.md` § Findings |
| `[baseline:fixed]`, exit 1 | A known finding no longer occurs | `gates.md` § Findings |
| `(<n> known finding(s), still to fix)` | The known list is not empty; no failure | Name the count to the owner |
| `(<n> kind(s) without a file, no failure: …)` | The kind's globs match no source file of its language, or an earlier kind takes each | A planned place: go on. Else correct the globs or the order of the kinds, or propose to the owner to drop the kind |
| `(<n> block cycle(s) hidden by an exemption, no failure: …)` | Only the imports of files with that exemption close the cycle, so it is no finding | The exemption's reason covers it: go on. Else propose to the owner to narrow the exemption or to break the cycle |
| `[stale] <doc> (since <commit>)` | Watched files of the doc changed since it was compared with the code; no finding, no failure | The refresh step |
| `[stale:error] <doc>` | Its `checked:` is no commit of the code repo: a new doc that was never stamped | The refresh step |
| exit 2 | A usage or config error: nothing was checked | The message names the key or the file; correct it and run again |

- Run it again after each correction, until what is left is the owner's to decide.
- Mode `all` leaves out the code conventions: they are held at a commit (`gates.md`).
