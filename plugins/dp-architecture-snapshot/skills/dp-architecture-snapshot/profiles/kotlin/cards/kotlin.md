---
paths:
  - "**/*.kt"
---
# Card: Kotlin (`**/*.kt`)
The Kotlin form of `conventions.md` § 5 and § 6.

**Data and absence**
- Data is a `data class`, `value class` or sealed type with only `val`s; a change is a `copy()`. An array in a `data class` compares by identity: hold a `List`. Gate: linter rule, detekt `DataClassShouldBeImmutable`
- A `List` can be a view of a `MutableList`: hand over `toList()`, and expose `List` or `StateFlow`, never the `Mutable…` type. Gate: text gate: a `Mutable…` type in an API file
- Absence is a case of a sealed interface (`Selection.None`), never `T?`. Gate: text gate: `?` after a type in API and pure files
- A bare `<T>` admits null: write `<T : Any>`. Gate: none
- A lookup that returns null (`firstOrNull()`, `map[key]`) becomes a case in the same expression, `?: Selection.None`; never `!!`. Gate: linter rule, detekt `UnsafeCallOnNullableType`
- The compiler does not check null on a value from Java: write its type out, with `?` where Java may return null, and convert it there. Gate: linter rule, detekt `HasPlatformType`
- No `lateinit`: take the value in the constructor, or make "not yet" a case. Gate: linter rule, detekt `LateinitUsage`
- Only a UI component may take a nullable, for a slot or callback that is optional in the framework too: `icon: (@Composable () -> Unit)? = null`. Gate: none
- `when` over a sealed type or enum has no `else`, so a new case fails to compile. Gate: linter rule, detekt `ElseCaseInsteadOfExhaustiveWhen`

**Failure**
- An expected failure is a case of a sealed result. No `runCatching`: it also swallows coroutine cancellation. Gate: linter rule, detekt `ForbiddenMethodCall`
- The edge catches the narrowest type. Gate: linter rule, detekt `TooGenericExceptionCaught`
- `CancellationException` is an `IllegalStateException`: rethrow it before catching that. Gate: none

**Functional core and flow**
- Pure code takes values (`now: Instant`, `roll: Int`): no `Clock`, `Random`, `Flow`, `Context`, logger or own service as a parameter or property; a class with effects takes those in its constructor. Gate: structure check: pure kind, import direction
- A lambda that reads the outside (`now: () -> Instant`, `text: (Key) -> String`) is a service too. Pure code returns the text key and its arguments; rendering resolves them. Gate: none
- The pure-kind check does not see `kotlin.time.Clock.System.now()` written in full, nor calls that need no import: `System.nanoTime()`, `System.currentTimeMillis()`, `Thread.sleep()`, `println()`. Gate: linter rule, detekt `ForbiddenMethodCall`
- The transition is a top-level `fun reduce(state: State, event: Event): State` over a sealed `Event`. `MutableStateFlow.update { }` may run its lambda twice: call only `reduce` in it. Gate: none
- A class that starts coroutines takes its dispatcher as a parameter. Gate: linter rule, detekt `InjectDispatcher`
- It takes its `CoroutineScope` too, which the wiring cancels; no `GlobalScope`. Gate: linter rule, detekt `GlobalCoroutineUsage`

**Boundary**
- In a module that others depend on, `public` is written out. Gate: compiler setting `explicitApi()` in Gradle, `-Xexplicit-api=strict` elsewhere
- An implementation is `internal`. Gate: none
- A test replaces only an API or a port at an end, by a plain class `Fake<Api>` or the project's one mocking library (`mockk<Player>()`); never a pure function, an `internal` type or a class in the middle. Gate: none
- `mockkStatic`, `mockkObject`, `mockkConstructor` and Mockito's `mockStatic` and `mockConstruction` reach any code: only on an API or a port at an end. Gate: none
- A port's contract tests are an abstract class with `abstract fun create()`, and one subclass each for the fake and the real implementation; coroutines run in `runTest`. Gate: boundary test

**Across blocks**
- User-visible text comes from a resource lookup such as `stringResource(…)`, also in content descriptions, notifications and messages made from an exception. Gate: text gate: a string literal passed as text in rendering files
- A constant is a `private const val` at the top of its user's file. Gate: linter rule, detekt `MagicNumber`
- The wiring picks the real implementation or a `Disabled…` object; a block holds no `if (enabled)`. Gate: none
- A measure point is a wrapper by delegation, `class Traced(inner: Player) : Player by inner`, added in the wiring only when tracing is on. Gate: none
