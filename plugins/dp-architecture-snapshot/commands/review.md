---
description: "Architecture review of a project that has a snapshot (skill dp-architecture-snapshot): an overview in one run (APIs, wiring, build files), or the whole tree or a commit range in slices cut by script and read whole, with a coverage gate and one merged report. Run when the owner asks for one or an approved plan step names it; not the project's usual code review."
argument-hint: "overview | full | <branch> | <base>..<head> | <plan file>"
allowed-tools: Bash(arch-review.py:*)
---

# Architecture review

Review of: `$ARGUMENTS`. None: ask the owner, and say what each costs: `overview` is one run, `full` one run per slice and a merge run (step 1 prints the slices).

You are the caller: start the runs and read their replies; open no source and no result body; fix nothing afterwards (findings and decisions go to the owner). Every run is the agent `dp-architecture-snapshot:reviewer`, at most two at once. Only steps 1 and 5 depend on what is reviewed; an overview also skips the merge run (step 4).

`<config>`: the project's check config, `docs/architecture/arch-check.json` unless the project has one elsewhere. The project part is `review.md` beside it, optional: read it first; it names where runs and reports go and the project's tools. The docs repo: the git repo that holds `<config>`; `<code repo>`: the dir of the config's `repos.code`; `<main branch>`: the one the project part names, else `main`. `arch-review.py` is called by bare name: the plugin's `bin/` is on the Bash tool's PATH.

1. **Scope.** `D`: the run dir, `R`: the report path, both as the project part says; none: `D` a new git-ignored dir of the docs repo, `R` a new file beside it, outside `D`; `scope` creates `D`. Write both out in every later call. In the docs repo's root:

   | Review of | Command |
   |---|---|
   | an overview: how the blocks fit together, read from every API, the wiring and the build files, at the commit checked out in the code repo | `arch-review.py --config <config> scope <D> overview` |
   | the whole tree (`full`), at the same commit | `arch-review.py --config <config> scope <D>` |
   | a branch, a range, commits, a plan | `arch-review.py --config <config> scope <D> <base>..<head>` (a branch: `<main branch>..<branch>`; commits or a plan: the range they span, a plan's commits by `git -C <code repo> log --oneline --grep '<plan slug>'`) |

   It clones the commit under review (a range: its head) into `<D>/code`, where every run reads (uncommitted changes are not reviewed), writes `<D>/scope.md`, `<D>/arch-check.json` (the config with `code/` as its code repo), one file list per slice and, with a range, a `slice-<NN>.patch` per slice, and prints the slices. Exit 1: no file in scope, nothing to review. Exit 2: it says why; settle that first.
2. **Slice runs**, one per slice. Brief, nothing more: `<D>`, the slice, its list `slice-<NN>.tsv`, its result file `<D>/slice-<NN>.md`, and the plan file when a plan's commits are reviewed. No conclusion, earlier finding or report, guess at a cause, or word on what to read or skip.
3. **Gate.** `arch-review.py gate <D>` writes `<D>/gate.txt`. Exit 1: one more run per slice it names, the brief of step 2 with the list `slice-<NN>.todo.tsv` and the result file `<D>/slice-<NN>-2.md`; then the gate once more, whatever it says (exit 2: as in step 1).
4. **Merge run.** Brief, nothing more: `<D>`, `merge`, the report path `<R>`, the plan file as in step 2. Then `arch-review.py report <D> <R>`: it appends every slice result to the report, whole, and prints the findings counted by their head lines (exit 2: as in step 1). A result it names as not counted, or a sum that differs from the merge run's summary: say so to the owner. An overview has one slice and no merge run: `arch-review.py report <D> <R>` alone, which makes the result of slice 00 the report.
5. **Report.** It goes where the project part says; none: `<R>` stays where it is. Tell the owner the path, the `SUMMARY:`, what the gate left unread, and the highest peak context of the runs when the project part names a tool that shows it.
