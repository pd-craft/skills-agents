# Kotlin presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `detekt.yml` | `config/detekt/detekt.yml`, named in `detekt { config.setFrom(…) }` | `baseline` set in `detekt { }`, then `./gradlew detektBaselineMain detektBaselineTest` (Android, multiplatform: `detektBaseline<Variant or compilation>`): findings in that file no longer fail | run on detekt 2.0.0-alpha.8, each rule on a violating sample; rules and options also in the docs of 1.23.8 |
| `compiler.gradle.kts` | the block goes into each module's `build.gradle.kts` | the compiler has no baseline: start with `explicitApiWarning()` and without `allWarningsAsErrors`, fix, then switch to the lines as shipped | run on the Kotlin compiler and Gradle plugin 2.5.0 |

Two settings hold a rule that the card does not name: `CastNullableToNonNullableType` in `detekt.yml` (`conventions.md` § 5.3), and `allWarningsAsErrors` in `compiler.gradle.kts` (null misuse of an annotated Java value is an error).

## Card rules held elsewhere
Each line of `cards/kotlin.md` names its gate; those not in these files:
- Structure check (`language.json`, project config): pure code takes values; no mocking library.
- Text gate (`forbidden_patterns`): no `Mutable…` type in an API; no `T?`; user-visible text from resources.
- Boundary test: a port's contract tests.
- None, held by review: nullable only for UI slots; pure `reduce`; the wiring picks the implementation; tracing by delegation; `CancellationException` rethrown before a catch of `IllegalStateException` (detekt sees only the types that are too generic).
