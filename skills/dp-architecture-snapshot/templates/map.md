---
checked: <commit, set by mode stamp>
watch:
  - <glob of each file whose change makes this map stale, relative to the code root>
---
# <project name> architecture map

> Holds only what places new work: directory level, never file level, and no fact that another snapshot file or the code shows (`dp-architecture-snapshot` SKILL.md § 2).

## Rules across kinds
<!-- fill: the project's rules that span kinds and that conventions.md does not state (generic rules by pointer only), and the intended exceptions that the config cannot express, each with its reason; delete this line -->

## Naming
<!-- fill: the suffix each type role takes, and the naming rules that only this project has; generic rules: conventions.md § 3; delete this line -->

## Where a thing goes
<!-- fill: one row per kind of thing the project adds, its kind and dir at directory level; delete this line -->
| It is | Kind and dir |
|---|---|
| <thing> | <kind>, `<dir>/` |

## How to add a file
<!-- fill: the project's steps to add a file: the kind and block that take it, and what else changes; generic rule: conventions.md § 4; delete this line -->

## How to add a block
<!-- fill: the project's steps for a new block: its dir, its API, the wiring place, its tests; generic rule: conventions.md § 4; delete this line -->

## How to add a kind
<!-- fill: the steps for a new kind after the owner's yes: the config entry, the digest row, the row of the table above; generic rule: conventions.md § 4; delete this line -->

## How to add a flow doc
<!-- fill: the steps to add a flow doc from the flow template into the flows dir, and the pointers that name it; delete this line -->

## State and thread ownership
<!-- fill: a table at directory level: each state and thread, its owner dir and what others may do; delete this section when the project has one thread and one state owner -->
| State or thread | Owner dir | Others may |
|---|---|---|

## Budgets per flow
<!-- fill: one row per flow that has a budget: the latency, CPU and memory numbers its measuring points are judged by, with units; delete this line -->
| Flow | Latency | CPU | Memory |
|---|---|---|---|

## Pointers
<!-- fill: the paths of the flow docs, the rule cards and the decisions doc; delete this line -->
- Flows: `<flows dir>/`
- Cards: `<cards dir>/`
- Decisions: `<decisions file>`
