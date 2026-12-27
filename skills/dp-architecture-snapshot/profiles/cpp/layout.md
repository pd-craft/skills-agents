# C++: layout, config place, traps, language server

Read at set-up and when planning. Rules for writing the code: `cards/cpp.md`.

## Block and API
- A block is a dir. Its API is the headers in `api/`; its implementation is all of `impl/`, headers included.
- `api/` holds value types and, for a port, one abstract class with a virtual destructor. `impl/` holds the class that implements it and a factory function, which only the wiring includes.
- Private members of a class in an API header expose their types and includes: use the abstract class, or hold a `std::unique_ptr` to a type defined in the `.cpp`.
- All blocks share one include root, `src`, and every include is written from it: `#include "services/player/api/player.h"`. The dir in the path is what the resolver `include` and `globs` read. `include_roots` is `["src", "tests"]`, and `<own top dirs>` in `forbidden_patterns` becomes `app|domain|services`.
- A shared library also hides its symbols: compiler setting `-fvisibility=hidden`, with an export macro on the API only.

## Greenfield layout
```
src/
  app/wiring.cpp                       composition root
  app/config/tunables.h                central config place
  domain/<topic>/<type>.h, <type>.cpp  pure logic
  services/<name>/api/<name>.h         abstract class and its types
  services/<name>/impl/default_<name>.h, default_<name>.cpp
tests/
  domain/<topic>/<type>_test.cpp
  services/<name>/api/fake/fake_<name>.h
  services/<name>/api/<name>_contract.h        the suite, given a factory
  services/<name>/api/fake_<name>_test.cpp     the contract on the fake
  services/<name>/impl/default_<name>_test.cpp the contract on the real one
```
- A C interface for another language is its own API dir with a C header; its `impl/` turns null pointers and codes into the types of the blocks behind it. Its header needs raw pointers: give it an exemption with `allow_patterns` and that reason.

Values for the kinds of `templates/arch-check.json`; `app` is a fourth kind, for the composition root:
```json
[
  {"name": "domain", "globs": ["{src,tests}/domain/**"],
   "block_regex": "^(?:src|tests)/(?P<block>domain/[^/]+)/",
   "required_globs": ["tests/{block}/**/*_test.cpp"]},
  {"name": "service_api", "globs": ["{src,tests}/services/*/api/**"],
   "block_regex": "^(?:src|tests)/(?P<block>services/[^/]+)/api/",
   "required_globs": ["tests/{block}/api/fake/*.h", "tests/{block}/api/*_contract.h"]},
  {"name": "service_impl", "globs": ["{src,tests}/services/*/impl/**"],
   "block_regex": "^(?:src|tests)/(?P<block>services/[^/]+)/impl/",
   "required_globs": ["tests/{block}/impl/*_test.cpp"]},
  {"name": "app", "repo": "code", "language": "cpp", "globs": ["{src,tests}/app/**"],
   "can_wire_impl": true, "may_import_kinds": ["*"]}
]
```
- Fakes lie in the API kind, so its text rules would hit them: add the exemption `{"glob": "tests/**", "reason": "test code", "allow_patterns": true}`.
- Add the headers of the project's own IO libraries to `impure_imports`.
- Every kind gets `"forbidden_imports": ["^[<\"](?:gmock|fakeit|trompeloeil)"]`, the gate of "no mocking library" on the card; add any other mocking library the project could reach.

## Patterns a project adds per kind
The language entry reaches only pure, API or all kinds. Each kind without `is_api` gets this as its `forbidden_patterns`:
```json
[
  {"pattern": "^\\s*virtual\\s",
   "message": "a virtual function outside an API: call the type or function directly, or make it a port in api/"}
]
```

## Central config place
`app/config/tunables.h` is the only file that holds tunables. No other kind may include `app`, so a block gets its values only through its config type (the sketch needs C++20).
```cpp
struct PlayerConfig { int retry_limit; int timeout_ms; };             // services/player/api/player.h
inline constexpr PlayerConfig kPlayer{.retry_limit = 3, .timeout_ms = 5000};   // app/config/tunables.h
auto player = make_default_player(kPlayer, clock);                    // app/wiring.cpp
```

## Traps of the structure check
| It misses or misreads | Do |
|---|---|
| A type that arrives through another header (transitive include) | Linter rule, clang-tidy `misc-include-cleaner`: each file includes what it uses |
| An own header in angle brackets counts as external and is not checked | Own headers in quotes. Text gate: `#include <` followed by an own top dir |
| `#include"x.h"`, `#  include "x.h"` and `#include MACRO` are not seen | Text gate: an `include` line that is not `#include`, one space, then a quote or bracket |
| A forward declaration or `extern` names another block without an include | Include the API header. Forward-declare only types of the same block; no gate |
| Code in a header compiles into every user, and so do its includes | Bodies in the `.cpp`; in a header only templates, `constexpr` and one-liners |
| A macro acts in files that never name its block | No macro in an API; use `constexpr`, a template or an inline function |
| `#if` branches are all read, whatever the build | Platform code in its own `impl/` file, chosen by the build |
| `.cc`, `.cxx`, `.hh`, `.ipp` files are not listed, and C++20 `import` is not read | Use the extensions of `language.json` or add the others there; no modules |

## Language server
- `clangd`; compile database, set-up as a Claude Code plugin, start check and blind spots: skill `dp-clangd-lsp`.
- Install: unpack an LLVM release archive (`github.com/llvm/llvm-project/releases`) under a user dir, then `ln -s <dir>/bin/clangd ~/.local/bin/clangd`. Never with root rights. The same archive holds `clang-tidy`, so linter and server agree on the version.
- Proof: `clangd --check=<source file>` exits 0 (it finds the flags and parses the file), and the start check of `dp-clangd-lsp` passes (it answers across files).
