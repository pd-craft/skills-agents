<!-- LLM-PRIMARY: dp-split-skill phase 02 — design the router, the parts, each part's on-disk done evidence and the block plan; then the owner gate. -->

# Phase 02 — Design + owner gate

Input: `01-inventory.md`, `01-measure.json`, `01-refs.json`, `00-original.md` (by section). Output: `02-design.md`, `02-approval.md`. Glue wording: `<skill dir>/refs/router-template.md` (skill dir = the router's `Skill dir:` line).

## 1. Where the files live

| Target | Router | Parts · refs | Pointer form |
|---|---|---|---|
| skill `…/<name>/SKILL.md` | unchanged path | `<skill>/parts/NN-<slug>.md` · `<skill>/refs/<slug>.md`; the original has file-relative references → parts flat in `<skill>/` | `${CLAUDE_SKILL_DIR}/parts/NN-<slug>.md` |
| command on a dpf path | unchanged path: keeps `/name`, the link and every path reader | a non-command dir already shipped with the command to every project (dp-forge: a subdir of `claude-artifacts/dpf/`) — owner decision | repo-relative, like the command's other references |
| any other command | unchanged path, parts in a non-command dir every linking project reaches — or convert to `.claude/skills/<name>/SKILL.md` (path changes; a namespaced `/<ns>:<name>` loses its prefix) — owner decision | row 1 or 2 |
| FORBIDDEN | — | any dir under a `commands/` tree: every `.md` there registers `/<dir>:<file>` | — |

- A command file has no skill dir: `${CLAUDE_SKILL_DIR}` does not expand in it. Nothing expands in a part: `$ARGUMENTS`, `${CLAUDE_…}` and `` !`…` `` work only in the invoked file.
- A skill dir wins over a same-name command; a personal skill (`~/.claude/skills`) wins over a project one.
- Router path ≠ original path, or `/name` changes → every path reader in `01-inventory.md` needs an update.

## 2. Part boundaries

1. A part = consecutive steps, in execution order, ending at a done checkpoint of the step map. Never cut inside a step except to lift shared text into a ref (rule 2).
2. Self-contained: a part MUST NOT need another part's text on its common path. Text two or more parts need → a ref (`refs/<slug>.md`) that each needing part's header names; text every part needs → the router while the router budget holds, else a ref every part names. A rare branch that says "re-run Step X" may hop to X's part (router rule 7).
3. Constrained lines (`01-inventory.md` § Pinned): substitution lines → router; file-relative references and relative wording → the same file as their referent, or a ref header that names the referent; a pinned heading → a router index line (declared duplicate, 1-line block) AND its own part keeps it.
4. Size by the section sums: each part and ref ≤ 12,000 bytes (hard 15,000); router body ≤ 6,000 chars (hard 8,000). Over → more parts, or global text into a ref. Never condense.
5. A part whose steps write no artifact is proved done by the run record alone (§ 3). Keep a `conversation only` result in the same part as the step that writes it to disk; when it must cross a boundary, § 3 re-derive applies.
6. Blocks: cut the body of `00-original.md` into line ranges (`start`–`end`, file line numbers, frontmatter excluded) that partition it — every line in exactly one block.

## 3. Done evidence and the run record

- Per part: the commands and expected results proving it done. The part's own text MUST guarantee the evidence — evidence a part may leave unwritten loops the resume.
- Any `needs run record` step, or any part with no artifact (`none — idempotent`) → the router keeps a **run record**: a file written at a fresh start (`run <UTC time> /<name> <args>`), one line `part N done` appended by each part footer, `complete` after the last part. Then evidence = the record line AND the artifact check. Place it where no reader of the target's artifacts looks (recommended: `$(git rev-parse --git-path <name>-run)`, per worktree, never committed). A run record is new on-disk state → owner gate.
- No run record needed (artifacts are unique to this run) → evidence = artifact checks alone.
- Re-derive on entry, per part: each input an earlier part holds only in conversation (step map, last column) and the command or step that rebuilds it from disk (`—` when none). A decision or a user answer cannot be rebuilt: name the step that makes it (the part re-runs it, router rule 7) and add a Finding — the owner decides whether a separate change writes it to disk.

## 4. Router content, in this order

1. Frontmatter unchanged (a converted command may add `name:` only — `frontmatter_add`).
2. The original blocks that bind every step: input / `$ARGUMENTS`, global artifact or tool rules, guidelines.
3. Glue from `refs/router-template.md`: the part table (part, steps, re-derive on entry, done evidence, next) and the resume rules 1–8.
4. Index — only when a reader binds to headings: a `## Part N — <pointer>` glue line per part, each followed by that part's pinned heading lines (dup blocks).

## 5. Readers after the split

Per reader row of `01-inventory.md`: `holds` (why) or `update` (the exact change). An update to code, tests, a manifest or another doc is a companion change: its own commit on the same branch, through the project's implement process (dp-forge: `CLAUDE.md` rule 5) — never folded into the split commit.

## 6. Proof plan

Branch or worktree (required when any project links the target live) · a proof project that loads the branch's target and no live link · models (every model the target serves, weakest first; dpf: Haiku and the local 27B) · a real input · the trigger part for the forced `/compact` (a middle part) · the expected answer of each scenario in `refs/scenarios.md` — held here, never given to a reader.

## 7. Record `02-design.md`

Line 1 `STATUS: done`, then: **Location** (row of § 1 + reason) · **Parts** (`file | blocks | bytes | steps | re-derive on entry | done evidence | next`) · **Refs** (`file | blocks | bytes | read by`) · **Run record** (path, or `none` + why) · **Router outline** (sections + char estimate) · **Blocks** (`id | lines | dest | dup`) · **Reader updates** · **Findings** · **Proof plan**.
A later phase that needs a new boundary sets line 1 to `STATUS: partial` with the reason; state then returns here.

## 8. Owner gate → `02-approval.md`

| Condition | Record |
|---|---|
| dpf path · local-model input · router path or `/name` change · a reader update · a run record · a location row marked owner decision | `STATUS: pending-owner`; show the owner Location, Parts, Run record, Reader updates, Findings and Proof plan in ≤ 25 lines; wait. Yes → `STATUS: approved` + the answer verbatim + date. No → `STATUS: rejected` + reason; redo § 1–7 per the answer |
| none of these | `STATUS: not-required` + the reason |

A session with no owner present MUST NOT pass `pending-owner`. Then run `<CS> state <target>`.
