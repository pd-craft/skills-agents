<!-- LLM-PRIMARY: dp-split-skill phase 02 — design the router, the parts, each part's on-disk done evidence and the block plan; then the owner gate. -->

# Phase 02 — Design + owner gate

Entry by state's reason: it says `redo § 1–7` → redo them per the answer in `02-approval.md`, then § 8; it names § 8 → go straight to § 8; else start at § 1.

Input: `01-inventory.md`, `01-measure.json`, `01-refs.json` (query it with `jq`), `00-original.md` (by section). Output: `02-design.md`, `02-approval.md`. Glue wording: `<skill dir>/refs/router-template.md` (skill dir = the router's `Skill dir:` line).

## 1. Where the files live

| Target | Router | Parts · refs | Pointer form |
|---|---|---|---|
| skill `…/<name>/SKILL.md` | unchanged path | `<skill>/parts/NN-<slug>.md` · `<skill>/refs/<slug>.md`; the original has file-relative references → parts flat in `<skill>/` | `${CLAUDE_SKILL_DIR}/parts/NN-<slug>.md` |
| command on a dpf path | unchanged path: keeps `/name`, the link and every path reader | a non-command dir already shipped with the command to every project (dp-forge: a subdir of `claude-artifacts/dpf/`) — owner decision | repo-relative, like the command's other references |
| any other command | unchanged path, parts in a non-command dir every linking project reaches — or convert to `.claude/skills/<name>/SKILL.md` (path changes; a namespaced `/<ns>:<name>` loses its prefix) — owner decision | row 1 or 2 |
| FORBIDDEN | — | any dir under a `commands/` tree: every `.md` there registers `/<dir>:<file>` | — |

- A command file has no skill dir: `${CLAUDE_SKILL_DIR}` does not expand in it. Nothing expands in a part: `$ARGUMENTS`, `${CLAUDE_…}` and the shell-injection forms (phase 01 § 4) work only in the invoked file. So a part names no pointer: the router's part table lists each part's refs.
- A project rule that prescribes another layout for a split command (dp-forge: `DPF-COMMAND-AUTHORING.md` R7, `references/*.md`), or a flat scanner in `01-inventory.md` that would miss a subdir → name both in the owner question (§ 8); the choice never puts a file under `commands/`.
- A skill dir wins over a same-name command; a personal skill (`~/.claude/skills`) wins over a project one.
- Router path ≠ original path, or `/name` changes → every path reader in `01-inventory.md` needs an update.

## 2. Part boundaries

1. A part = consecutive steps, in execution order, ending at a done checkpoint of the step map. Never cut inside a step except to lift shared text into a ref (rule 2).
2. Self-contained: a part MUST NOT need another part's text on its common path. Text two or more parts need, and `lookahead` text (`01-inventory.md` § Step map) → a ref (`refs/<slug>.md`), listed in the router part-table row of each part that needs it; text every part needs → the router while its body stays ≤ 6,000 chars (the target, not the 8,000 hard cap), else a ref every row lists. A rare branch that says "re-run Step X" may hop to X's part (router rule 7).
3. Constrained lines (`01-inventory.md` § Pinned): substitution lines → router; file-relative references and relative wording → the same file as their referent, or a ref header that names the referent; a pinned heading → a router index line (declared duplicate, 1-line block) AND its own part keeps it.
4. Size by the section sums of `01-measure.json`; a part with lifted lines: `sed -n '<start>,<end>p' 00-original.md | wc -c` per block, summed. Each part and ref ≤ 12,000 bytes (hard 15,000); router body ≤ 6,000 chars (hard 8,000). Over → more parts, or global text into a ref. Never condense.
5. A part whose steps write no artifact is proved done by the run record alone (§ 3). Keep a `conversation only` result in the same part as the step that writes it to disk; when it must cross a boundary, § 3 re-derive applies.
6. Blocks: cut the body of `00-original.md` into line ranges (`start`–`end`, file line numbers, frontmatter excluded) that partition it — every line in exactly one block. A pinned heading is its own 1-line block: its part holds it, the router index repeats it (`dup`). Phase 03 builds `coverage.json` from this table (schema: `<CS> verify --help`).

## 3. Done evidence and the run record

- Per part: the commands and expected results proving it done. The part's own text MUST guarantee the evidence — evidence a part may leave unwritten loops the resume.
- Any `needs run record` step, or any part with no artifact (`none — idempotent`) → the router keeps a **run record**: a file written at a fresh start (`run <UTC time> /<name>` — no arguments: free text breaks the shell quoting), one line `part N done` appended by each part footer, `complete` after the last part. Then evidence = the record line AND the artifact check. Place it where no reader of the target's artifacts looks (recommended: `$(git rev-parse --git-path <name>-run)`, per worktree, never committed). A run record is new on-disk state → owner gate.
- No run record needed (artifacts are unique to this run) → evidence = artifact checks alone.
- A check that names a value a step derives (a branch, a feature dir) cannot run after a compaction until it is derived again → the design names a read-only command that prints it from disk, run before the checks (`<locate>`, template rule 2); none exists → a Finding.
- Re-derive on entry, per part: each input an earlier part holds only in conversation (step map, last column) and the command or step that rebuilds it from disk (`—` when none). A decision or a user answer cannot be rebuilt: name the step that makes it (the part re-runs it, router rule 7) and add a Finding — the owner decides whether a separate change writes it to disk.

## 4. Router content, in this order

1. Frontmatter unchanged (a converted command may add `name:` only — `frontmatter_add`).
2. The original blocks that bind every step: input / `$ARGUMENTS`, global artifact or tool rules, guidelines.
3. Glue from `refs/router-template.md`: the part table (part, read with, steps, re-derive on entry, done evidence, next) and the resume rules 1–8.
4. Index — only when a reader binds to headings: a `## Part N — <pointer>` glue line per part, each followed by that part's pinned heading lines (dup blocks).

## 5. Readers after the split

Per reader row of `01-inventory.md`: `holds` (why) or `update` (the exact change). An update to code, tests, a manifest or another doc is a companion change: its own commit on the same branch, through the project's implement process (dp-forge: `CLAUDE.md` rule 5) — never folded into the split commit.

## 6. Proof plan

Branch or worktree (required when any project links the target live) · a proof project that loads the branch's target and no live link (dp-forge: a scratch consumer linked to the worktree by the worktree's own `dp-forge link`) · models (every model the target serves, weakest first; dpf: Haiku and the local 27B) · a real input · the trigger part for the forced `/compact` (a middle part) · the expected answer of each scenario in `refs/scenarios.md` — held here, never given to a reader.

