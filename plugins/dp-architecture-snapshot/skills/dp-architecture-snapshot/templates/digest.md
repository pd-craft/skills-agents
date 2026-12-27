# <project name> architecture digest

<!-- fill: the project's modules and their import direction, one line; delete this line -->
<modules, one line>

| Kind | Dir | Boundary | May import |
|---|---|---|---|
| Domain | `domain/<name>/` | none | `domain` |
| State API | `state/<name>/api/` | public | `domain` |
| State impl | `state/<name>/impl/` | behind the API | `domain` |
| Service API | `services/<name>/api/` | public | `domain` |
| Service impl | `services/<name>/impl/` | behind the API | `domain`, service API |
| Effect API | `effects/<name>/api/` | public | `domain` |
| Effect impl | `effects/<name>/impl/` | behind the API | `domain`, service API, state API |
| App | `app/` | root | anything |

<!-- fill: one row per kind of the config, with its dirs and imports, changed in the same step as the config; delete this line -->
<where work on a block starts, one line>. Map: `<map file>`.
