<!-- LLM-PRIMARY: dp-split-skill phase 03 — build the router, parts and refs mechanically from coverage.json; original text moves verbatim, only glue is written. -->

# Phase 03 — Build

Input: `02-design.md` (`STATUS: done`), `02-approval.md` (`approved` or `not-required`), `00-original.md`. Output: the new files on the branch, `coverage.json`, `glue/*.md`, `03-build.md` — all but the new files in the work dir.

1. **Branch.** Per `02-design.md` § Proof plan; MUST NOT write in a checkout a project links live. dp-forge: `git worktree add .claude/worktrees/split-<name> -b split/<name>`; a shared skill repo: `git -C <repo> worktree add <path outside every linked dir> -b split/<name>`; an unlinked target: a branch. Root = the worktree (or checkout) root.
2. **Glue.** One file per insertion in `<workdir>/glue/`, wording from `<skill dir>/refs/router-template.md`, placeholders filled: `router-rules.md`, `router-index-head.md`, `index-part-NN.md`, `part-NN-head.md`, `part-NN-foot.md`, `ref-<slug>-head.md`. Each ends with a newline. A glue line MUST NOT repeat an original line.
3. **`coverage.json`** in the work dir (full schema: `<CS> verify --help`):

```json
{
  "schema": 1,
  "root": "<abs worktree root>",
  "layout": {"router": "<root-relative router path>", "parts_dir": "<root-relative>", "refs_dir": "<root-relative or null>",
             "pointer_prefixes": [{"prefix": "${CLAUDE_SKILL_DIR}/", "base": "<root-relative router dir>"}]},
  "frontmatter_add": [],
  "blocks": [{"id": "B01", "start": 13, "end": 18}],
  "files": [
    {"path": "<root-relative>", "role": "router", "items": [{"block": "B01"}, {"glue": "glue/router-rules.md"}, {"block": "B07", "dup": true}]},
    {"path": "<root-relative>", "role": "part", "items": [{"glue": "glue/part-01-head.md"}, {"block": "B07"}, {"block": "B08"}, {"glue": "glue/part-01-foot.md"}]}
  ],
  "incoming": [{"from": "<file>:<line>", "kind": "heading", "target": "<root-relative>", "heading": "### Step 1 — …"}]
}
```

   - `blocks` = the Blocks table of `02-design.md`; `files` = Parts, Refs and the router outline; `dup: true` only for a router index copy of a ≤ 3-line block.
   - `pointer_prefixes`: every prefix a pointer to a part or ref starts with, and the root-relative dir it stands for — a skill: `${CLAUDE_SKILL_DIR}/` → the skill dir; a command: its repo-relative parts dir → the same dir.
   - `incoming`: each reader row whose binding must still hold — a heading a reader cites, a path it names.
4. **Build.** `<CS> build <workdir>` — composes every file (router: original frontmatter + `frontmatter_add`, then items) and writes it under root; the router replaces the original path inside the worktree only. Exit 2 → fix `coverage.json` or a glue file, build again.
5. **Companion reader updates** (`02-design.md` § Reader updates) are not made here: list each as a pending row in `03-build.md`; each lands in its own commit before the merge (phase 06).
6. **Record** `03-build.md`: line 1 `STATUS: done`, then root, branch, the `build` output (files and sizes), pending companion rows. Then run `<CS> state <target>` — it runs verify next.
