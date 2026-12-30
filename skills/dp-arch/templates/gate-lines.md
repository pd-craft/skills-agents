<!-- fill: <config file> is the project's check config, from the repo root (at `docs/architecture/arch-check.json` the option `--config` may be left out), and <common repo> the CI path of the repo that holds dp-arch; delete this line -->
The gate command is `arch-check.py --config <config file> gate`, by bare name from PATH. Where the command is missing, the commit or the job fails: never add `|| true`.

(a) git `pre-commit` hook body, executable, at the path that `git rev-parse --git-path hooks/pre-commit` prints, in the code repo. It is not committed: each clone gets its own. The command is the link in `~/.local/bin` that the common repo's install script makes (`README.md` § Install there); a graphical git client may run hooks without that dir on PATH, and its commits then fail. A gate command started from a git hook inherits `GIT_DIR` and `GIT_INDEX_FILE`: one of the config's `gates` that runs git in another repo must unset them or set its own.
```sh
#!/bin/sh
# Architecture gate (dp-arch)
exec arch-check.py --config <config file> gate
```

(b) CI step, generic shell, run from the repo root after checkout; the runner needs the common repo checked out and no Claude Code:
```sh
# A non-zero exit fails the job
PATH="<common repo>/skills/dp-arch/scripts:$PATH"
arch-check.py --config <config file> gate
```
