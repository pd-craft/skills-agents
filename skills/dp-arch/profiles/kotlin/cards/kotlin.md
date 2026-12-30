---
paths:
  - "**/*.kt"
include: [rules/design.md, rules/code.md]
---
# Card: Kotlin (`**/*.kt`)
The Kotlin form of the rules in `design.md` and `code.md`, read with this card (`include:` above), and of `design-store.md` in a project with the rule set `store`; a line here adds only what the language adds. Groups, brackets and what review checks: as there.

**Data and absence** (code conventions)
- Data is a `data class`, `value class` or sealed type with only `val`s; a change is a `copy()`. [linter]
- A `List` can be a view of a `MutableList`: hand over `toList()`, and expose `List` or `StateFlow`, never the `Mutable…` type. [lint]
- Absence is a case of a sealed interface (`Selection.None`), never `T?`. [lint]
- A lookup that returns null (`firstOrNull()`, `map[key]`) becomes a case in the same expression, `?: Selection.None`; never `!!`. [linter]
- An expected failure is a case of a sealed result. No `runCatching`: it also swallows coroutine cancellation. [linter]

**Functional core and flow** (design)
- Pure code takes values (`now: Instant`, `roll: Int`): no `Clock`, `Random`, `Flow`, `Context`, logger or own service as a parameter or property; a class with effects takes those in its constructor, never from an `object`. [structure check]
- A lambda that reads the outside (`now: () -> Instant`, `text: (Key) -> String`) is a service too.
- The transition is a top-level `fun reduce(state: State, event: Event): State` over a sealed `Event`. `MutableStateFlow.update { }` may run its lambda twice: call only `reduce` in it.
- A class that starts coroutines takes its dispatcher and its `CoroutineScope` as parameters; the wiring cancels the scope. [linter]

**Boundary and tests** (design)
- The class that implements an API is `private` in its file, beside `fun defaultPlayer(…): Player = DefaultPlayer(…)`; the block's other files are `internal`. [compiler]
- A fake is a plain class `Fake<Api>`, a mock is `mockk<Player>()`: never of an implementation. `mockkStatic`, `mockkObject`, `mockkConstructor` and Mockito's `mockStatic` and `mockConstruction` reach any code: rule 4 holds for them too.
- The contract tests of a shared fake (rule 4) are an abstract class with `abstract fun create()`, and one subclass each for the fake and the real implementation; coroutines run in `runTest`.

**Text and constants** (code conventions)
- User-visible text is a resource lookup such as `stringResource(…)`, also in content descriptions, notifications and messages made from an exception. [lint]
- An implementation constant is a `private` top-level `val` of its user's file, `const` where its type allows. [linter]

**Across blocks** (design)
- A switched-off feature is a second factory, `fun disabledPlayer(): Player`, that the wiring picks; a block holds no `if (enabled)`.
- A measure point is a wrapper by delegation, `private class Traced(inner: Player) : Player by inner` behind `fun traced(inner: Player): Player`, called in the wiring only when tracing is on.
