---
paths:
  - "**/*.h"
  - "**/*.hpp"
  - "**/*.c"
  - "**/*.cpp"
---
# Card: C++ (`**/*.{h,hpp,c,cpp}`)
The C++ form of `conventions.md` § 5 and § 6.

**Data and absence**
- Data is a `struct` of values without setters. Its members are not `const` or references, which would remove assignment. Gate: linter rule, clang-tidy `cppcoreguidelines-avoid-const-or-ref-data-members`
- The objects are `const` instead, locals too. Gate: linter rule, clang-tidy `misc-const-correctness`
- Absence is `std::optional`, a choice is a `std::variant` of named structs, a failure is `std::expected` (C++23) or the project's result type; never a null pointer, `-1`, or `bool` with an out-parameter. Gate: text gate: `nullptr` or `NULL` in API and pure files
- `*value` on an empty `std::optional` is undefined behaviour: test it first. Gate: linter rule, clang-tidy `bugprone-unchecked-optional-access`
- A required argument is a reference, a stored one `gsl::not_null<T*>`; a pointer from a C API is checked where it enters. Gate: text gate: a raw pointer in an API signature
- Nothing owns through a raw pointer: use a value or `std::unique_ptr`. Gate: linter rule, clang-tidy `cppcoreguidelines-owning-memory`
- A result type is declared `[[nodiscard]]`; a function that returns `std::optional` carries the attribute itself. Gate: compiler setting `-Werror=unused-result` (clang needs `-Werror=unused-value` for the type)
- A `switch` over an enum names every case, also beside a `default`. Gate: compiler setting `-Werror=switch-enum`
- `std::visit` gets one overload per case; a generic `auto` overload swallows a new case. Gate: none

**Functional core and flow**
- No mutable global. Gate: linter rule, clang-tidy `cppcoreguidelines-avoid-non-const-global-variables`
- No singleton and no mutable `static` inside a function, which that linter rule misses. Gate: text gate: an indented `static` variable without `const` or `constexpr`
- A pure function takes time and random values as arguments. A pure kind may not include `<chrono>`: a duration is an own type or an integer with its unit in the name. Gate: structure check: pure kind
- Pure code takes no service: no port (`Clock&`) or logger as a parameter or member. Gate: structure check: import direction, pure kind
- A `std::function` or template callback that reads the outside is a service too: call it at the end and pass its result. Gate: none
- The transition is `State reduce(State state, const Event& event)` with a variant `Event`; move the old state in to save a copy. Gate: none
- Views and effects get `const State&` and never cast it away. Gate: linter rule, clang-tidy `cppcoreguidelines-pro-type-const-cast`
- Hot-path functions, which the project lists with their bans (allocation, lock, log, throw), are `noexcept` and `[[clang::nonblocking]]`. Gate: compiler setting `-Werror=function-effects`, with `-Werror=perf-constraint-implies-noexcept` for the `noexcept` (clang 20 or later)

**Boundary**
- An abstract class exists only as a port's API; elsewhere call the function or type directly. Gate: text gate: `virtual` outside API files
- An expected failure never leaves an API as an exception. Gate: none
- A test replaces only an API or a port at an end, by a plain class that implements it in memory or a mock of it from the project's one mocking library (`MOCK_METHOD`); never a pure function or a type of `impl/`. Gate: none
- A second definition at link time, `-Wl,--wrap` and a macro that renames a call reach any code: only on an API or on the C functions behind a port at an end. Gate: none
- A port's contract tests are one suite parameterised by a factory, run for the fake and the real implementation. Gate: boundary test

**Across blocks**
- Text for the user leaves C++ as an enum or struct case that the UI maps to a key. Gate: none
- A constant is `constexpr` in the unnamed namespace of its user's `.cpp`. Gate: linter rule, clang-tidy `cppcoreguidelines-avoid-magic-numbers`
- The wiring picks the implementation of a switched feature; `#if` hides code from the compiler and the language server. Gate: text gate: `#if` on a macro named with `FEATURE`, `ENABLE`, `DISABLE`, `USE` or `WITH`
- A measure point is a scope object in the API function, an empty type when tracing is off. Gate: none
