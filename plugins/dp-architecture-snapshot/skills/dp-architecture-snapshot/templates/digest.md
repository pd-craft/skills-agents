# <project name> architecture digest

<!-- fill: the project's modules and their import direction, one line; delete this line -->
<modules, one line>

| Kind | Dir | Boundary | May import |
|---|---|---|---|
| Domain | `domain/<name>/` | none | `domain` |
| Service API | `services/<name>/api/` | public | `domain`, service API |
| Service impl | `services/<name>/impl/` | behind the API | `domain`, service API |
| App | `app/` | root | anything |

<!-- fill: one row per kind of the config, same names, dirs and imports, changed in the same step as the config; delete this line -->
<where work on a block starts, one line>. Map: `<map file>`.
