<!-- LLM-PRIMARY: dp-split-skill phase 02 — design the router, the parts, each part's on-disk done evidence and the block plan; then the owner gate. -->

# Phase 02 — Design + owner gate

Entry by state's reason: it says `redo § 1–7` → redo them per the answer in `02-approval.md`, then § 8; it names § 8 → go straight to § 8; else start at § 1.

Input: `01-inventory.md`, `01-measure.json`, `01-refs.json` (query it with `jq`), `00-original.md` (by section). Output: `02-design.md`, `02-approval.md`. Glue wording: `<skill dir>/refs/router-template.md` (skill dir = the router's `Skill dir:` line).

## 1. Where the files live

| Target | Router | Parts · refs | Pointer form | Table · state script |
|---|---|---|---|---|
| skill `…/<name>/SKILL.md` | unchanged path | `<skill>/parts/NN-<slug>.md` · `<skill>/refs/<slug>.md`; the original has file-relative references → parts flat in `<skill>/` | `${CLAUDE_SKILL_DIR}/parts/NN-<slug>.md` | `<skill>/parts/parts.tsv` · `<skill>/scripts/split-state.py` |
| skill on a dpf path in a shipped non-`.claude` tree `<tree>`, reached through `.claude/skills/<name>` (dp-forge: `claude-artifacts/dpf-skills`) | real path `<tree>/<name>/SKILL.md` | flat in `<tree>/<name>/`: `NN-<slug>.md` · `ref-<slug>.md` | repo-relative, never `${CLAUDE_SKILL_DIR}` | `<tree>/<name>/parts.tsv` · one shared `<tree>/split-state.py` · `layout.tree` = `<tree>`, no `frontmatter_add` |
| command on a dpf path | unchanged path: keeps `/name`, the link and every path reader | a non-command dir already shipped with the command to every project — owner decision | repo-relative, like the command's other references | `<parts dir>/parts.tsv` · one shared `split-state.py` at that dir's root (ships with it) |
| any other command | unchanged path, parts in a non-command dir every linking project reaches — or convert to `.claude/skills/<name>/SKILL.md` (path changes; a namespaced `/<ns>:<name>` loses its prefix) — owner decision | row 1, 2 or 3 | like row 1, 2 or 3 |
| `--doc` target `<dir>/<file>.md` | unchanged path: the index | refs `<dir>/<stem>/NN-<slug>.md` | repo-relative | no table, no script |
| FORBIDDEN | — | any dir under a `commands/` tree: every `.md` there registers `/<dir>:<file>` | — | — |

- `${CLAUDE_SKILL_DIR}` does not expand in a command file; nothing (phase 01 § 4) expands in a part — only in the invoked file. So a part names no pointer: its table row lists its refs.
- Pointer form: `${CLAUDE_SKILL_DIR}` only when every reader invokes the file; a file any reader Reads by path (operator prompt, `@`-import, agent, drift check) is repo-relative, run from the project root — a skill too.
- A linked skill loads (`${CLAUDE_SKILL_DIR}` = the link path); `init` records the realpath; build writes in `dirname(realpath(SKILL.md))`, never through the link.
- A project rule that prescribes another layout for a split command (dp-forge: `DPF-COMMAND-AUTHORING.md` R7, `references/*.md`), or a flat scanner in `01-inventory.md` that would miss a subdir → name both in the owner question (§ 8).
- A skill dir beats a same-name command; a personal skill (`~/.claude/skills`) a project one.
- Router path ≠ original path, or `/name` changes → every path reader in `01-inventory.md` needs an update.

The state script is one canonical file (`<skill dir>/scripts/split-state.py`); build installs the copy, V16 keeps it byte-equal.

## 2. Part boundaries

1. A part = consecutive steps, in execution order, ending at a done checkpoint of the step map. Cut inside a step only: (a) to lift shared text into a ref (item 2); (b) at a sub-step boundary — between two numbered sub-items when the earlier leaves its own done evidence; the later part's head names where it continues; (c) a step over the part target: lift whole self-contained rule items into refs only its row lists. A loop's steps form whole parts: a part never mixes loop and non-loop steps.
2. Self-contained: a part MUST NOT need another part's text on its common path — a rule another part holds that governs one of its steps included. A block lifted from a part's middle leaves a gap line there. Text two or more parts need, and `lookahead` text (`01-inventory.md` § Step map) → a ref, listed in the table row of each part that needs it; text every part needs → the router while the whole file stays ≤ 4,500 bytes, else a ref every row lists. A rare "re-run Step X" may hop to X's part (router rule 1).
3. Constrained lines (`01-inventory.md` § Pinned): substitution lines → router; file-relative references and relative wording → the same file as their referent, or a ref header that names the referent; a pinned heading → a router index line (declared duplicate, 1-line block) AND its own part keeps it.
4. Size by the section sums of `01-measure.json`; a part with lifted lines: `sed -n '<start>,<end>p' 00-original.md | wc -c` per block, summed. Each part and ref ≤ 12,000 bytes (hard 15,000); router whole file ≤ 4,500 bytes (hard 5,000), `@` imports kept in it included. Over → more parts, or global text into a ref. Never condense.
5. A part whose steps write no artifact is proved done by the run record alone (§ 3). Keep a `conversation only` result in the same part as the step that writes it to disk; when it must cross a boundary, § 3 re-derive applies.
6. Blocks: cut the body of `00-original.md` into line ranges (`start`–`end`, file line numbers, frontmatter excluded) that partition it — every line in exactly one block. A pinned heading is its own 1-line block: its part holds it, the router index repeats it (`dup`). Phase 03 builds `coverage.json` from this table (schema: `<CS> verify --help`).
7. `@` imports: never in a part (V15). Kept in the router, the imported file's bytes count toward its budget. Too large → transform: the `@` line is its own 1-line block that goes in no file; `coverage.json` `transforms` names it and the refs that replace it; each row whose steps need that text lists those refs. Owner gate (§ 8). An imported file over 15,000 bytes → its own `--doc` run first (index + refs); the rows then list the refs they need.

## 3. Done evidence: the table

- Per part: one check for its table row — bash, run from the cwd the router's commands assume; exit 0 = done, 1 = not done, any other exit STOPs the run (guard reads: `test -s F && jq -e '…' F`, never `-f`: `jq -e` on an empty file exits 4; V19). With a record, test what only this part writes, plus `test F -nt "$RECORD"` (mtime = run start: an earlier run's file fails; V20). It sees `$RECORD`, `$PART`, `$PHASE` and every variable `locate` prints. The part's own text MUST guarantee its check — a check the part may leave failing loops the resume (`--done` STOPs on it).
- A value a step derives (a branch, a feature dir) → `locate`: a read-only command printing JSON or `KEY=VALUE` lines (dp-forge: `bash tools/scripts/dpf/check-prerequisites.sh --paths-only --json`). It runs only when a check runs; none exists → a Finding.
- Run record, needed when a `needs run record` step or an artifact-free part exists: the script keeps it — `--start` writes `run <UTC> /<name> branch=<b> args=<hash> [inputs=<hash>] [phase=<p>]` (a retype of the same unfinished run — same inputs, when an `inputs` command hashes them — resumes it; `--restart` starts over), `--done N` appends `part N done` once N's check holds, the last appends `complete`; a row is done when its line AND its check hold; a record of another command or branch STOPs. Path `git:<name>-run` (only `git:`: per worktree, never committed). New on-disk state → owner gate. No run record needed (artifacts unique to this run) → checks alone.
- Loop: rows `<first>–<last>`; `phases` = a read-only command printing every phase id in order (dp-forge dpf.implement: the task-dag grouping). The current phase is the first whose loop rows do not all hold; checks use `$PHASE`. A caller scoped to one phase passes `--phase <p>` (01 § 2); the record keeps the pin.
- Re-derive on entry, per part: each input an earlier part holds only in conversation and the command or step that rebuilds it → the part's head glue (`[re-derive: …]`), `—` when none. A decision or a user answer cannot be rebuilt: name the step that makes it (the part re-runs it) and add a Finding.

