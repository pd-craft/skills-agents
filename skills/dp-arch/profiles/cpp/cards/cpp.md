---
paths:
  - "**/*.h"
  - "**/*.hpp"
  - "**/*.c"
  - "**/*.cpp"
include: [rules/design.md, rules/code.md]
---
# Card: C++ (`**/*.{h,hpp,c,cpp}`)
The C++ form of the rules in `design.md` and `code.md`, read with this card (`include:` above), and of `design-store.md` in a project with the rule set `store`; a line here adds only what the language adds. Groups, brackets and what review checks: as there.

**Data and absence** (code conventions)
- Data is a `struct` of values without setters. Its members are not `const` or references, which would remove assignment; the objects are `const` instead, locals too. [linter]
- Absence is `std::optional`, a choice is a `std::variant` of named structs, a failure is `std::expected` (C++23) or the project's result type; never a null pointer, `-1`, or `bool` with an out-parameter. [lint]
- A required argument is a reference, a stored one `gsl::not_null<T*>`; a pointer from a C API is checked where it enters. [lint]
- Nothing owns through a raw pointer: use a value or `std::unique_ptr`. [linter]
- `std::visit` gets one overload per case; a generic `auto` overload swallows a new case.
- An expected failure never leaves an API as an exception.

**Functional core and flow** (design)
- A pure function takes time and random values as arguments. A pure kind may not include `<chrono>`: a duration is an own type or an integer with its unit in the name. [structure check]
- Pure code takes no port (`Clock&`) or logger as a parameter or member; a service is never a global or a function-local `static`. [structure check]
- A `std::function` or template callback that reads the outside is a service too: call it at the end and pass its result.
- The transition is `State reduce(State state, const Event& event)` with a variant `Event`; move the old state in to save a copy. Views and effects get `const State&`.
- Hot-path functions, which the project lists with their bans (allocation, lock, log, throw), are `noexcept` and `[[clang::nonblocking]]`. [compiler]

**Boundary and tests** (design)
- An abstract class exists only in a block's API; elsewhere call the function or type directly. [text gate]
- The class that implements an API sits in the unnamed namespace of its `.cpp`; the block's header declares `std::unique_ptr<Player> make_player(…)`. [compiler]
- A fake is a plain class that implements the API in memory, a mock uses `MOCK_METHOD`. A second definition at link time, `-Wl,--wrap` and a macro that renames a call reach any code: rule 4 holds for them too.
- The contract tests of a shared fake (rule 4) are one suite parameterised by a factory, run for the fake and the real implementation.

**Text and constants** (code conventions)
- Text for the user leaves C++ as an enum or struct case that the UI maps to a key.
- An implementation constant is `constexpr` in the unnamed namespace of its user's `.cpp`. [linter]

**Across blocks** (design)
- A feature switch is never an `#if` on a feature macro, which hides code from the compiler and the language server. [text gate]
- A measure point is a scope object in the API function, an empty type when tracing is off.
