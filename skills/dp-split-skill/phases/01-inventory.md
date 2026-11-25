<!-- LLM-PRIMARY: dp-split-skill phase 01 — inventory the target: size, structure, steps and the on-disk evidence each leaves, readers, incoming references, local-model readers, substitution and @-import lines. -->

# Phase 01 — Inventory

Input: the target path; the work dir from `<CS> state` (`<CS>` = the check-split.py path on the router's `<CS>` line). Output in the work dir: `00-target.json`, `00-original.md`, `01-measure.json`, `01-refs.json`, `01-inventory.md`. Read the target only through `00-original.md`, by section (`grep -n '^#'`, then Read with offset + limit). MUST NOT edit the target.

## 1. Measure

1. No work dir yet → `<CS> init <target>`. It writes `00-target.json` (kind, invoked name, body chars and bytes, verdict), `00-original.md` (byte copy) and `01-measure.json` (outline with per-section chars and bytes, substitution lines, `@`-imports, file-relative references, relative wording).
2. `verdict: no-split` (body < 10,000 chars) → write `01-inventory.md` as `STATUS: done` + `VERDICT: no-split — body <n> chars`, then run state (it returns `stop`). An owner who wants the split anyway: `<CS> init <target> --threshold <n>` (a stopped work dir is finished; init starts a new one).

## 2. Readers and incoming references

1. `<CS> refs <workdir>` → `01-refs.json`: every line naming the target's path, file name, invoked name (`/<name>`), a dir pattern that covers it (`<dir>/*`, `<dir>/{`, `<dir>/$`), or one of its heading lines — over the target's repo and the session repo, links followed. Add `--root <dir>` for every other project that links the target; a shared repo's linking projects that the owner does not name go under Untraced.
2. One row per reader file; a hit in a comment is no reader:

| Way | Binds to | Examples |
|---|---|---|
| imports whole | path | `@`-import · a link manifest or glob (`dpf.*.md`) |
| cites a heading | heading text | `§ Step 8` · `"sourceAnchor": "### Step 1 — …"` · "follow section X" |
| parses | heading lines with a prefix · a line pattern · a token count | a drift check over `### Step ` lines · a constant-owner regex · a pin `file:name:count` |
| calls | invoked name or path | `/<name>` · a script that runs it with a variable path (`dpf.$stage.md`) |
| lists | listing line | frontmatter `description` |
| human doc | path | README |

   A test that asserts the target's text is its guard: name the test.
3. Models: every model that runs the target — Claude session models, and a local model through an unattended operator or a pipeline. A harness that loads the text but cannot use Read cannot follow a router pointer → Finding, owner decides.
4. The target is on a dpf path (the project's rule, e.g. dp-forge `CLAUDE.md` rule 6): also run that project's impact-trace readers step and merge its readers in.

## 3. Step map

Per step or section, in execution order (note where it differs from file order):

| Step | Lines | Chars | Writes on disk | Done evidence (command → expected) | Re-run safe? | Held only in conversation |
|---|---|---|---|---|---|---|

- Evidence is a command over disk (`test -f`, a validator exit 0, a `jq` field, a gate exit 0) — never "the model remembers".
- A step that writes nothing: `none — idempotent` when a re-run is harmless (read-only gate, cached check), else `none — conversation only` (an answer or a decision not yet written) → a resume hazard: list it under Findings.
- An artifact an earlier run of the target can leave behind (a re-run regenerates it) proves nothing about this run → mark `needs run record`.

## 4. Lines that cannot move freely

From `01-measure.json` and the readers:

| Line class | Constraint |
|---|---|
| substitution (`$ARGUMENTS`, `$N`, `$<name>`, `${CLAUDE_…}`, `` !`…` ``, a ```` ```! ```` block) | expands only in the invoked file → router |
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
