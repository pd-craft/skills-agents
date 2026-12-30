# What each snapshot file holds

The snapshot is the check config and the docs beside it, in the project's arch dir. Before writing into one of them, find the fact's class and its file here.

## Three classes of fact

| Class | What | Kept true by |
|---|---|---|
| Derived | Blocks, their kinds, files, APIs and imports | Printed from the code by mode `blocks`; never written into a doc |
| Checked | Which kind may import what, API boundaries, wiring, text that hides a dependency, required files where asked for | Rules in the check config; mode `gate` at every commit |
| Described | What code cannot show: map, flows, cards | `watch:` and `checked:` in the front matter of a map or flow doc, compared with the code by mode `stale`; `paths:` in a card, which mode `cards` checks to match files |

A fact that can be derived is not described; a rule that can be checked is not left to a doc.

## The files

| File | Holds | Never holds |
|---|---|---|
| Check config | The checked rules; exemptions, each with its reason | A finding that is still to be fixed |
| Known list | Findings still to be fixed | Anything intended |
| Map | What places new work: rules across kinds; naming and placing rules; what adding a file, a block, a kind or a flow doc takes beyond `structure.md`; who owns which state and thread, once there is more than one owner; intended exceptions the config cannot express, with reasons; which gate holds what, while an import rule stands in two (`structure.md` § 6); pointers to flows, cards and decisions | An inventory (blocks, files, symbols, state fields), a feature description, plan content, a finding, a value, a rule of a rule file of dp-arch |
| Flow, one per end-to-end path | The hops between blocks and API dirs, the thread of each hop, the failure branches, the measuring points, the flow's budget or the pointer to it | Steps inside one block |
| Card, one per block or language | What matters only while editing the files its `paths:` match: contracts, traps, patterns to follow, each with its gate in brackets when it has one | Import rules, values that the project's decisions doc holds |

- One fact has one file; the others point to it.
- Map and flows name kinds, blocks and API dirs, never a file or a symbol. A doc that needs a file name to be understood shows a missing naming or placing rule: write the rule.
- A fact needed only while editing one block goes to that block's card or to the decisions doc, never to the map.
- The check config and the docs change in the same step as the structure they state.
- A project card replaces the profile's card of the same file name. Its `include:` names `rules/design.md` and `rules/code.md` to keep the generic rules, or leaves one out and states its own. The config lists it in `cards.disjoint_ignore_cards`: mode `cards` reports its overlap with a block card otherwise.
- A file gets a size cap only when the project sets one (`cards.size_caps` of the config).

## Written when first needed
Set-up writes the check config. The map, a flow doc and a card are written in the step that has the first fact for their column "Holds": from the template (`templates/map.md`, `flow.md`, `card.md`), with the sections that have content and no other. Until then there is none, and nobody writes an empty one.
- A card also needs a file that its `paths:` match; before that, mode `cards` reports it (`empty-card`).
- The known list: `gates.md` § Findings and the known list.
