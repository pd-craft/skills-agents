# Look: what the host and the project have

Writes nothing.

| Find | How |
|---|---|
| The two scripts | `command -v arch-check.py arch-review.py` prints two paths, and `realpath` of each lies in `scripts/` of `realpath <dp-arch>`. None, or those of another copy: point to § Install of `README.md` in the common repo (the repo that holds `<dp-arch>`) and stop. Nothing below can be proven without them |
| Repos | `git rev-parse --show-toplevel`: one repo, or a docs repo beside a code repo; ask when unclear. No git repository, and the owner wants none: stop (modes `stale` and `stamp` and a commit hook need git) |
| Languages | `git ls-files -co --exclude-standard \| sed -n 's/.*\.//p' \| sort \| uniq -c \| sort -rn \| head -15`, matched with `extensions` in each `<dp-arch>/profiles/*/language.json`. A language without a profile: `unverified: no profile` |
| Build, compiler and linter configs | The files that each profile's `presets/README.md` names under "Goes to", the build files, the CI files, the file that `git rev-parse --git-path hooks/pre-commit` names |
| Import boundaries that a linter or another tool holds | Its config. Say which holds more, by the profile's `presets/README.md`: the tool or the structure check. The tool: it stays the gate, and the kinds of the config repeat its rules (`structure.md` § 6). The structure check: propose to drop the tool's import rules |
| A set-up that is there | `docs/architecture/arch-check.json`, else `git ls-files '*arch-check.json'`; its dir is the `<arch dir>`. Where that is not `docs/architecture`, every call of the two scripts below takes `--config <arch dir>/arch-check.json`. Then `.claude/skills/`, `.claude/agents/`, `.claude/rules/`, `.claude/settings.json`, `claude-artifacts/` |

Then give each item of step 3's table its state:

| State | Means |
|---|---|
| `ok` | As the column "`ok` when" says |
| `missing` | Not there |
| `differs` | There and not `ok`. Show the difference and change nothing: a project may have changed a line on purpose |

Tell the owner in one short table: what was found, each item's state, and whether the project is **greenfield** (no or almost no source) or **brownfield**.

Next:
- A config that does not load (`arch-check.py blocks` exits 2): show the error and ask.
- `check`: step 4. Without a config nothing can be proven: step 5.
- Every item `ok`: step 4.
- Else step 2, for what the `missing` items leave open.
