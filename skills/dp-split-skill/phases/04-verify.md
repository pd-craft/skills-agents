<!-- LLM-PRIMARY: dp-split-skill phase 04 — deterministic verification of the split with check-split.py verify; fix through coverage.json and glue only. -->

# Phase 04 — Verify

Input: `coverage.json`, the built files, `00-original.md`. Output: `04-verify.txt`.

1. `W=<workdir>; grep -h '^accepted: ' "$W/04-verify.txt" > "$W/acc.tmp" 2>/dev/null; <CS> verify "$W" > "$W/04-verify.txt"; echo "exit=$?"; cat "$W/acc.tmp" >> "$W/04-verify.txt"; rm -f "$W/acc.tmp"`, then read `04-verify.txt`. Exit 0 = pass (warnings allowed), 3 = at least one FAIL, 2 = bad input (missing file, invalid `coverage.json`, a file reached through a symlink). Earlier `accepted:` lines (step 3) are kept; one whose WARN is gone does no harm.
2. Fix every FAIL in `coverage.json` or a glue file, `<CS> build <workdir>`, verify again. MUST NOT edit a built file by hand (V1 fails, the next build reverts it). MUST NOT change original text to pass a check.

| Check | Meaning | Fix |
|---|---|---|
| V0 | `00-original.md` differs from the target bytes `init` copied | `init <target> --new` |
| V1 | a file on disk differs from its composition, or the table differs from `coverage.json` `table` | rebuild |
| V2 | blocks leave a gap, overlap, or miss the body's start or end | correct `blocks` |
| V3 | a block unused, used twice, or a `dup` over 3 lines or in its own file; a transform block placed in a file | correct `items` |
| V4 | original lines missing or extra across the new files | a block is missing or text was typed — use blocks |
| V5 | a glue line repeats an original line | put the block there instead |
| V6 | router over 5,000 bytes (the whole file plus its `@` imports) or a part over its hard budget | move a block to another part or a ref (new boundary → phase 02) |
| V7 | a substitution line outside the router · a substitution form in a glue line (`${CLAUDE_…}` only in a skill's router glue; none in a `layout.tree` router, original lines too) | move its block into the router · reword the glue (awk field `$(2)`, never `$2`; refs go in the table row) |
| V8 | a pointer resolves to no file | fix the glue path |
| V9 | a part no table row names, a ref nothing names, a stray (a file listed in `03-built.txt` that `coverage.json` no longer lists, or a file in the parts or refs dir that `coverage.json`, a build and git do not know), a part or ref under `commands/` | point at it · delete the stray (a git-tracked file is never reported) · another dir (phase 02) |
| V10 | router frontmatter differs from the original | restore; only `frontmatter_add` may add lines |
| V11 | an incoming binding broken (heading or path gone) | keep the heading in the file the reader names (router index line), or a reader update (phase 02) |
| V12 | a file-relative reference no longer resolves from its new file | move the part into the original's dir, or keep the block in the router |
| V14 | the table rows run the parts out of original order (each part's first block must start after the previous row's) | reorder the rows or move blocks (phase 02) |
| V15 | an `@` line in a part or ref · a router `@` line whose file is missing · a transform that is not an `@` line, whose ref no table row names, whose refs lack a line of the imported file (unless it is their `--doc` index), or without `02-approval.md` `approved` | keep the line in the router or transform it · fix the path · phase 02 |
| V16 | no table (skill, command) or a table on a `--doc` · the state script missing or not byte-equal to the canonical · a table that does not parse · a part in 0 or ≥ 2 rows · the router naming neither the table nor the script | build · `coverage.json` `table` · router glue |
| V18 | an index heading, or its label (`Step 7`), resolves through `split-state.py --section` to another file, or STOPs | a boundary that puts the competing heading or label in the same file (phase 02) |

3. WARN — V6 over target, V7 a `$ARGUMENTS` mention outside the router (accept when the line means the input the router shows; never a verbatim line), V13 relative wording whose referent sits in another file, V14 blocks out of original order within a file, V5 glue over 4 lines in a part, V15 a do-not-Read clause about an import in the original, V17 an XML tag balanced in the original but not in a built file, V19 a table check with `test -f` before `jq -e` (use `test -s`), V20 a check that tests a file with no `-nt "$RECORD"` while the table has a record (accept when only this run writes that file): fix, or append one line `accepted: <the WARN line, verbatim> — <reason>` to `04-verify.txt`. State keeps phase 04 while a WARN is neither fixed nor accepted.
4. A FAIL that needs a new boundary or location → set `02-design.md` line 1 to `STATUS: partial` + the reason; state then returns phase 02.

Done when verify exits 0 and every WARN is accepted. Run `<CS> state <target>`: it re-runs verify, so any later edit of a built file, a glue file or `coverage.json` reopens this phase.
