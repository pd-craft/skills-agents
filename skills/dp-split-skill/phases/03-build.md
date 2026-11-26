<!-- LLM-PRIMARY: dp-split-skill phase 03 — build the router, parts and refs mechanically from coverage.json; original text moves verbatim, only glue is written. -->

# Phase 03 — Build

Input: `02-design.md` (`STATUS: done`), `02-approval.md` (`approved` or `not-required`), `00-original.md`. Output: the new files on the branch, `coverage.json`, `glue/*.md`, `03-built.txt`, `03-build.md` — all but the new files in the work dir. Re-entry (state returned here again): keep the branch, the glue and `coverage.json`; change only what `02-design.md` changed, then build.

1. **Branch.** Per `02-design.md` § Proof plan, in the repo that holds the real file: `00-target.json` `target_repo` (never the repo of a link to it). MUST NOT write in a checkout a project links live. Name both after the work dir's basename `<wd>` (`split-<name>-<stamp>`): branch `split/<wd>`, so a `--new` run never meets an abandoned run's branch. It exists already → reuse it (no `-b`). A `target_repo` any project links (`01-inventory.md` § Target — e.g. skills-agents, or dp-forge for a dpf skill) → `git -C <target_repo> worktree add <path outside every linked dir> -b split/<wd>` (dp-forge: `.claude/worktrees/<wd>`), never a branch switched in that checkout; a target no project links: a branch; no repo (`target_repo: null`): a scratch copy of the target's dir, swapped in by phase 06 § 4. Root = the real path of the worktree (or checkout, or copy's parent) root — `build` refuses a root or a file reached through a symlink (a project's `.claude/skills/<name>` link would carry the write into the live checkout).
2. **Glue.** One file per insertion in `<workdir>/glue/`, wording from `<skill dir>/refs/router-template.md`, placeholders filled: `router-rules.md`, `router-index-head.md`, `part-NN-head.md`, `part-NN-gap-<k>.md`, `part-NN-foot.md`, `ref-<slug>-head.md`, `ref-<slug>-from-<k>.md` (a `--doc` index has `index-ref-NN.md` instead). Each ends with a newline. A glue line MUST NOT repeat an original line.
3. **`coverage.json`** in the work dir (full schema: `<CS> verify --help`):

```json
{
  "schema": 2,
  "root": "<abs worktree root>",
  "layout": {"router": "<root-relative router path>", "parts_dir": "<root-relative>", "refs_dir": "<root-relative or null>",
             "pointer_prefixes": [{"prefix": "${CLAUDE_SKILL_DIR}/", "base": "<root-relative router dir>"}]},
  "frontmatter_add": [],
  "blocks": [{"id": "B01", "start": 13, "end": 18}],
  "files": [
    {"path": "<root-relative>", "role": "router", "items": [{"block": "B01"}, {"glue": "glue/router-rules.md"}, {"block": "B07", "dup": true}]},
    {"path": "<root-relative>", "role": "part", "items": [{"glue": "glue/part-01-head.md"}, {"block": "B07"}, {"block": "B08"}, {"glue": "glue/part-01-foot.md"}]}
  ],
  "incoming": [{"from": "<file>:<line>", "kind": "heading", "target": "<root-relative>", "heading": "### Step 1 — …"}],
  "table": {"path": "<root-relative parts.tsv>", "script": "<root-relative shipped split-state.py>", "name": "<invoked name>",
            "record": "git:<file>" | null, "locate": "<command>" | null, "inputs": "<command>" | null,
            "loops": [{"first": 4, "last": 6, "phases": "<command>"}],
            "rows": [{"part": "<root-relative>", "refs": ["<root-relative>"], "check": "<command>"}]},
  "transforms": [{"line": 78, "kind": "import-to-ref", "refs": ["<root-relative>"]}]
}
```

   - `blocks` = the Blocks table of `02-design.md`; `files` = Parts, Refs and the router outline; `dup: true` only for a router index copy of a ≤ 3-line block.
   - `pointer_prefixes`: every prefix a pointer to a part or ref starts with, and the root-relative dir it stands for — a skill: `${CLAUDE_SKILL_DIR}/` → the skill dir; a command: its repo-relative parts dir → the same dir; a tree skill (phase 02 § 1 row 2): `<tree>/` → `<tree>`.
   - `layout.tree` = `<tree>` for a tree skill, else absent: `router` = `00-target.json` `rel_path`, `parts_dir` = its dir, `refs_dir` null or that dir, `table.path` = `<that dir>/parts.tsv`, `table.script` = `<tree>/split-state.py`, `frontmatter_add` `[]` — build and verify refuse anything else (exit 2).
   - `incoming`: each reader row whose binding must still hold — a heading a reader cites, a path it names.
   - `table` = `02-design.md` Parts (check), Table (record, locate, inputs, loops); paths root-relative; a `--doc` target: `null`.
   - `transforms` = `02-design.md` Transforms; the transformed line is its own block, in no file.
4. **Build.** `<CS> build <workdir>` — composes every file (router: original frontmatter + `frontmatter_add`, then items), renders `table.path` from `coverage.json`, installs `table.script` from the canonical `split-state.py` when it is absent (a differing copy no build of this work dir wrote → exit 2: update the shipped copy in its own commit first), and writes it under root; the router replaces the original path inside the worktree only. It lists every path it wrote in `03-built.txt` (V9 finds a stray by it). Exit 2 → fix `coverage.json` or a glue file, build again; it also refuses before phase 02's gate passed, and an existing file no build wrote (pick another name: phase 02).
5. **Companion reader updates** (`02-design.md` § Reader updates) are not made here: list each as a pending row in `03-build.md`; each lands in its own commit before the merge (phase 06).
6. **Record** `03-build.md`: line 1 `STATUS: done`, line 2 `DESIGN: <design from <CS> state>`, then root, branch, the `build` output (files and sizes), pending companion rows. Then run `<CS> state <target>` — it runs verify next.
