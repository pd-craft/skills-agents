# C++ presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `clang-tidy.yml` | `.clang-tidy` in the dir above all sources; run by CMake with `-DCMAKE_CXX_CLANG_TIDY=clang-tidy` | clang-tidy has no baseline: check changed lines only, `git diff -U0 <base> \| clang-tidy-diff.py -p1 -path <build dir>` (in `share/clang/` of the LLVM archive), until the whole tree is clean | run on clang-tidy 23.1.7 and 21.0.0, each check on a violating sample |
| `warnings.cmake` | `cmake/warnings.cmake`, included after `project()` | the compiler has no baseline: link `rule_warnings` to one target after the other | run on clang++ 23.1.7 and 21.0.0 and g++ 14.2.0 |

## Rules held elsewhere
A rule that no compiler setting and no linter rule holds is not in these files: the text gates and lint patterns are in `language.json` and `layout.md`, and what no gate holds is a line without a bracket in `code-rules.md`, `architecture-code-rules.md`, `code-conventions.md` or `cards/cpp.md`. With gcc or a clang before 20 the hot-path rule has no gate.
