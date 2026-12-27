---
checked: <commit, set by mode stamp>
watch:
  - <glob of each file a hop of this flow runs in, relative to the code root>
---
# Flow: <flow name>

<!-- fill: the event or state change that starts the flow, one line; delete this line -->
Trigger: <trigger>.

## Hops
<!-- fill: one item per hop, in order, naming blocks or API dirs with their kinds, what crosses, and the thread; no file or function names; delete this line -->
1. <block> (<kind>) → <block> (<kind>): <what crosses the boundary>; thread: <thread>.

## Failure branches
<!-- fill: per hop that can fail: its number, the failure, and what the flow leaves behind or does next; delete this line -->
- <hop number>: <failure, and what happens next>.

## Measuring points
<!-- fill: the measuring points by hop (event in, state transition, effect start and end, port call); delete this line -->
- <hop number>: <measuring point>.

## Budget
<!-- fill: the latency, CPU and memory numbers the measuring points are judged by, with units, or the pointer to them where the project keeps its values in a decisions doc; delete this section when the flow has no budget -->
