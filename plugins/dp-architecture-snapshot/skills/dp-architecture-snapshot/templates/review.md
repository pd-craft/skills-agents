# Architecture review: <project name>'s part

<!-- fill: only what names this project; the method, the rules, the generic checks and the severity are in the plugin `dp-architecture-snapshot` (`commands/review.md`, `agents/reviewer.md`). A section without content is deleted, and so is this line -->

## Norm docs
Beyond the snapshot and the rule files of the skill (`SKILL.md` § 8):
<!-- fill: one row per doc a finding may rest on; delete this line -->

| File | Sections in scope |
|---|---|
| `<decisions file>` | <sections> |

## The plugin's checks here
<!-- fill: only the checks that need it; `#` is the check's number in agents/reviewer.md; delete this line -->

| # | Project nouns | Starting commands |
|---|---|---|
| <n> | <the project's store, modules, threads, dirs, docs> | `<search command, run in code/>` |

## Own checks
They weigh as the plugin's. "Whole repo": slice 00 runs the row on the whole repo.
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
- Run dir and report path: <the command that prints them, or the dir>
- Measurement reports: `<dir>`
- Peak context of the runs: `<command, or delete the line>`

## Where the report goes
- Whole tree: <path and its index>
- A range: <path>

## Left to the usual code review
<!-- fill: the file that says what line-level review checks; delete this line -->
