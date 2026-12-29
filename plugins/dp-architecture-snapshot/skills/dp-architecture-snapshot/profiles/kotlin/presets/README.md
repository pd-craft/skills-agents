# Kotlin presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `detekt.yml` | `config/detekt/detekt.yml`, named in `detekt { config.setFrom(…) }` | `baseline` set in `detekt { }`, then `./gradlew detektBaselineMain detektBaselineTest` (Android, multiplatform: `detektBaseline<Variant or compilation>`): findings in that file no longer fail | run on detekt 2.0.0-alpha.8, each rule on a violating sample; rules and options also in the docs of 1.23.8 |
| `compiler.gradle.kts` | the block goes into each module's `build.gradle.kts` | the compiler has no baseline: start with `explicitApiWarning()` and without `allWarningsAsErrors`, fix, then switch to the lines as shipped | run on the Kotlin compiler and Gradle plugin 2.5.0 |

## Rules held elsewhere
A rule that no compiler setting and no linter rule holds is not in these files: the text gates and lint patterns are in `language.json` and `layout.md`, and what no gate holds is a line without a bracket in `code-rules.md`, `architecture-code-rules.md`, `code-conventions.md` or `cards/kotlin.md`.
