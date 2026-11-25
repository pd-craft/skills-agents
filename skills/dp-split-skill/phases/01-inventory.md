<!-- LLM-PRIMARY: dp-split-skill phase 01 — inventory the target: size, structure, steps and the on-disk evidence each leaves, readers, incoming references, local-model readers, substitution and @-import lines. -->

# Phase 01 — Inventory

Input: the target path; the work dir from `<CS> state` (`<CS>` = the check-split.py path on the router's `<CS>` line). Output in the work dir: `00-target.json`, `00-original.md`, `01-measure.json`, `01-refs.json`, `01-inventory.md`. A `--doc` target (a plain `.md` a target imports): the same records; § 3 lists its sections instead of steps. Read the target only through `00-original.md`, by section (`grep -n '^#'`, then Read with offset + limit). MUST NOT edit the target.

## 1. Measure

1. The router's `init` already wrote `00-target.json` (kind, invoked name, body chars and bytes, verdict), `00-original.md` (byte copy) and `01-measure.json` (outline with per-section chars and bytes, substitution lines, `@`-imports and the do-not-Read clauses about an import (`import_clauses`), file-relative references, relative wording).
2. `verdict: no-split` (body < 10,000 chars) → write `01-inventory.md` as `STATUS: done` + `VERDICT: no-split — body <n> chars`, then run state (it returns `stop`). An owner who wants the split anyway: `<CS> init <target> --new --threshold <n>` (a stopped work dir is finished; init starts a new one).

## 2. Readers and incoming references

1. `<CS> refs <workdir> --no-records` → `01-refs.json`: every line naming the target's path, file name, invoked name (`/<name>`), a dir pattern that covers it (`<dir>/*`, `<dir>/{`, `<dir>/$`), or one of its heading lines, or a heading label (`Step 8`) on a line that also names the target — over the target's repo and the session repo, links followed. Add `--root <dir>` for every other project that links the target: a project links it when a path under `<project>/.claude/skills` or `<project>/.claude/commands` resolves to the target or a dir it sits in. Search depth-bounded from the dir that holds the target's repo, nested checkouts included (`<group>/<project>`): `find <dir> -maxdepth 5 \( -path '*/.claude/commands/<file>' -o -path '*/.claude/skills/<name>' -o -path '*/.claude/commands' -o -path '*/.claude/skills' \) -type l`; `realpath` each and compare with the target's realpath (e.g. dp-forge tracks `.claude/skills/<name>` → skills-agents; dp-forge links `.claude/skills/dpf.<x>` into its tree `claude-artifacts/dpf-skills`; consumers link that tree and `.claude/skills/dpf.*` into dp-forge). A link under `~/.claude/skills` or `~/.claude/commands` links it for every project. Check every project the owner names too; one the owner does not name goes under Untraced. Any link found → the target's repo is live (phase 03 builds in a worktree of it).
   - It prints hits per top dir. `TRUNCATED` → later dirs were never scanned: run it again with a higher `--max`.
   - `--no-records`: a hit under a record dir at a root's top (`specs/`, `docs/`, `reviews/`, `doc_archived/`) is only counted, per dir, in `records` (printed) — one `human doc` row per dir (item 3). A dir a tool parses: run `refs` again without it and query that dir.
   - `01-refs.json` can pass 1 MB: never Read it whole; query it with `jq`, e.g. `jq -r '.hits[] | select(.file | contains("/tools/")) | "\(.file):\(.line) \(.kind) \(.text)"' 01-refs.json`.
2. Importers: a reader that `@`-imports the target, or carries a clause telling the model not to Read it because it is imported (dp-forge: `dpf.phase` for `dpf.implement`) → a required companion update (phase 02 § 5): after the split the `@` line imports only the router, and after a compaction an imported file comes back as a name at most. The update names the router: "Read `<router>` with the Read tool, whole — again after a compaction — then …"; a caller that runs one loop phase also passes `--phase <p>` to the state command (`refs/router-template.md` `[caller: …]`).
3. One row per reader file — a record dir (history: `specs/`, `docs/`, `reviews/`, old plans) gets one `human doc` row per dir unless a tool parses it. A hit in a code comment is no reader; a comment that cites the target's line numbers (`x.md:32-36`) → Findings (it goes stale). A message string a tool prints is a reader by what it names. A `label` hit cites a heading; an `invocation` hit can cite a step in words, too — read its line:

| Way | Binds to | Examples |
|---|---|---|
| imports whole | path | `@`-import · a link manifest or glob (`.claude/skills/dpf.*`) |
| cites a heading | heading text | `§ Step 8` · `"sourceAnchor": "### Step 1 — …"` · "follow section X" |
| parses | heading lines with a prefix · a line pattern · a token count | a drift check over `### Step ` lines · a constant-owner regex · a pin `file:name:count` |
| calls | invoked name or path | `/<name>` · a script that runs it with a variable path (`dpf-skills/dpf.$stage/SKILL.md`) |
| lists | listing line | frontmatter `description` |
| human doc | path | README |

   A test that asserts the target's text is its guard: name the test.
4. Models: every model that runs the target — Claude session models, and a local model through an unattended operator or a pipeline. Nothing on disk names them (e.g. a personal skill) → `Claude session models` + a Finding for the owner. A harness that loads the text but cannot use Read cannot follow a router pointer → Finding, owner decides.
5. The target is on a dpf path (the project's rule, e.g. dp-forge `CLAUDE.md` rule 6): also run that project's impact-trace procedure (dp-forge: `claude-artifacts/standards/DPF-COMMAND-AUTHORING.md` § Impact trace) and merge its readers in — its reader greps repeat `refs`; take what they add, e.g. the local-model class table.

## 3. Step map

Per step or section, in execution order (note where it differs from file order):

| Step | Lines | Chars | Writes on disk | Done evidence (command → expected) | Re-run safe? | Held only in conversation |
|---|---|---|---|---|---|---|

- Evidence is a command over disk (`test -f`, a validator exit 0, a `jq` field, a gate exit 0) — never "the model remembers".
- A step that writes nothing: `none — idempotent` when a re-run is harmless (read-only gate, cached check), else `none — conversation only` (an answer or a decision not yet written) → a resume hazard: list it under Findings.
- An artifact an earlier run of the target can leave behind (a re-run regenerates it) proves nothing about this run → mark `needs run record`. Most steps so (an IR-writing command) → write `Re-run safe? default: needs run record` above the table and fill the column only where a row differs.
- Lookahead: a step that uses text a later step defines (it works today only because the whole file is in context) → mark `lookahead <step>`; phase 02 lifts that text into a ref.
- Loop: steps that run once per phase of on-disk state (e.g. task-dag `grouping.phases`, a phase list in tasks.md) → mark `loop <first>–<last>` and name a read-only command that prints every phase id in order.
- A step over the part target (12,000 bytes): list its numbered sub-items that leave their own done evidence (a sub-step boundary) and its self-contained rule items (a whole bulleted or bold-headed item that a lift can move into a ref).

## 4. Lines that cannot move freely

From `01-measure.json` and the readers:

| Line class | Constraint |
|---|---|
| substitution: the argument forms (`$ARGUMENTS`, `$N`, `$<name>`), `${CLAUDE_…}`, the shell-injection forms (an exclamation mark directly before a code span; a fence opened with three backticks and an exclamation mark) | expands only in the invoked file → router. A `$N` inside a shell snippet (`awk '{print $1}'`) is replaced at invocation whenever argument N exists: also a Finding for the owner |
| `@`-import | expands only in a file Claude Code loads as a prompt (the invoked command or skill, `CLAUDE.md`) — moved into a part it imports nothing → never in a part. Kept in the router, its file's bytes count toward the router budget. Too large → an owner-approved transform to refs (phase 02 § 2). List each with its file's bytes; an imported file over 15,000 bytes is split first as its own `--doc` target |
| do-not-Read clause about an import (`import_clauses`) | blocks the read recovery needs after a split or a compaction → Finding: an owner-approved text fix of the target in its own commit before `init --new`; the split runs on the fixed text |
| file-relative reference (`FORMAT.md (this dir)`, `./x.md`) | resolves from its own file's dir → its part sits in the original's dir, or the block stays in the router |
| relative wording (`below`, `above`, `the following`, `this step`) | its referent stays in the same file, or glue names it |
| pinned (§ 2: a heading or line a parser, pin or citation binds to) | stays readable where the reader looks — usually a router index line |

## 5. Record

`01-inventory.md`, line 1 `STATUS: done`, line 2 `VERDICT: split — body <n> chars, <m> bytes`, then:

- **Target** — path, kind, invoked name, how and where it is linked, which projects see it live, importers, models, dpf path yes/no + reason, local-model input yes/no + class.
- **Readers** — the table of § 2; **Untraced readers**.
- **Step map** — § 3.
- **Loops and sub-steps** — § 3.
- **Pinned and constrained lines** — § 4, with line numbers.
- **Twins** — the same rule held on another path (e.g. a pipeline prompt that cites a section of the target).
- **Findings** — resume hazards, anything a verbatim split cannot fix.

Then run `<CS> state <target>`.
