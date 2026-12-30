<!-- fill: <config file> is the project's check config, from the repo root (at `docs/architecture/arch-check.json` the option `--config` may be left out), <link> the project's link `claude-artifacts/dp-arch` as a path from the code repo's root, and <common repo> the CI path of the repo that holds dp-arch; delete this line -->
The gate command is mode `gate` of `arch-check.py` with the project's check config. Where the script is missing, the commit or the job fails: never add `|| true`.

(a) git `pre-commit` hook body, executable, at the path that `git rev-parse --git-path hooks/pre-commit` prints, in the code repo. It is not committed: each clone gets its own. It calls the script through the project's link, not by bare name: a hook runs with the PATH of whoever commits, which may hold no `arch-check.py` (a graphical git client) or another one first. A gate command started from a git hook inherits `GIT_DIR` and `GIT_INDEX_FILE`: one of the config's `gates` that runs git in another repo must unset them or set its own.
```sh
#!/bin/sh
# Architecture gate (dp-arch)
exec <link>/scripts/arch-check.py --config <config file> gate
```

(b) CI step, generic shell, run from the repo root after checkout; the runner needs the common repo checked out and no Claude Code:
```sh
# A non-zero exit fails the job
PATH="<common repo>/skills/dp-arch/scripts:$PATH"
arch-check.py --config <config file> gate
```
