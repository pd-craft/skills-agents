# Refresh: make a stale doc true, then stamp it

For each doc that the check names as stale, and for each map or flow doc that this work wrote:

1. Read what changed in its watched files since its `checked:` commit: `git log` and `git diff` of the code repo from that commit, for the paths of its `watch:`. A new doc has no such commit: compare all of it.
2. Compare the doc with the code as it is. Correct what no longer holds, add what the change brought and belongs in this file, remove what the code or another file shows by itself (`files.md`).
3. With the code committed, run `arch-check.py stamp <doc>…`: it sets `checked:` to the code repo's commit and changes no other line.

- Never stamp a doc that was not compared with the code. A doc that needed no correction is stamped all the same: the stamp says when it was compared.
- `stale` compares commits: a doc stamped before its code is committed turns stale at that commit.
- `stale` sees only the files of `watch:`: a doc that the work made false in another way is corrected too.
- Until its first stamp, a new map or flow doc makes `stale` and `gate` report a git error for its `checked:` placeholder; neither fails for it.
