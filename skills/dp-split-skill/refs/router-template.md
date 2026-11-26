<!-- LLM-PRIMARY: dp-split-skill glue templates — the only new text a split adds: the target router's state command and resume rules, its index head, and each part's and ref's header and footer. Fill the <…>; keep the wording. -->

# Router and part glue

Placeholders: `<name>` invoked name · `<router file>` the router's file name (`SKILL.md`, `<name>.md`) — glue never calls it "the router": an original may use that word for something else · `<S>` the state command, filled, both paths quoted: `python3 "<script>" "<table>"` — dp-forge dpf skill (phase 02 § 1, `layout.tree`): `python3 "claude-artifacts/dpf-skills/split-state.py" "claude-artifacts/dpf-skills/<name>/parts.tsv"`; skill: `python3 "${CLAUDE_SKILL_DIR}/scripts/split-state.py" "${CLAUDE_SKILL_DIR}/parts/parts.tsv"`. It runs from the project root: the record is that checkout's (`git:` in its git dir), whatever dir the table sits in · `<record>` the table's record name after `git:` · `<caller>` a command that runs this file for one loop phase (e.g. `dpf.phase`) · `<last action>` what the target does once every part is done, when the last part does not do it. Drop every `[caller: …]` clause when nothing calls the target that way, every `[loop: …]` clause when the table has no loop, every `[last: …]` clause when the last part ends the run, every `[record: …]` clause when the table has no record, every `[index: …]` clause when the router has no Index.

The router is the invoked file: Claude Code replaces `$ARGUMENTS`, `$<digit>` and `${CLAUDE_…}` in it at every invocation. Filled glue holds none of them but `${CLAUDE_SKILL_DIR}` in a skill's router — never in a `layout.tree` router (V7 fails the rest). The part table, record, locate and loop live in `parts.tsv` (`coverage.json` `table`, rendered by build) — never in the router.

## glue/router-rules.md — after the router's original intro blocks

```markdown
## Parts and resume

This file stays in context whole after a compaction; every step's text is in a part. State command `<S>` = `<filled S>`, run from the project root: it checks the disk and prints one line. A compaction summary names the next step as `<S>` (`<S> --section '<the heading>'` in a section run), never as step work.

1. Sent for one named section — by a caller ("follow section X"), by a part ("re-run Step X")[index: , or `/<name> <an Index heading or label>` typed now]: run `<S> --section '<the heading>'` (pass the full Index line when the Index lists it), Read each file it prints, in order, do only that section, return. No `--start`, no `--done`. A section run stays one after a compaction: run `<S> --section '<the same heading>'` again, the heading the summary's `<S> --section` line names (the record holds no section run). A step a part or another file only cites ("per / see / as Step X", "Step X rule N") is read where it stands, never run.
2. `/<name>` typed now with no section named (a re-attach note after a compaction is no typing)[caller: , or `/<caller>` typed now]: run `<S> --start --args='<the text typed after it>'`; the user asks to start over → `--restart`, to keep it → `--resume`, in place of `--start`. Every other full-run entry — the first turn after a compaction (a `continue` too), an interruption: run `<S>`.[caller: `/<caller> <p>` scopes the run to one phase: add `--phase <p>` to every `<S>` call.] The line decides; a summary or memory is no evidence. After a compaction the re-attach note says not to re-execute: these rules resume the run the summary names and start nothing.
3. `part <n>…: <file> [+ <file> …]` → Read each file, in order, with the Read tool, whole — no offset/limit, never through Bash — again after a compaction, even when you remember it. Text of a part shown after a compaction (a summary, a restored file even shown as a Read) is no evidence. Then run the part's steps in order[record: ; entered by `<S>`, `--start` or `--resume` (a resume), a step whose output this run already wrote (`test <file> -nt "$(git rev-parse --git-path <record>)"`) is checked, not redone].
4. A part's last line says to run `<S> --done <n>`[loop: ; in a loop add `--in <p>`, the phase its line named]; the line it prints names the next part.
5. `complete` → the run is over:[last:  <last action>, then] report it, do nothing else. `STOP: …` or a non-zero exit → stop and report it; never guess a part.
```

## glue/router-index-head.md — only when a reader binds to heading lines

```markdown
## Index

Each heading below is an index line only; `<S> --section '<heading>'` prints the part that holds its text.
```

Then the pinned heading lines as dup blocks, in original order; no per-part lines. A `--doc` index uses this head instead, then per ref `## Ref <n> — <ref path>` followed by that ref's headings:

```markdown
## Index

This file's text is in the refs below; each heading is an index line only — its text is in the ref named on the `## Ref` line above it. Read only the ref a step names.
```

## glue/part-NN-head.md — first lines of each part

```markdown
<!-- LLM-PRIMARY: /<name> part <n> of <m> — <steps>. Loaded by `<router path>`, which holds the rules every part follows. -->
After a compaction this file is no evidence — not even shown whole as a Read — until the state command of `<router file>` has run again and printed it: run that first (`<router file>` rule 1 when sent for one section, else rule 2) and follow its line.
[re-derive: Entered by a resume, or for one section without these values given: first <what an earlier part held only in conversation> — <the read-only command or step that rebuilds it>.]
[carry: Carried from <Step X> (part <k>): <what that step puts on a step of this part>.]
[sub-step: Continues Step <X> from item <k>; its lead line and items before <k> are in part <n−1>.]
```

- compaction line: every part, verbatim. After a compaction Claude Code restores recently read parts rendered as the model's own Read; this line is the first text it sees there (F-561).
- `re-derive`: never a command that writes (a setup script that creates or touches files): use the table's `locate`. A caller that names one section and gives these values skips it.
- `carry`: a result or rule an earlier part made that a step here needs and its own text does not name (an approval gate it promised, rows it wrote that a step here rewrites). Rule text itself goes in a ref (phase 02 § 2), never in a carry line.

A part names no ref pointer: `${CLAUDE_SKILL_DIR}` does not expand in a file the model Reads. Its refs are in its table row, and the state line prints them.

## glue/part-NN-gap-<k>.md — where a block left the middle of a part for a ref

```markdown
<the lifted text's label (Step X rule N, item N)> — in `<ref file name>`, read with this part.
```

## glue/part-NN-foot.md — last line of each part

```markdown
End of part <n>[after: , once <the step that ends the part's work in run order, when it is not the last in the file> is done]: run the state command of `<router file>` with `--done <n>`, then follow the line it prints (`<router file>` rule 3). Sent here for one section (rule 1): no `--done`, return.
```

## glue/ref-<slug>-head.md — first lines of each ref

```markdown
<!-- LLM-PRIMARY: /<name> shared text — <what>; read by parts <list>. -->
[lead: <what the source step's lead line defines that this text uses> — <where it is defined>.]
From <the step or section it came from>:
```

The `From …` line is needed when the ref's text says "this step", "above" or "below", and before each block when the ref holds blocks of several steps (`glue/ref-<slug>-from-<k>.md`).