## 7. Record `02-design.md`

Line 1 `STATUS: done`, then: **Location** (row of § 1 + reason) · **Parts** (`file | blocks | bytes | read with | steps | re-derive on entry | done evidence | next`) · **Refs** (`file | blocks | bytes | read by`) · **Run record** (path, or `none` + why) · **Router outline** (sections + char estimate) · **Blocks** (`id | lines | dest | dup`) · **Reader updates** · **Findings** · **Proof plan**.
A later phase that needs a new boundary sets line 1 to `STATUS: partial` with the reason; state then returns here.

## 8. Owner gate → `02-approval.md`

| Condition | Record |
|---|---|
| dpf path · local-model input · router path or `/name` change · a machine-reader update · a run record · a location row marked owner decision | `STATUS: pending-owner`, then below it the owner summary: Location, Parts, Run record, Reader updates, Findings, Proof plan, and the owner questions numbered; show it; wait. Yes → line 1 `STATUS: approved`, line 2 `DESIGN: <design>`, then the answer verbatim + date. No → line 1 `STATUS: rejected`, line 2 `DESIGN: <design>`, then the answer verbatim; redo § 1–7 per the answer, then § 8 again |
| none of these | line 1 `STATUS: not-required`, line 2 `DESIGN: <design>`, then the reason |

`<design>` = the `design` value of `<CS> state` (a hash of `02-design.md`): any later change of `02-design.md` voids the approval and state returns here. A session with no owner present MUST NOT pass `pending-owner`. Then run `<CS> state <target>`.
