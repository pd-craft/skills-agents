# Templates: how to fill one

A `<…>` is filled in and a `<!-- fill: … -->` line is deleted when filled. Who makes which file from which template, and when: the table in `../README.md`.

## Every template
- `<arch dir>`: the project's arch dir from the project root, `docs/architecture` unless the project chose another.
- `<project name>`, and what a fill line asks for: from the project.

## skeleton-*.md, rules-dp-arch.md
- Only `<arch dir>` is filled. The other `<…>` there (`<file>`, an `argument-hint`) are text for the reader and stay.
- Without `store` in `rule_sets` of the check config (below), lines 2 and 3 of `skeleton-plan.md` lose their `*-store.md` path.
- A check config outside `docs/architecture/`: the fill line of `rules-dp-arch.md`.

## arch-check.json
The keys and their syntax: `arch-check.py --help`.

- `repos`: `.` when the config sits in the repo root; otherwise the path from the config's dir to that root (`../..` from `docs/architecture/`). A one-repo project has both aliases at the same root.
- `<language>`: the language's name. It is the key of its `languages` entry, the `language` of each kind, and the name of its profile (`profiles/<language>/`), which goes into `profiles` once used.
- `languages.<language>`: replace the whole object with the content of the profile's `language.json`. Its own placeholders (kotlin `<root package>`; cpp `<source root>`, `<own top dirs>`; typescript `<alias prefix>`, `<alias dir>`; python `<source root>`) are filled as the profile's `layout.md` § Block and API says.
- A language without a profile: the minimum is `<extension with its dot>` (its file extensions, a list) and `<resolver>`, by the form of its imports: `package` (a package name: Kotlin, Java), `include` (a path from an include root: C, C++), `path` (a relative path or an alias: TypeScript), `module` (a dotted name from a module root: Python). An import form that none of them reads (Go: a path from `go.mod`) has no resolver yet: its files can be covered and held by text patterns, and `deps` says `nothing-resolved`.
- `kinds`: the values of each kind for a language are in its profile's `layout.md` § Greenfield layout. `(?P<block>` is regex syntax and stays.
- `<cards dir>`, `<flows dir>`, `<map file>`: `<arch dir>/cards`, `<arch dir>/flows`, `<arch dir>/map.md`, from the docs repo root. The check is clean while none of them exists.
- `size_caps`: empty; a glob with its cap in bytes where the project sets one.
- `rule_sets`: `["store"]` for a project with a store, effects and a functional core, else `[]`. It decides which `*-store.md` rule files `cards-for` prints; the plan command file names those files exactly when the key names `store`.
- `exemptions`, `profiles`, `gates`: empty lists until used. `gates` takes the project's own commands, in order, with the tool that holds the import rules the kinds table cannot express, where there is one (`rules/structure.md` § 6).

## map.md, flow.md
- `watch:` gets real globs when the doc is written; `checked:` keeps its placeholder until the first stamp (`../snapshot/refresh.md`).