## 4. Router content, in this order

1. Frontmatter unchanged (a converted command may add `name:` only — `frontmatter_add`).
2. The original blocks that bind every step: input / `$ARGUMENTS`, global artifact or tool rules, guidelines.
3. Glue `router-rules.md`: the filled state command and rules 1–5.
4. Index — only when a reader binds to headings: `router-index-head.md`, then every pinned heading line as a dup block (a drift check over `### Step ` lines needs each claimed heading, no new one with its prefix).

## 5. Readers after the split

Per reader row of `01-inventory.md`: `holds` (why) or `update` (the exact change). An update to code, tests, a manifest or another doc is a companion change: its own commit on the same branch, through the project's implement process (dp-forge: `CLAUDE.md` rule 5) — never folded into the split commit.

## 6. Proof plan

Branch or worktree (required when a project links the target live) · one proof project per run: a scratch consumer that loads the branch's target and no live link (dp-forge: linked to the worktree by its own `dp-forge link`) · models by class: Haiku on every target; a local model only where the owner names it (dp-forge: the 27B on `dpf.plan` and on `dpf.implement` via `dpf.phase`; scenario S6 once on `dpf.specify`) · a finished real input whose artifacts seed the run · the trigger part k (a middle part; a loop part for a loop) and the seed: the artifacts parts 1…k−1 write and the record lines `part 1 done` … `part k−1 done` (its stamp older than the seed) · the expected answer of each scenario in `refs/scenarios.md` — held here, never given to a reader.

