# C++: layout, config place, traps, language server

Read at set-up and before editing the check config. Patterns for writing the code: `cards/cpp.md`.

## Block and API
- A block is a dir. Its API is the headers in `api/`; its implementation is all of `impl/`, headers included.
- `api/` holds value types and, for a block with state or side effects, one abstract class with a virtual destructor. `impl/` holds the class that implements it, private to its `.cpp`, and a factory function, which only the wiring includes.
- Private members of a class in an API header expose their types and includes: use the abstract class, or hold a `std::unique_ptr` to a type defined in the `.cpp`.
- All blocks share one include root, `src`, and every include is written from it: `#include "services/player/api/player.h"`. The dir in the path is what the resolver `include` and `globs` read. `include_roots` is `["src", "tests"]`, and `<own top dirs>` in `forbidden_patterns` becomes `app|domain|effects|services|state`, with `ui`, `http`, `cli`, `consumers` where the project has them.
- A shared library also hides its symbols: compiler setting `-fvisibility=hidden`, with an export macro on the API only.

## Greenfield layout
```
src/
  app/wiring.cpp                       composition root
  app/config/tunables.h                central config place
  domain/<topic>/<type>.h, <type>.cpp  pure logic
  services/<name>/api/<name>.h         abstract class and its types
  services/<name>/impl/default_<name>.h, default_<name>.cpp
  state/<name>/, effects/<name>/       as services/<name>/
  ui/<topic>/<name>.h, <name>.cpp      rendering
  http/, cli/, consumers/              entries: HTTP routes, commands, message handlers
include/<library>.h                    only in a library: what its users include
tests/                                 only what `design.md` rule 4 asks for
  domain/<topic>/<type>_test.cpp
  services/<name>/api/fake/fake_<name>.h
  services/<name>/api/<name>_contract.h        the suite, given a factory
  services/<name>/api/fake_<name>_test.cpp     the contract on the fake
  services/<name>/impl/default_<name>_test.cpp the real one, through its API
```
- A C interface for another language is its own API dir with a C header; its `impl/` turns null pointers and codes into the types of the blocks behind it. Its header needs raw pointers: give it an exemption with `allow_patterns` and that reason.

Values for the kinds of `templates/arch-check.json` (`state_*` and `effect_*`: as `service_*`, with the dir `state` or `effects`), and `ui` for rendering, `entry` for what takes a request from outside, `public` for the header of a library, `app` for the composition root:
```json
[
  {"name": "domain", "globs": ["{src,tests}/domain/**"],
   "block_regex": "^(?:src|tests)/(?P<block>domain/[^/]+)/"},
  {"name": "service_api", "globs": ["{src,tests}/services/*/api/**"],
   "block_regex": "^(?:src|tests)/(?P<block>services/[^/]+)/api/"},
  {"name": "service_impl", "globs": ["{src,tests}/services/*/impl/**"],
   "block_regex": "^(?:src|tests)/(?P<block>services/[^/]+)/impl/"},
  {"name": "ui", "repo": "code", "language": "cpp", "globs": ["{src,tests}/ui/**"],
   "block_regex": "^(?:src|tests)/(?P<block>ui/[^/]+)/", "may_import_kinds": ["ui", "domain", "state_api"]},
  {"name": "entry", "repo": "code", "language": "cpp", "globs": ["{src,tests}/{http,cli,consumers}/**"],
   "block_regex": "^(?:src|tests)/(?P<block>http|cli|consumers)/", "may_import_kinds": ["domain", "state_api", "service_api"]},
  {"name": "public", "repo": "code", "language": "cpp", "globs": ["include/**"],
   "may_import_kinds": ["domain", "state_api", "service_api", "effect_api"]},
  {"name": "app", "repo": "code", "language": "cpp", "globs": ["{src,tests}/app/**"],
   "can_wire_impl": true, "may_import_kinds": ["*"]}
]
```
- `ui` renders; `entry` takes a request from outside, and each of its dirs is one block. Neither imports an implementation: each gets the APIs it uses as parameters, and only `app` builds it.
- `public` declares the function that builds the library and includes the API headers in its signature; `app` includes that header and defines the function. A library adds `include` to `include_roots`.
- A fake or a mock set-up lives in `api/fake/` of the API it replaces, so the API kind's text rules, and for a state API the impure includes, would hit it: add the exemption `{"glob": "tests/**", "reason": "test code", "allow_patterns": true, "allow_impure": true}`.
- Add the headers of the project's own IO libraries and of its logger to `impure_imports`.

## Patterns a project adds per kind
The language entry reaches only pure, API or all kinds. Each kind without `is_api` gets this as its `forbidden_patterns`:
```json
[
  {"pattern": "^\\s*virtual\\s",
   "message": "a virtual function outside an API: call the type or function directly, or make it a port in api/"}
]
```

## Central config place
No other kind may include `app`, so a block gets its tunables only through its config type (the sketch needs C++20).
```cpp
struct PlayerConfig { int retry_limit; int timeout_ms; };             // services/player/api/player.h
inline constexpr PlayerConfig kPlayer{.retry_limit = 3, .timeout_ms = 5000};   // app/config/tunables.h
auto player = make_player(kPlayer, clock);                            // app/wiring.cpp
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
