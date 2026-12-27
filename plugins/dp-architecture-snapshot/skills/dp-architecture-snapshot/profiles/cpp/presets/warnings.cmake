# Profile cpp: the compiler settings of the rule card and of layout.md, for clang and gcc.
# Status: run on clang++ 23.1.7 and 21.0.0 and on g++ 14.2.0, through CMake 3.31.6.
# Adopt: `include(cmake/warnings.cmake)` after `project()`, then `target_link_libraries(<target> PRIVATE rule_warnings)`
# for each own target (never for third-party code), and `hidden_symbols` too for what goes into a shared library.
# Every setting below names the rule it holds ("card": cards/cpp.md).
add_library(rule_warnings INTERFACE)
target_compile_options(rule_warnings INTERFACE
    -Werror=unused-result  # Card, Data and absence: a [[nodiscard]] result is not dropped.
    -Werror=switch-enum    # Card, Data and absence: a switch over an enum names every case, also beside a `default`.
)
if(CMAKE_CXX_COMPILER_ID MATCHES "Clang")  # AppleClang too
    target_compile_options(rule_warnings INTERFACE
        -Werror=unused-value  # Card, Data and absence: the same for a type marked [[nodiscard]]; gcc has it in unused-result.
    )
endif()
# Only clang 20 or later knows these two. With another compiler the hot-path rule has no gate; build with clang in CI.
if(CMAKE_CXX_COMPILER_ID STREQUAL "Clang" AND CMAKE_CXX_COMPILER_VERSION VERSION_GREATER_EQUAL 20)
    target_compile_options(rule_warnings INTERFACE
        -Werror=function-effects                  # Card, Functional core: a [[clang::nonblocking]] function never blocks.
        -Werror=perf-constraint-implies-noexcept  # Card, Functional core: such a function is `noexcept` too.
    )
endif()

add_library(hidden_symbols INTERFACE)
target_compile_options(hidden_symbols INTERFACE
    -fvisibility=hidden  # Layout, Block and API: only what the export macro marks leaves a shared library.
)
