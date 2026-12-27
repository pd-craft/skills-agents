# C++ presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `clang-tidy.yml` | `.clang-tidy` in the dir above all sources; run by CMake with `-DCMAKE_CXX_CLANG_TIDY=clang-tidy` | clang-tidy has no baseline: check changed lines only, `git diff -U0 <base> \| clang-tidy-diff.py -p1 -path <build dir>` (in `share/clang/` of the LLVM archive), until the whole tree is clean | run on clang-tidy 23.1.7 and 21.0.0, each check on a violating sample |
| `warnings.cmake` | `cmake/warnings.cmake`, included after `project()` | the compiler has no baseline: link `rule_warnings` to one target after the other | run on clang++ 23.1.7 and 21.0.0 and g++ 14.2.0 |

## Card rules held elsewhere
Each line of `cards/cpp.md` names its gate; those not in these files:
- Structure check (`language.json`, project config): time and random values as arguments; no mocking library.
- Text gate (`forbidden_patterns`): no null pointer for absence; no raw pointer in an API; no mutable `static` in a function; `virtual` only in an API; no `#if` on a feature.
- Boundary test: a port's contract tests.
- None, held by review: one `std::visit` overload per case; `reduce`; no exception leaves an API; text leaves as a case; the trace scope object.
- With gcc or a clang before 20 the hot-path rule has no gate either.
