# Architecture review: <project name>'s part

<!-- fill: only what names this project; the method, the rules, the shared checks and the severity are in dp-arch (`review/reviewer.md`), the caller's steps in `review/scope.md`, `slices.md` and `report.md` there. A section without content is deleted, and so is this line -->

## Norm docs
Beyond the snapshot and the rule files of dp-arch:
<!-- fill: one row per doc a finding may rest on; delete this line -->

| File | Sections in scope |
|---|---|
| `<decisions file>` | <sections> |

## The shared checks here
<!-- fill: only the checks that need it; `#` is the check's number in `review/reviewer.md`; delete this line -->

| # | Project nouns | Starting commands |
|---|---|---|
| <n> | <the project's store, modules, threads, dirs, docs> | `<search command, run in code/>` |

## Own checks
They weigh as the shared ones. "Whole repo": slice 00 runs the row on the whole repo.
<!-- fill: what only this project's domain, libraries or repos need; delete this line -->

| # | Check | Rule | Starting commands |
|---|---|---|---|
| P1 | <what must hold> | `<file>` § <section> | `<search command, run in code/>` |

## Boundaries
- Seams: <the boundaries the review answers for, by block or dir>
- Example for question 2: <what another app would take from this one>
- Hot paths, where the smallest API allocates nothing: <names, or delete the line>

## Tools
- Language server skills, before the first `LSP` call: <language: skill or file>
- Main branch, when it is not `main`: <name, or delete the line>
- Range of a plan, when its commit subjects do not end as `plan/form.md` rule 5 says: <where its base and head come from, or delete the line>
- Run dir and report path: <the command that prints them, or the dir>
- Measurement reports: `<dir>`
- Peak context of the runs: `<command, or delete the line>`

## Where the report goes
- Whole tree: <path and its index>
- A range: <path>
- A plan: <path, or delete the line: the plan's dir>

## Left to the usual code review
<!-- fill: the file that says what line-level review checks; delete this line -->
