---
checked: <commit, set by mode stamp>
watch:
  - <glob of each file whose change makes this map stale, relative to the code root: the dirs of the API and wiring kinds>
---
# <project name> architecture map

> Holds only what places new work: directory level, never file level, and no fact that another snapshot file or the code shows (`snapshot/files.md` of dp-arch).

<!-- fill: keep only the sections that have content; delete this line -->

## Rules across kinds
<!-- fill: the project's rules that span kinds and that structure.md and structure-store.md of dp-arch do not state (generic rules by pointer only), the intended exceptions that the config cannot express, each with its reason, and which gate holds what while an import rule stands in the check config and in a tool (structure.md § 6); delete this line -->

## Naming
<!-- fill: the prefix or suffix each type role takes, and the naming rules that only this project has; generic rules: structure.md § 3; delete this line -->

## Where a thing goes
<!-- fill: one row per kind of thing the project adds, its kind and dir at directory level, and the form of its entry file where the language's `layout.md` offers two; delete this line -->
| It is | Kind and dir |
|---|---|
| <thing> | <kind>, `<dir>/` |

## Adding
<!-- fill: only what this project needs beyond structure.md § 4 to add a file, a block, a kind (after the owner's yes: the config entry, the row of the table above) or a flow doc (from the flow template, into the flows dir); delete this section when nothing is needed -->

## State and thread ownership
<!-- fill: a table at directory level: each state and thread, its owner dir and what others may do; delete this section when the project has one thread and one state owner -->
| State or thread | Owner dir | Others may |
|---|---|---|

## Pointers
<!-- fill: the paths of the flow docs, the rule cards and the decisions doc (no such doc: delete its line); delete this line -->
- Flows: `<flows dir>/`
- Cards: `<cards dir>/`
- Decisions: `<decisions file>`
