<!-- LLM-PRIMARY: dp-split-skill phase 04 — deterministic verification of the split with check-split.py verify; fix through coverage.json and glue only. -->

# Phase 04 — Verify

Input: `coverage.json`, the built files, `00-original.md`. Output: `04-verify.txt`.

1. `W=<workdir>; grep -h '^accepted: ' "$W/04-verify.txt" > "$W/acc.tmp" 2>/dev/null; <CS> verify "$W" > "$W/04-verify.txt"; echo "exit=$?"; cat "$W/acc.tmp" >> "$W/04-verify.txt"; rm -f "$W/acc.tmp"`, then read `04-verify.txt`. Exit 0 = pass (warnings allowed), 3 = at least one FAIL, 2 = bad input (missing file, invalid `coverage.json`, a file reached through a symlink). Earlier `accepted:` lines (step 3) are kept; one whose WARN is gone does no harm.
2. Fix every FAIL in `coverage.json` or a glue file, `<CS> build <workdir>`, verify again. MUST NOT edit a built file by hand (V1 fails, the next build reverts it). MUST NOT change original text to pass a check.

| Check | Meaning | Fix |
|---|---|---|
| V1 | a file on disk differs from its composition | rebuild |
| V2 | blocks leave a gap, overlap, or miss the body's start or end | correct `blocks` |
| V3 | a block unused, used twice, or a `dup` over 3 lines or in its own file | correct `items` |
| V4 | original lines missing or extra across the new files | a block is missing or text was typed — use blocks |
| V5 | a glue line repeats an original line | put the block there instead |
| V6 | router or part over its hard budget | move a block to another part or a ref (new boundary → phase 02) |
| V7 | a substitution line outside the router · a substitution form in a glue line (`${CLAUDE_…}` only in a skill's router glue) | move its block into the router · reword the glue (awk field `$(2)`, never `$2`; refs go in the router part table) |
| V8 | a pointer resolves to no file | fix the glue path |
| V9 | a part no router pointer names, a ref nothing names, a stray (a file listed in `03-built.txt` that `coverage.json` no longer lists), a part or ref under `commands/` | point at it · delete the stray (a file no build wrote is never reported) · another dir (phase 02) |
| V10 | router frontmatter differs from the original | restore; only `frontmatter_add` may add lines |
| V11 | an incoming binding broken (heading or path gone) | keep the heading in the file the reader names (router index line), or a reader update (phase 02) |
| V12 | a file-relative reference no longer resolves from its new file | move the part into the original's dir, or keep the block in the router |

3. WARN — V6 over target, V13 relative wording whose referent sits in another file, V14 blocks out of original order within a file, V5 glue over 4 lines in a part: fix, or append one line `accepted: <the WARN line, verbatim> — <reason>` to `04-verify.txt`. State keeps phase 04 while a WARN is neither fixed nor accepted.
4. A FAIL that needs a new boundary or location → set `02-design.md` line 1 to `STATUS: partial` + the reason; state then returns phase 02.

Done when verify exits 0 and every WARN is accepted. Run `<CS> state <target>`: it re-runs verify, so any later edit of a built file, a glue file or `coverage.json` reopens this phase.