## 7. Record `02-design.md`

Line 1 `STATUS: done`, then: **Location** (row of § 1 + reason) · **Parts** (`file | blocks | bytes | refs | steps | re-derive on entry | check`) · **Refs** (`file | blocks | bytes | read by`) · **Table** (record, locate, loops) · **Transforms** (line → refs) · **Run record** (path, or `none` + why) · **Router outline** (sections + byte estimate) · **Blocks** (`id | lines | dest | dup`) · **Reader updates** · **Findings** · **Proof plan**.
A later phase that needs a new boundary sets line 1 to `STATUS: partial` with the reason; state then returns here.

## 8. Owner gate → `02-approval.md`

| Condition | Record |
|---|---|
| dpf path · local-model input · router path or `/name` change · a machine-reader update · a run record · an import transform · a location row marked owner decision | `STATUS: pending-owner`, then below it the owner summary: Location, Parts, Run record, Reader updates, Findings, Proof plan, and the owner questions numbered; show it; wait. Yes → line 1 `STATUS: approved`, line 2 `DESIGN: <design>`, then the answer verbatim + date. No → line 1 `STATUS: rejected`, line 2 `DESIGN: <design>`, then the answer verbatim; redo § 1–7 per the answer, then § 8 again |
| none of these | line 1 `STATUS: not-required`, line 2 `DESIGN: <design>`, then the reason |

Batch (several targets, one owner sitting): run § 1–7 per target and stop each at `pending-owner`. The owner answers the questions that repeat across targets once, in a batch decisions file the owner names (line 1 `DATE: <YYYY-MM-DD>`). Each target's `02-approval.md` quotes the lines that answer its questions verbatim with that date, then its own answers; its `DESIGN` line binds it to its design hash.

`<design>` = the `design` value of `<CS> state` (a hash of `02-design.md`): any later change of `02-design.md` voids the approval and state returns here. A session with no owner present MUST NOT pass `pending-owner`. Then run `<CS> state <target>`.
