# Scope: what is reviewed, and where the runs read it

What to review is the command's argument. None: ask the owner, and say what each costs: `overview` is one run, `full` one run per slice and a merge run (the command below prints the slices).

- `D` is the run dir, `R` the report path, both as the project's part says. It says nothing: `D` is a new dir that git does not track (in a git-ignored dir of the docs repo, else outside the repos), `R` a new file beside it, outside `D`; with a plan as the argument, `R` is a new file in the plan's dir. The command creates `D`. Write both out in every later call.
- The docs repo is the git repo that holds the check config; `<code repo>` the dir of the config's code repo; `<main branch>` the one the project's part names, else `main`.

Run in the docs repo's root:

| Review of | Command |
|---|---|
| An overview: how the blocks fit together, read from every API, the wiring and the build files, at the commit checked out in the code repo | `arch-review.py scope <D> overview` |
| The whole tree (`full`), at the same commit | `arch-review.py scope <D>` |
| A branch, a range, commits, a plan | `arch-review.py scope <D> <base>..<head>`. A branch: `<main branch>..<branch>`. Commits or a plan: the range they span; a plan's commits by `git -C <code repo> log --oneline --grep '(<plan slug> '` (the ending of `plan/form.md` rule 5) |

It clones the commit under review (a range: its head) into `<D>/code`, where every run reads; uncommitted changes are not reviewed. It writes `<D>/scope.md`, `<D>/arch-check.json` (the config with `code/` as its code repo), one file list per slice and, with a range, a `slice-<NN>.patch` per slice, and prints the slices.

| Exit | Means |
|---|---|
| 1 | No file in scope: nothing to review |
| 2 | It says why: settle that first. So for every later `arch-review.py` call |

Keys of the config that only the review reads (hot paths, critical files, its own settings): `arch-review.py --help`.
