# dp-architecture-snapshot: its parts and how they connect

The plugin holds what is the same in every project: the method, the generic rules, the check, the card loader and the architecture review. A project holds its own facts (kinds, blocks, map, flows, cards, exemptions) and its own workflow (planning, coding, code review). This page only maps the parts; each rule and each procedure stays in the file named here.

## Diagram

```mermaid
flowchart LR
  subgraph PLUGIN["Plugin dp-architecture-snapshot: generic, one copy per host"]
    SK["SKILL.md<br/>method, table of moments, gates"]
    subgraph RULES["Rule files of the skill"]
      SR["Structure rules<br/>conventions.md<br/>architecture-conventions.md"]
      DR["Design rules<br/>code-rules.md<br/>architecture-code-rules.md"]
      CC["Code conventions<br/>code-conventions.md"]
    end
    LC["Language card<br/>profiles/NAME/cards/"]
    LP["Language profile<br/>language.json, layout.md, presets/"]
    AC["arch-check.py<br/>block map, structure check, gate"]
    CL["card-loader.py<br/>the hook of hooks/hooks.json"]
    AR["arch-review.py<br/>scope, slices, coverage gate, report"]
    CR["Command review"]
    RV["Agent reviewer"]
    CI["Command init<br/>with templates/"]
  end

  subgraph PROJECT["A project: its own facts and its own workflow"]
    subgraph SNAP["Snapshot, in the docs repo"]
      PC["Check config<br/>and known list"]
      PM["Digest, map, flow docs"]
      PK["Block cards"]
      PP["review.md<br/>the project part of a review"]
    end
    PR["Planning rules"]
    PLANNER(["Planning session"])
    PL["Plan"]
    CODER(["Coder"])
    CO["Code repo"]
  end

  %% planning
  PR -.->|"points to the row Plan or design"| SK
  SK -->|"what to read, what the plan names"| PLANNER
  SR --> PLANNER
  DR --> PLANNER
  PM --> PLANNER
  AC -->|"status, blocks"| PLANNER
  PLANNER ==>|"writes"| PL

  %% coding
  PL ==>|"one step"| CODER
  DR -->|"include:"| LC
  CC -->|"include:"| LC
  LC --> CL
  PK --> CL
  CL -->|"sends, on Read, Edit or Write of a matching file"| CODER
  CODER ==>|"writes"| CO

  %% checking
  PC --> AC
  LP -->|"language entry, copied at init"| PC
  CO --> AC
  AC -->|"gate at a commit"| CODER
  AC -->|"status line at session start"| CL

  %% architecture review
  CR -->|"runs"| AR
  CR -->|"starts every run"| RV
  AC -->|"which file is in which block"| AR
  AR -->|"file lists, coverage gate"| RV
  SK -->|"preloaded by skills:"| RV
  RULES -->|"all three groups"| RV
  SNAP -->|"config, docs, cards, project part"| RV
  PL --> RV
  CO -->|"cloned at the commit under review"| AR

  %% set-up
  CI -->|"creates what is missing"| SNAP
```

A thin arrow ends at who reads or gets the thing; a dotted arrow is a pointer written in a rule; a thick arrow passes work on. The loader sends cards to every session and agent that opens a matching file, the planning session and a reviewer too; the diagram shows the coder only.

## Parts of the plugin

`<S>` is `skills/dp-architecture-snapshot/`.

