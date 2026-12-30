# Prove: the set-up works

Every row, with `check` too; `check` changes nothing.

| Prove | How | Expected |
|---|---|---|
| The config | `arch-check.py cards`, `cover`, `blocks`, then `gate` | No exit 2 and no Python traceback: either is a config error. Fix what this run wrote, else ask. The line `kind(s) without a file` is no failure: before the first source file it names every kind |
| The link | `test -d claude-artifacts/dp-arch/rules`, then each path that a command file attaches: `grep -oh '@[^ ]*' .claude/skills/dp-arch-*/SKILL.md \| cut -c2- \| sort -u \| while read -r f; do [ -f "$f" ] \|\| echo "missing $f"; done` | It prints only the project's parts that are not written yet (`<arch dir>/plan.md`, `review.md`, `snapshot.md`). Any other line: the command runs without that step, and no error says so |
| The cards of a file | `arch-check.py cards-for <one real source file>`; greenfield: a path where the first file will lie | The project's cards that match, then the profile's card and the files of its `include:`, each as `claude-artifacts/dp-arch/…`. An absolute path: the link and the script on PATH lead to two copies of dp-arch |
| The language server of each language | As `<dp-arch>/profiles/<language>/layout.md` § Language server says: its command, then the LSP call (tool `LSP`; deferred: `ToolSearch select:LSP`) | It answers. Not installed or silent: report it; set-up installs none. No source yet: `unverified: no source yet` |
| The commit hook, where there is one | `env -i HOME="$HOME" bash -lic 'cd <code repo> && git hook run pre-commit'`: as a terminal runs it, outside the session (`-i`: a tool that a shell start file loads only for an interactive shell, such as a version manager's `node`, is there too) | It exits as `gate` does. `not found` for the script: the hook calls it by bare name and PATH has none, or the link leads nowhere (`../templates/gate-lines.md` (a)) |

## Findings
In two groups, structure first, never added up (`gates.md` § One rule, one gate):
1. `arch-check.py all`: the counts by rule (the bracket that starts each line), then examples.
2. `arch-check.py lint`: the counts by pattern message.

`check` only shows them. Else the owner chooses for each group of findings, as `gates.md` § Findings and the known list says. Set-up adds:
- The known list comes last, when the other groups are settled: `baseline --add` records all that is left, structure and lint. So show that list and get the yes for it.
- A failing `gates` command: show its output. Fix it, use the tool's own baseline (`presets/README.md`), or leave the gate out with the owner's yes.
- After each change, `gate` again.

## Commit
Not with `check`, and only with the owner's yes from step 2: commit this run's files by path. A watched doc that the check names as stale or never stamped is the work of `/dp-arch-snapshot` (`<dp-arch>/snapshot/refresh.md`): set-up stamps none.
