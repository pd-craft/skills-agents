<!-- LLM-PRIMARY: dp-split-skill glue templates — the only new text a split adds: the target router's part table and resume rules, its index lines, and each part's and ref's header and footer. Fill the <…>; keep the wording. -->

# Router and part glue

Placeholders: `<name>` invoked name · `<Pn>` pointer to part n (form per `02-design.md` § Location) · `<refs>` the pointers to the refs a part needs, or `—` · `<check>` a done-evidence command and its expected result · `<record>` the run record path · `<locate>` a read-only command that prints a value the checks name (a branch, a feature dir) · `<last action>` what the target does once every part is done. Drop every `[record: …]` clause when the design has no run record, every `[no record: …]` clause when it has one, and every `[locate: …]` clause when the checks name only fixed paths.

The router is the invoked file: Claude Code replaces `$ARGUMENTS`, `$<digit>` and `${CLAUDE_…}` in it at every invocation. Filled glue holds none of them but a `${CLAUDE_SKILL_DIR}` pointer (V7 fails the rest).

## glue/router-rules.md — after the router's original intro blocks

```markdown
## Parts and resume

This file is the router: it stays in context whole after a compaction. The text of every step is in the parts below; read a part only when it is the current one.

| # | Part — Read it whole, in one call | Read with it | Steps | Re-derive on entry | Done when (on disk) | Next |
|---|---|---|---|---|---|---|
| 1 | `<P1>` | <refs> | <steps> | — | [record: `part 1 done` in `<record>` ·] <check> | 2 |
| 2 | `<P2>` | <refs> | <steps> | <what an earlier part held only in conversation — the command or step that re-derives it, or —> | [record: `part 2 done` in `<record>` ·] <check> | 3 |

1. Fresh start — `/<name>` was just typed now (an interrupted run typed again, in a new session too, starts fresh; a re-attach note after a compaction is no typing), no caller names one section (rule 7 comes first), and [record: either ]no summary of this run sits above[record: , or `<record>` is missing or ends with `complete`]: [record: write `<record>` with `printf 'run %s /<name>\n' "$(date -u +%FT%TZ)" > "<record>"`, then read part 1][no record: apply rule 2 — only this run leaves the artifacts its checks see].
2. Every other entry — after a compaction, an interruption in this session, or a part's end: [locate: first run `<locate>`; the checks use what it prints. Then ]check "Done when" from row 1 down; the first row whose check fails is the current part. Disk decides; a summary or memory is no evidence. After a compaction the re-attach note above this file says not to re-execute: these rules resume the run the summary names and start nothing; a fresh start needs `/<name>` typed now.
3. Read only the current part, whole, in one Read call, then each ref its row lists; after a compaction read them again even when you remember them. Never re-read a part whose row holds.
4. Entering a part by rule 2: first re-derive what its "Re-derive on entry" cell names; then run its steps in order — a step whose output exists and passes its own check is checked, not redone.
5. A check that errors (exit 2, a missing tool, an unreadable file): STOP and report it; never guess a part.
6. A later row holds while an earlier row fails (an artifact went missing or invalid): the earlier part is current and every later part counts as not done[record: — first drop their lines: `awk -v k=<n> '!/^part [0-9]+ done$/ || $(2) < k' "<record>" > "<record>.tmp" && mv "<record>.tmp" "<record>"`, `<n>` = the current part's number].
7. Sent for one named section — by a caller ("follow section X"), or by a part ("re-run Step X") —, checked before rule 1: read the part that holds it, do only that section, then return; rules 1–6 do not apply to that hop.
8. Every row holds: <last action>[record: , then `echo complete >> "<record>"` — `<record>` already ends with `complete` → the run is over: report it, do nothing else].
```

## glue/router-index-head.md — only when a reader binds to heading lines

```markdown
## Index

Each heading below is an index line only: its text is under the same heading in the part named on the `## Part` line above it.
```

## glue/index-part-NN.md — one per part, followed by that part's pinned heading lines (dup blocks)

```markdown
## Part <n> — `<Pn>`
```

## glue/part-NN-head.md — first lines of each part

```markdown
<!-- LLM-PRIMARY: /<name> part <n> of <m> — <steps>. Loaded by its router `<router path>`, which holds the rules every part follows. -->
```

A part names no ref pointer: `${CLAUDE_SKILL_DIR}` does not expand in a file the model Reads. Its refs are in the router's "Read with it" cell.

## glue/part-NN-foot.md — last line of each part

```markdown
End of part <n>.[record: Append `part <n> done`: `echo 'part <n> done' >> "<record>"`.] Back to the router: re-check "Done when" (rule 2).
```

## glue/ref-<slug>-head.md — first lines of each ref

```markdown
<!-- LLM-PRIMARY: /<name> shared text — <what>; read by parts <list>. -->
From <the step or section it came from>:
```

The `From …` line is needed when the ref's text says "this step", "above" or "below".
