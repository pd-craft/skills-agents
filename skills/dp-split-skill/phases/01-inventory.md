<!-- LLM-PRIMARY: dp-split-skill phase 01 — inventory the target: size, structure, steps and the on-disk evidence each leaves, readers, incoming references, local-model readers, substitution and @-import lines. -->

# Phase 01 — Inventory

Input: the target path; the work dir from `<CS> state` (`<CS>` = the check-split.py path on the router's `<CS>` line). Output in the work dir: `00-target.json`, `00-original.md`, `01-measure.json`, `01-refs.json`, `01-inventory.md`. Read the target only through `00-original.md`, by section (`grep -n '^#'`, then Read with offset + limit). MUST NOT edit the target.

## 1. Measure

1. The router's `init` already wrote `00-target.json` (kind, invoked name, body chars and bytes, verdict), `00-original.md` (byte copy) and `01-measure.json` (outline with per-section chars and bytes, substitution lines, `@`-imports, file-relative references, relative wording).
2. `verdict: no-split` (body < 10,000 chars) → write `01-inventory.md` as `STATUS: done` + `VERDICT: no-split — body <n> chars`, then run state (it returns `stop`). An owner who wants the split anyway: `<CS> init <target> --new --threshold <n>` (a stopped work dir is finished; init starts a new one).

## 2. Readers and incoming references

1. `<CS> refs <workdir>` → `01-refs.json`: every line naming the target's path, file name, invoked name (`/<name>`), a dir pattern that covers it (`<dir>/*`, `<dir>/{`, `<dir>/$`), or one of its heading lines, or a heading label (`Step 8`) on a line that also names the target — over the target's repo and the session repo, links followed. Add `--root <dir>` for every other project that links the target: a project links it when a path under `<project>/.claude/skills` or `<project>/.claude/commands` resolves to the target or a dir it sits in — `find <project>/.claude/skills <project>/.claude/commands -maxdepth 2 -type l -exec realpath {} +`, compare each printed path with the target's realpath (e.g. dp-forge tracks `.claude/skills/<name>` → skills-agents; consumers link `.claude/commands/dpf.*` into dp-forge). A link under `~/.claude/skills` or `~/.claude/commands` links it for every project. Check the checkouts next to the target's repo and every project the owner names; one the owner does not name goes under Untraced. Any link found → the target's repo is live (phase 03 builds in a worktree of it).
   - It prints hits per top dir. `TRUNCATED` → later dirs were never scanned: run it again with a higher `--max`.
   - `01-refs.json` can pass 1 MB: never Read it whole; query it with `jq`, e.g. `jq -r '.hits[] | select(.file | contains("/tools/")) | "\(.file):\(.line) \(.kind) \(.text)"' 01-refs.json`.
2. One row per reader file — a record dir (history: `specs/`, `docs/`, `reviews/`, old plans) gets one `human doc` row per dir unless a tool parses it. A hit in a code comment is no reader; a comment that cites the target's line numbers (`x.md:32-36`) → Findings (it goes stale). A message string a tool prints is a reader by what it names. A `label` hit cites a heading; an `invocation` hit can cite a step in words, too — read its line:

| Way | Binds to | Examples |
|---|---|---|
| imports whole | path | `@`-import · a link manifest or glob (`dpf.*.md`) |
| cites a heading | heading text | `§ Step 8` · `"sourceAnchor": "### Step 1 — …"` · "follow section X" |
| parses | heading lines with a prefix · a line pattern · a token count | a drift check over `### Step ` lines · a constant-owner regex · a pin `file:name:count` |
| calls | invoked name or path | `/<name>` · a script that runs it with a variable path (`dpf.$stage.md`) |
| lists | listing line | frontmatter `description` |
| human doc | path | README |

   A test that asserts the target's text is its guard: name the test.
3. Models: every model that runs the target — Claude session models, and a local model through an unattended operator or a pipeline. Nothing on disk names them (e.g. a personal skill) → `Claude session models` + a Finding for the owner. A harness that loads the text but cannot use Read cannot follow a router pointer → Finding, owner decides.
4. The target is on a dpf path (the project's rule, e.g. dp-forge `CLAUDE.md` rule 6): also run that project's impact-trace procedure (dp-forge: `claude-artifacts/standards/DPF-COMMAND-AUTHORING.md` § Impact trace) and merge its readers in — its reader greps repeat `refs`; take what they add, e.g. the local-model class table.

## 3. Step map

Per step or section, in execution order (note where it differs from file order):

| Step | Lines | Chars | Writes on disk | Done evidence (command → expected) | Re-run safe? | Held only in conversation |
|---|---|---|---|---|---|---|

- Evidence is a command over disk (`test -f`, a validator exit 0, a `jq` field, a gate exit 0) — never "the model remembers".
- A step that writes nothing: `none — idempotent` when a re-run is harmless (read-only gate, cached check), else `none — conversation only` (an answer or a decision not yet written) → a resume hazard: list it under Findings.
- An artifact an earlier run of the target can leave behind (a re-run regenerates it) proves nothing about this run → mark `needs run record`.
- Lookahead: a step that uses text a later step defines (it works today only because the whole file is in context) → mark `lookahead <step>`; phase 02 lifts that text into a ref.

## 4. Lines that cannot move freely

From `01-measure.json` and the readers:

| Line class | Constraint |
|---|---|
| substitution: the argument forms (`$ARGUMENTS`, `$N`, `$<name>`), `${CLAUDE_…}`, the shell-injection forms (an exclamation mark directly before a code span; a fence opened with three backticks and an exclamation mark) | expands only in the invoked file → router. A `$N` inside a shell snippet (`awk '{print $1}'`) is replaced at invocation whenever argument N exists: also a Finding for the owner |
| `@`-import | not expanded in a skill body either way → moves with its block; list each |
| file-relative reference (`FORMAT.md (this dir)`, `./x.md`) | resolves from its own file's dir → its part sits in the original's dir, or the block stays in the router |
| relative wording (`below`, `above`, `the following`, `this step`) | its referent stays in the same file, or glue names it |
| pinned (§ 2: a heading or line a parser, pin or citation binds to) | stays readable where the reader looks — usually a router index line |

## 5. Record

`01-inventory.md`, line 1 `STATUS: done`, line 2 `VERDICT: split — body <n> chars, <m> bytes`, then:

- **Target** — path, kind, invoked name, how and where it is linked, which projects see it live, models, dpf path yes/no + reason, local-model input yes/no + class.
- **Readers** — the table of § 2; **Untraced readers**.
- **Step map** — § 3.
- **Pinned and constrained lines** — § 4, with line numbers.
- **Twins** — the same rule held on another path (e.g. a pipeline prompt that cites a section of the target).
- **Findings** — resume hazards, anything a verbatim split cannot fix.

Then run `<CS> state <target>`.
