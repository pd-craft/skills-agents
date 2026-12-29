# Templates of a project's architecture snapshot

Skeletons that a project's snapshot starts from. What each file holds is `../SKILL.md` § 2; the generic rules are the rule files of `../SKILL.md` § 8, never copied. A `<…>` is filled in, except `<name>` in the digest's Dir column and `(?P<block>` in the config, which stay; a `<!-- fill: … -->` line is deleted when filled.

| Template | Becomes (project file) | Filled by |
|---|---|---|
| `arch-check.json` | the check config (the header of `../scripts/arch-check.py` lists its keys) | the init command; then the owner, for the kinds |
| `digest.md` | the digest, always loaded | init; the owner keeps its rows equal to the config's kinds |
| `map.md` | the map (the project names the file) | init, with what is decided; then the owner, with the planner |
| `flow.md` | one flow doc per end-to-end path | the owner, with the flow's implementer |
| `card.md` | one rule card per block or language | init, for a decided contract or trap; then the block's implementer; the owner reviews |
| `review.md` | the project's part of the architecture review, `review.md` beside the check config; optional | the owner, before the first review |
| `claude-md-lines.md` | lines of the project's always-loaded agent instructions | init, with the owner's yes |
| `gate-lines.md` | a git `pre-commit` hook body and a CI step | init, with the owner's yes |

Until a map or flow doc is stamped for the first time, its `checked:` placeholder makes `stale` and `gate` report a git error; `stamp` needs a commit in the code repo: commit, then run `stamp`.

## Placeholders in arch-check.json

- `repos`: `.` when the config sits in the repo root; otherwise the path from the config's dir to that root. A one-repo project has both aliases at the same root.
- `<language>`: the language's name. It is the key of its `languages` entry, the `language` of each kind, and the name of its profile (`profiles/<language>/`), which goes into `profiles` once used.
- `languages.<language>`: replace the whole object with the content of the profile's `language.json`. Without a profile, the minimum is `<extension with its dot>` (the language's file extensions, a list) and `<resolver>` (`package`, `include`, `path` or `module`: `../reference.md` § Languages and profiles); the other keys are in the script's header.
- A profile's `language.json` has its own placeholders (kotlin `<root package>`; cpp `<source root>`, `<own top dirs>`; typescript `<alias prefix>`, `<alias dir>`; python `<source root>`), filled as the profile's `layout.md` § Block and API says.
- `<cards dir>`, `<flows dir>`, `<map file>`, `<digest file>`: paths relative to the docs repo root; they feed `cards.card_globs`, `cards.watched_globs` and `cards.size_caps`.
- `size_caps`: the digest's cap in bytes (1024); keep it.
- `<known-findings file>`: the known list, a path relative to the config. Create it holding `[]` before the first run, or replace the quoted placeholder with `null` when the project keeps no known list.
- `exemptions`, `profiles`, `gates`: empty lists until used. `gates` takes the project's own commands, in order.
