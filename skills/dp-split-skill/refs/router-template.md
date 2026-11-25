<!-- LLM-PRIMARY: dp-split-skill glue templates — the only new text a split adds: the target router's state command and resume rules, its index head, and each part's and ref's header and footer. Fill the <…>; keep the wording. -->

# Router and part glue

Placeholders: `<name>` invoked name · `<S>` the state command, filled, both paths quoted: `python3 "<script>" "<table>"` — dp-forge dpf skill (phase 02 § 1, `layout.tree`): `python3 "claude-artifacts/dpf-skills/split-state.py" "claude-artifacts/dpf-skills/<name>/parts.tsv"`; skill: `python3 "${CLAUDE_SKILL_DIR}/scripts/split-state.py" "${CLAUDE_SKILL_DIR}/parts/parts.tsv"`. It runs from the project root: the record is that checkout's (`git:` in its git dir), whatever dir the table sits in · `<caller>` a command that runs this file for one loop phase (e.g. `dpf.phase`) · `<last action>` what the target does once every part is done, when the last part does not do it. Drop every `[caller: …]` clause when nothing calls the target that way, every `[loop: …]` clause when the table has no loop, every `[last: …]` clause when the last part ends the run.

The router is the invoked file: Claude Code replaces `$ARGUMENTS`, `$<digit>` and `${CLAUDE_…}` in it at every invocation. Filled glue holds none of them but `${CLAUDE_SKILL_DIR}` in a skill's router — never in a `layout.tree` router (V7 fails the rest). The part table, record, locate and loop live in `parts.tsv` (`coverage.json` `table`, rendered by build) — never in the router.

## glue/router-rules.md — after the router's original intro blocks

```markdown
## Parts and resume

This file is the router: it stays in context whole after a compaction; every step's text is in a part. State command `<S>` = `<filled S>`, run from the project root: it checks the disk and prints one line.

1. Sent for one named section — by a caller ("follow section X") or by a part ("re-run Step X"): run `<S> --section '<the heading>'` (pass the full Index line when the Index lists it), Read each file it prints, in order, do only that section, return. No `--start`, no `--done`.
2. `/<name>` typed now (a re-attach note after a compaction is no typing)[caller: , or `/<caller>` typed now]: run `<S> --start --args='<the text typed after it>'`; the user asks to start over → `--restart` in place of `--start`. Every other entry — after a compaction, an interruption, a part's end: run `<S>`.[caller: `/<caller> <p>` scopes the run to one phase: add `--phase <p>` to every `<S>` call.] The line decides; a summary or memory is no evidence. After a compaction the re-attach note says not to re-execute: these rules resume the run the summary names and start nothing.
3. `part <n>…: <file> [+ <file> …]` → Read each file, in order, with the Read tool, whole — no offset/limit, never through Bash — again after a compaction, even when you remember it. Text of a finished part shown after a compaction (a summary or a restored file) is no evidence. Then run the part's steps in order; a step whose output exists and passes its own check is checked, not redone.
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
<!-- LLM-PRIMARY: /<name> part <n> of <m> — <steps>. Loaded by its router `<router path>`, which holds the rules every part follows. -->
[re-derive: Entered after a resume: first <what an earlier part held only in conversation> — <the command or step that rebuilds it>.]
[sub-step: Continues Step <X> from item <k>; its lead line and items before <k> are in part <n−1>.]
```

A part names no ref pointer: `${CLAUDE_SKILL_DIR}` does not expand in a file the model Reads. Its refs are in its table row, and the state line prints them.

## glue/part-NN-foot.md — last line of each part

```markdown
End of part <n>: run the router's state command with `--done <n>`, then follow the line it prints (router rule 3).
```

## glue/ref-<slug>-head.md — first lines of each ref

```markdown
<!-- LLM-PRIMARY: /<name> shared text — <what>; read by parts <list>. -->
From <the step or section it came from>:
```

The `From …` line is needed when the ref's text says "this step", "above" or "below".
