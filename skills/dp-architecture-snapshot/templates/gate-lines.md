<!-- fill: <skill dir> is the installed skill's dir and <config file> the project's check config, from the repo root; delete this line -->
The gate command is `python3 -I <skill dir>/scripts/arch-check.py --config <config file> gate`. For a hook, the GIT_DIR caution is in `SKILL.md` § 7.

(a) git `pre-commit` hook body, executable, at the path that `git rev-parse --git-path hooks/pre-commit` prints:
```sh
#!/bin/sh
# Architecture snapshot gate; GIT_DIR caution: skill dp-architecture-snapshot, SKILL.md § 7
exec python3 -I <skill dir>/scripts/arch-check.py --config <config file> gate
```

(b) CI step, generic shell, run from the repo root after checkout; the runner needs this skill checked out, and `<skill dir>` is its path there:
```sh
# A non-zero exit fails the job
python3 -I <skill dir>/scripts/arch-check.py --config <config file> gate
```
