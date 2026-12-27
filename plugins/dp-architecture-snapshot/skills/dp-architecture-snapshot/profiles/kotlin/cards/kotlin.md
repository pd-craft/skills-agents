---
paths:
  - "**/*.kt"
---
# Card: Kotlin (`**/*.kt`)
How to write the code rules of `conventions.md` § 5 and § 6 in Kotlin. A bracket names the gate that reports a break of the line by itself; review checks every line. A plain ban is stated with the setting that holds it (`presets/`, `language.json`), not here.

**Data and absence**
- Data is a `data class`, `value class` or sealed type with only `val`s; a change is a `copy()`. [linter]
- A `List` can be a view of a `MutableList`: hand over `toList()`, and expose `List` or `StateFlow`, never the `Mutable…` type. [text gate]
- Absence is a case of a sealed interface (`Selection.None`), never `T?`. [text gate]
- A lookup that returns null (`firstOrNull()`, `map[key]`) becomes a case in the same expression, `?: Selection.None`; never `!!`. [linter]
- An expected failure is a case of a sealed result. No `runCatching`: it also swallows coroutine cancellation. [linter]

**Functional core and flow**
- Pure code takes values (`now: Instant`, `roll: Int`): no `Clock`, `Random`, `Flow`, `Context`, logger or own service as a parameter or property; a class with effects takes those in its constructor. [structure check]
- A lambda that reads the outside (`now: () -> Instant`, `text: (Key) -> String`) is a service too. Pure code returns the text key and its arguments; rendering resolves them.
- The transition is a top-level `fun reduce(state: State, event: Event): State` over a sealed `Event`. `MutableStateFlow.update { }` may run its lambda twice: call only `reduce` in it.
- A class that starts coroutines takes its dispatcher and its `CoroutineScope` as parameters; the wiring cancels the scope. [linter]

**Boundary and tests**
- An implementation is `internal`.
- A test replaces only an API or a port at an end, by a plain class `Fake<Api>` or the project's one mocking library (`mockk<Player>()`); never a pure function, an `internal` type or a class in the middle. `mockkStatic`, `mockkObject`, `mockkConstructor` and Mockito's `mockStatic` and `mockConstruction` reach any code: the same limit holds for them.
- A port's contract tests are an abstract class with `abstract fun create()`, and one subclass each for the fake and the real implementation; coroutines run in `runTest`. [structure check: only that the files exist]

**Across blocks**
- Where the project has a UI, user-visible text comes from a resource lookup such as `stringResource(…)`, also in content descriptions, notifications and messages made from an exception. [text gate]
- An implementation constant is a `private const val` at the top of its user's file; a tunable is in the central config place. [linter]
- The wiring picks the real implementation or a `Disabled…` object; a block holds no `if (enabled)`.
- A measure point is a wrapper by delegation, `class Traced(inner: Player) : Player by inner`, added in the wiring only when tracing is on.
