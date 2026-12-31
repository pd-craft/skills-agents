# The plan template

Copy the block into the plan file and fill every `<…>`; a line with nothing to say gets `none`, and no section is left out or added.

```markdown
# <Title>
Goal: <what the owner gets, in one or two lines>. Out: <what stays as it is>.
Base: <repo> `<commit at which the lines below were compared with the code>`

## Architecture
- Blocks and files: <each new, moved or removed block, kind and file, with its dir; each new import between blocks>
- APIs: <signature; what crosses it>
- State and threads: <field: owner, writer, thread>
- Variants: <the thing that gets a second variant or a new case; each place that must tell the variants apart; the one type or API that tells it>
- Kept: <each guarantee of a replaced, bypassed, doubled or moved part; the source design by its path, with each risk and test it lists: the step or check that holds it, or why it is dropped>
- Rules: <a rule that needs a decision here, by file and number, and the decision>
- Snapshot: <the config entry, map section, flow doc or card that changes, and the step that changes it>

## Decisions
- [ ] Q1 <what the owner decides, in one sentence> (options: <each, with what it makes easy or costly later>; default: <the recommended one>)

## Steps
- [ ] S1 <outcome> · files: `<…>` · check: `<command or test>`
- [ ] S2 <outcome> · after: S1 · files: `<…>` · check: `<command or test>`
- [ ] R1 Review: `/dp-arch-review <this file>` · after: <the last code steps>
- [ ] C1 Close: `/dp-arch-snapshot` · after: R1
```
