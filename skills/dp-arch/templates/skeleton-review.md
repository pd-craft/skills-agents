---
description: "Architecture review of the project: an overview in one run (APIs, wiring, build files), or the whole tree, a commit range or a plan's commits in slices that are cut by script and read whole, with a coverage gate and one merged report. Not the project's usual code review."
disable-model-invocation: true
argument-hint: "overview | full | <branch> | <base>..<head> | <plan file>"
---
# Architecture review

Review of: $ARGUMENTS

Do the steps in order. Each line attaches the file that says how. The project's part, when there is one, wins. A step before the last whose file is not attached: stop, and tell the owner to type `/dp-arch check` (the link `claude-artifacts/dp-arch` leads nowhere here).

1. Scope: @claude-artifacts/dp-arch/review/scope.md
2. Slice runs: @claude-artifacts/dp-arch/review/slices.md
3. Gate, merge and report: @claude-artifacts/dp-arch/review/report.md
4. The project's part: @<arch dir>/review.md
