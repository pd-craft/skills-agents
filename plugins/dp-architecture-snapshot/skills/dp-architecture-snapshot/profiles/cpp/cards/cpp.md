---
paths:
  - "**/*.h"
  - "**/*.hpp"
  - "**/*.c"
  - "**/*.cpp"
---
# Card: C++ (`**/*.{h,hpp,c,cpp}`)
How to write the code rules of `conventions.md` § 5 and § 6 in C++. A bracket names the gate that reports a break of the line by itself; review checks every line. A plain ban is stated with the setting that holds it (`presets/`, `language.json`), not here.

**Data and absence**
- Data is a `struct` of values without setters. Its members are not `const` or references, which would remove assignment; the objects are `const` instead, locals too. [linter]
- Absence is `std::optional`, a choice is a `std::variant` of named structs, a failure is `std::expected` (C++23) or the project's result type; never a null pointer, `-1`, or `bool` with an out-parameter. [text gate]
- A required argument is a reference, a stored one `gsl::not_null<T*>`; a pointer from a C API is checked where it enters. [text gate]
- Nothing owns through a raw pointer: use a value or `std::unique_ptr`. [linter]
- `std::visit` gets one overload per case; a generic `auto` overload swallows a new case.

**Functional core and flow**
- A pure function takes time and random values as arguments. A pure kind may not include `<chrono>`: a duration is an own type or an integer with its unit in the name. [structure check]
- Pure code takes no service: no port (`Clock&`) or logger as a parameter or member. [structure check]
- A `std::function` or template callback that reads the outside is a service too: call it at the end and pass its result.
- The transition is `State reduce(State state, const Event& event)` with a variant `Event`; move the old state in to save a copy. Views and effects get `const State&`.
- Hot-path functions, which the project lists with their bans (allocation, lock, log, throw), are `noexcept` and `[[clang::nonblocking]]`. [compiler]

**Boundary and tests**
- An abstract class exists only as a port's API; elsewhere call the function or type directly. [text gate]
- An expected failure never leaves an API as an exception.
- A test replaces only an API or a port at an end, by a plain class that implements it in memory or a mock of it from the project's one mocking library (`MOCK_METHOD`); never a pure function or a type of `impl/`. A second definition at link time, `-Wl,--wrap` and a macro that renames a call reach any code: the same limit holds for them.
- A port's contract tests are one suite parameterised by a factory, run for the fake and the real implementation. [structure check: only that the files exist]

**Across blocks**
- Text for the user leaves C++ as an enum or struct case that the UI maps to a key.
- An implementation constant is `constexpr` in the unnamed namespace of its user's `.cpp`; a tunable is in the central config place. [linter]
- The wiring picks the implementation of a switched feature, never an `#if` on a feature macro, which hides code from the compiler and the language server. [text gate]
- A measure point is a scope object in the API function, an empty type when tracing is off.
