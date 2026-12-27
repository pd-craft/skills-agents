# Kotlin: layout, config place, traps, language server

Read at set-up and before editing the check config. Patterns for writing the code: `cards/kotlin.md`.

## Block and API
- A block is a package below `<root package>`; its path is its dir (`services.player` is `services/player/`). The API is the sub-package `api`, the implementation the sub-package `impl`.
- `api` holds the interface and the immutable types in its signatures. `impl` holds the implementation: its class is `private` in its file, behind a public factory function; its other files are `internal` (`conventions.md` § 1 rule 14).
- `internal` ends at the Gradle module, not at the block. With several blocks in one module only the structure check separates them; the composition root must then be in the same module, or `impl` offers a public factory function.
- Kinds come from the path of a file (`globs`, `block_regex`), imports are resolved by package (resolver `package`). Both agree only while package and dir match: linter rule, detekt `InvalidPackageDeclaration`.
- `<root path>` below is `<root package>` with `/` for `.`.

## Greenfield layout
```
src/main/kotlin/<root path>/
  app/Wiring.kt                        composition root
  app/config/Tunables.kt               central config place
  domain/<topic>/<Type>.kt             pure logic
  services/<name>/api/<Name>.kt        interface and its types
  services/<name>/impl/Default<Name>.kt
  state/<name>/, effects/<name>/       as services/<name>/
src/test/kotlin/<root path>/           only what `code-rules.md` rule 4 asks for
  domain/<topic>/<Type>Test.kt
  services/<name>/api/fake/Fake<Name>.kt
  services/<name>/api/<Name>ContractTest.kt    abstract
  services/<name>/api/Fake<Name>Test.kt        the contract on the fake
  services/<name>/impl/Default<Name>Test.kt    the real one, through its API
```
- Multiplatform: the same tree under `src/commonMain/kotlin` and `src/commonTest/kotlin`; a platform's implementation goes to `services/<name>/impl/` of its source set (`src/androidMain/kotlin`, …).
- Several Gradle modules: the same tree in each. A fake that another module's tests need goes to `src/testFixtures/kotlin` (Gradle plugin `java-test-fixtures`) or to a test-support module.

Values for the kinds of `templates/arch-check.json` (`state_*` and `effect_*`: as `service_*`, with the dir `state` or `effects`; `state_api` is `pure` and holds the state type, the events and the transition), and `app` for the composition root:
```json
[
  {"name": "domain", "globs": ["**/src/*/kotlin/<root path>/domain/**"],
   "block_regex": "/<root path>/(?P<block>domain/[^/]+)/"},
  {"name": "service_api", "globs": ["**/src/*/kotlin/<root path>/services/*/api/**"],
   "block_regex": "/<root path>/(?P<block>services/[^/]+)/api/"},
  {"name": "service_impl", "globs": ["**/src/*/kotlin/<root path>/services/*/impl/**"],
   "block_regex": "/<root path>/(?P<block>services/[^/]+)/impl/"},
  {"name": "app", "repo": "code", "language": "kotlin", "globs": ["**/src/*/kotlin/<root path>/app/**"],
   "can_wire_impl": true, "may_import_kinds": ["*"]}
]
```
- A fake or a mock set-up lives in `api/fake/` of the API it replaces, so the API kind's text rules would hit it: add the exemption `{"glob": "**/src/*{test,Test}*/**", "reason": "test code", "allow_patterns": true}`.
- Add the project's own IO libraries (HTTP client, database, a logger other than SLF4J) to `impure_imports`.
- A store shows its state as a `StateFlow` in its state implementation. `kotlinx.coroutines` is an impure import, so a state API file that must show one takes `{"glob": "<that file>", "reason": "…", "allow_impure": true}`: `allow_impure` is a flag for the glob's files, not an import pattern.

## Patterns a project adds per kind
The language entry reaches only pure, API or all kinds. Each kind that renders (screens, components, notifications) gets this as its `forbidden_patterns`:
```json
[
  {"pattern": "(?:(?<!\\.)\\b(?:Text|BasicText)\\(\\s*|\\b(?:text|title|placeholder|contentDescription|stateDescription|onClickLabel)\\s*=\\s*)\"(?:\\$\\w+\\b|\\$\\{[^}]*\\}|[^\"$\\w]|[\\d_])*[^\\W\\d_]",
   "message": "a text literal shown to the user: take it from a string resource", "lint": true}
]
```

## Central config place
No other kind may import `app`, so a block gets its tunables only through its config type.
```kotlin
data class PlayerConfig(val retryLimit: Int, val timeout: Duration)        // services/player/api
object Tunables { val player = PlayerConfig(retryLimit = 3, timeout = 5.seconds) }   // app/config
val player: Player = defaultPlayer(Tunables.player, clock)                 // app/Wiring.kt
```

## Traps of the structure check
| It misses or misreads | Do |
|---|---|
| Code of the same package needs no import | One package per dir; never put `api` and `impl` code in one package |
| A fully qualified name in the code (`<root package>.services.player.impl.X()`) is no import | Text gate: `<root package>.` on a line that is not a `package` or `import` line |
| A wildcard import counts for its package, so block rules hold, but `java.util.*` does not match the impure `java.util.Random` | Linter rule, detekt `WildcardImport`, with its default exception for `java.util.*` emptied |
| An import split before a dot (`import a.b`, next line `.c`) compiles, but only its first line is read | One line per import; no gate |
| A `typealias` hides the block it points to: users import only the alias | Text gate: no `typealias` in API files |
| `expect` and `actual` share one package, so an `expect` in `api` puts platform code into the API kind | Interface in `api`, platform class in `impl`, chosen in the wiring; `expect` only inside `impl` or for the wiring |
| Generated code under `build/` is excluded, so an import of it resolves to nothing | List its package in `virtual_packages` |
| A clock, sleep or print call needs no impure import: `System.currentTimeMillis()`, `Thread.sleep()`, `println()`, `kotlin.time.Clock.System.now()` written in full | Linter rule, detekt `ForbiddenMethodCall` (preset) |
| `Instant.now()` and `LocalDate.now()` need only the import of a value type, which a pure kind may have | No gate: review |

## Language server
- JetBrains `kotlin-lsp`; set-up as a Claude Code plugin, start check and blind spots: skill `dp-kotlin-lsp`.
- Install: unpack the standalone archive of the newest release (`github.com/Kotlin/kotlin-lsp/releases`) under a user dir, `chmod +x <dir>/bin/intellij-server`, then `ln -s <dir>/bin/intellij-server ~/.local/bin/kotlin-lsp`. Never with root rights.
- Proof: `kotlin-lsp --version` prints a version (installed), and the start check of `dp-kotlin-lsp` passes (it answers for this project).
