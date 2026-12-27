<!-- fill: <config file> is the project's check config, from the repo root, and <common repo> the CI path of the repo that holds the plugin; delete this line -->
The gate command is `arch-check.py --config <config file> gate`, by bare name from PATH. Where the command is missing, the commit or the job fails: never add `|| true`. For a hook, the GIT_DIR caution is in `reference.md` § The check.

(a) git `pre-commit` hook body, executable, at the path that `git rev-parse --git-path hooks/pre-commit` prints. The command is the link in `~/.local/bin` that the common repo's install script makes (`README.md` § Install there); a graphical git client may run hooks without that dir on PATH, and its commits then fail:
```sh
#!/bin/sh
# Architecture snapshot gate; GIT_DIR caution: skill dp-architecture-snapshot, reference.md § The check
exec arch-check.py --config <config file> gate
```

(b) CI step, generic shell, run from the repo root after checkout; the runner needs the common repo checked out and no Claude Code:
```sh
# A non-zero exit fails the job
PATH="<common repo>/plugins/dp-architecture-snapshot/bin:$PATH"
arch-check.py --config <config file> gate
```