| Part | Responsible for | Reads or imports | Reaches a session by |
|---|---|---|---|
| `<S>/SKILL.md` | The method: three classes of fact, who reads what, the table of moments, one rule one gate, the modes of the check | Names the rule files and `reference.md` | Skill `dp-architecture-snapshot:dp-architecture-snapshot`: loaded by its description, by a project rule that points to a row of its moments, or preloaded by an agent |
| Structure rules: `<S>/conventions.md`, `<S>/architecture-conventions.md` | Where a thing lives and what it may depend on; placing, naming, adding | Nothing | Read at planning, at placing and at review. A coder gets them only through the plan or a card |
| Design rules: `<S>/code-rules.md`, `<S>/architecture-code-rules.md` | Logic, effects, state flow, tests, measuring | Nothing | Read at planning and at review; sent to a coder with the language card |
| Code conventions: `<S>/code-conventions.md` | How a line or a type is written | Nothing | Sent to a coder with the language card. Held by gates, in a review only by-catch |
| `<S>/profiles/<name>/` | One language: its card (the form of the code rules in that language), `language.json` (how the check reads its files and imports), `layout.md` (blocks, APIs, language server), `presets/` (compiler or type checker and linter settings) | The card's `include:` names the three files of the design rules and code conventions | The card: by the loader, when the config's `profiles` names the profile. `language.json`: copied into the config's `languages` at init, where the check reads it. Presets: adopted at init |
| `<S>/scripts/arch-check.py` | Prints the block map from the code; checks the rules of the config; the commit gate; stale docs; the status line | The check config with its `languages` entries, the code, the cards and the watched docs; `arch_common.py` | By bare name (`bin/` of the plugin is on the Bash tool's PATH), at the moments of `SKILL.md` § 4 |
| `<S>/scripts/card-loader.py`, `hooks/hooks.json` | Brings the cards for a file to whoever opens it, each once per session and agent; the status line when the structure is not clean | The config's `cards` section, project cards, profile cards, their `include:` files; `arch_common.py`; runs the check's mode `status` | Hook: `PreToolUse` on `Read`, `Edit`, `Write`; `SessionStart`; `PreCompact` |
| `commands/review.md` | The caller's steps of an architecture review | Runs `arch-review.py`, starts the agent, reads the project part | `/dp-architecture-snapshot:review`, when the owner asks or an approved plan step names it |
| `<S>/scripts/arch-review.py` | Clones the commit under review, cuts the slices, holds the coverage gate, joins the report | The check config, the code repo; runs the check's mode `blocks` for the files and their blocks; `arch_common.py` | Called by the command |
| `agents/reviewer.md` | One run of the review: boundaries, every structure and design rule, its checks, findings. Read only | `skills:` preloads `SKILL.md`; reads the five rule files, the run's config, the cards, the project part, a plan | Started only by the command |
| `commands/init.md`, `<S>/templates/` | Sets a project up, or checks one that is set up; overwrites nothing. The templates are the skeletons of the snapshot files | Templates, the profiles' presets | `/dp-architecture-snapshot:init`, typed by the user only |
| `<S>/reference.md` | Config keys, the loader's behaviour, profiles, files of the skill | Nothing | Read when needed (`SKILL.md` § 8) |

## What a project holds

| Part | Holds | Connected by |
|---|---|---|
| Always-loaded instructions | The import of the digest, the names of the snapshot files, when to load the skill, the gate line | The lines of `<S>/templates/claude-md-lines.md` |
| Settings | The plugin turned on, which brings the hook, the skill, the commands and the agent | `enabledPlugins` |
| Check config, known list | Kinds and their import rules, exemptions with reasons, `repos`, `profiles`, `cards` (card globs, watched docs), gate commands; findings still to fix | Read by the three scripts |
| Digest, map, flow docs | What code cannot show. The map and the flows carry `watch:` and `checked:` | Read at planning and at review; mode `stale` compares them with the code |
| Block cards | What matters only while editing the files their `paths:` match. A project card replaces a profile card of the same file name | Sent by the loader |
| `review.md` beside the config, optional | The project part of a review: norm docs, own check rows, seams, tools, where reports go | Read by the review command and the agent |
| Planning rules | How a plan is written. They point to the row "Plan or design" of `SKILL.md` § 4 | A pointer; the skill names what is read and what the plan must name |
| Coder, code review | The project's own agents and rules. The project's code review follows the row for a block of commits in `SKILL.md` § 4; the agent of this plugin runs only the architecture review | The loader; the gate |

## One rule set, three readers

| Reader | Gets | Through |
|---|---|---|
| Planning | The row "Plan or design"; the structure rules and the design rules whole, the code conventions only for the types it names; digest, map, flows, the cards of what the plan touches; `status` and `blocks` of the check | The project's planning rules point to the row |
| Coder | Its plan step; the cards of the files it opens, the language card, the design rules, the code conventions | The plan; the loader |
| Review | The plan, the code, every rule file, the config, the cards, the docs, the project part | The agent's preloaded skill and its § Norm |

- A generic rule lives only in a rule file of the skill. A project never copies one; its own rule or recorded exception wins.
- A project's workflow rules cite the skill and a row of its moments. A rule file is cited only for one rule, by its number.
- Planning settles structure, so implementing decides none: the structure rules reach a coder only through the plan or a card.
- What the check can print (blocks, kinds, imports) is written in no doc.
