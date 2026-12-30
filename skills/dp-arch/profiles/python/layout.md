# Python: layout, config place, traps, language server

Read at set-up and before editing the check config. Patterns for writing the code: `cards/python.md`.

## Block and API
- A block is a package, a dir with an `__init__.py`. Its API is the sub-package `api`, whose `__init__.py` lists each exported name in `__all__`; its implementation is the sub-package `impl`.
- `api` holds the interface (a `typing.Protocol`) and the frozen types in its signatures. `impl` holds the class and one factory, `create_player(config, …) -> Player`, which only the wiring imports.
- Others import the package `api`, never a module in it: `from <package>.services.player.api import Player`. The resolver `module` finds its `__init__.py`.
- The language has no visibility: a leading `_` is a convention that only the type checker reads (preset). Only the structure check keeps `impl` private.
- `module_roots` in the config lists the dirs that hold top-level packages, as `sys.path` does: `<source root>` is `src` in a src layout and the empty text for packages in the repo root. Add `""` after it when test code imports test code (`from tests.services.player.api.fake…`).
- Imports are absolute, from the top package; a relative import (`from .types import …`) is resolved too.

## Greenfield layout
```
src/<package>/
  app/wiring.py                          composition root
  app/config/tunables.py                 central config place
  domain/<topic>/<name>.py               pure logic
  services/<name>/api/__init__.py        the Protocol, its types, `__all__`
  services/<name>/impl/<name>.py         the class and its factory
  state/<name>/, effects/<name>/         as services/<name>/
  ui/<topic>/<name>.py                   rendering
  http/, cli/, consumers/                entries: HTTP routes, commands, message handlers
tests/                                   only what `design.md` rule 4 asks for
  domain/<topic>/test_<name>.py
  services/<name>/api/fake/fake_<name>.py
  services/<name>/api/<name>_contract.py       the suite, given a factory
  services/<name>/api/test_fake_<name>.py      the contract on the fake
  services/<name>/impl/test_<name>.py          the real one, through its API
```
- Each dir under `src/` has an `__init__.py`. [linter]
- The test runner gets both roots: pytest `pythonpath = ["src", "."]`.

Values for the kinds of `templates/arch-check.json` (`state_*` and `effect_*`: as `service_*`, with the dir `state` or `effects`), with `package` as the first kind, `ui` for rendering, `entry` for what takes a request from outside and `app` for the composition root:
```json
[
  {"name": "package", "repo": "code", "language": "python",
   "globs": ["src/<package>/__init__.py", "src/<package>/*/__init__.py", "src/<package>/{services,state,effects}/*/__init__.py"],
   "may_import_kinds": []},
  {"name": "domain", "globs": ["{src/<package>,tests}/domain/**"],
   "block_regex": "^(?:src/<package>|tests)/(?P<block>domain/[^/]+)/"},
  {"name": "service_api", "globs": ["{src/<package>,tests}/services/*/api/**"],
   "block_regex": "^(?:src/<package>|tests)/(?P<block>services/[^/]+)/api/",
   "required_globs": ["src/<package>/{block}/api/__init__.py"]},
  {"name": "service_impl", "globs": ["{src/<package>,tests}/services/*/impl/**"],
   "block_regex": "^(?:src/<package>|tests)/(?P<block>services/[^/]+)/impl/"},
  {"name": "ui", "repo": "code", "language": "python", "globs": ["{src/<package>,tests}/ui/**"],
   "block_regex": "^(?:src/<package>|tests)/(?P<block>ui/[^/]+)/", "may_import_kinds": ["ui", "domain", "state_api"]},
  {"name": "entry", "repo": "code", "language": "python", "globs": ["{src/<package>,tests}/{http,cli,consumers}/**"],
   "block_regex": "^(?:src/<package>|tests)/(?P<block>http|cli|consumers)/", "may_import_kinds": ["domain", "state_api", "service_api"]},
  {"name": "app", "repo": "code", "language": "python", "globs": ["{src/<package>,tests}/app/**", "tests/conftest.py"],
   "can_wire_impl": true, "may_import_kinds": ["*"]}
]
```
- Kind `package` holds the `__init__.py` files above the blocks. It may import no kind, so such a file stays empty and re-exports nothing; listed first, it takes them before `domain` and `app` do.
- `ui` renders; `entry` takes a request from outside, and each of its dirs is one block. Neither imports an implementation: each gets the APIs it uses as parameters, and only `app` builds it.
- A library exports through `src/<package>/__init__.py`. It gets a kind of its own, before `package`: `{"name": "public", "repo": "code", "language": "python", "globs": ["src/<package>/__init__.py"], "may_import_kinds": ["domain", "state_api", "service_api", "effect_api", "app"]}`. It re-exports the types of the APIs and the function of `app` that builds the library, never an implementation.
- A fake lives in `api/fake/` of the API it replaces, under `tests/`.
- Test code gets the exemption `{"glob": "tests/**", "reason": "test code", "allow_patterns": true, "allow_impure": true}`: fakes lie in the API kind, and a test may read the clock.
- Add the project's own IO packages (HTTP client, database driver, ORM), its web framework and its logger to `impure_imports`.

## Central config place
No other kind but `public` may import `app`, so a block gets its tunables only through its config type.
```python
@dataclass(frozen=True, slots=True)
class PlayerConfig:                                                # services/player/api
    retry_limit: int
    timeout_s: float

PLAYER: Final = PlayerConfig(retry_limit=3, timeout_s=5.0)         # app/config/tunables.py
player: Player = create_player(tunables.PLAYER, clock)             # app/wiring.py
```

## Traps of the structure check
| It misses or misreads | Do |
|---|---|
| A name taken from a package (`from a.b import c`) is looked for as the module `a/b/c.py` first, then as a name of `a/b` | Nothing: both forms end at the right file. A module and a name of its package never share a name |
| An import under `if TYPE_CHECKING:` or inside a function counts like any import, so types alone can close a cycle | Move the shared type to `domain/`; imports at module level [linter] |
| `importlib.import_module(…)` and `__import__(…)` are not seen | Text gate: neither call anywhere. Code that must load by name (plug-ins) sits in the wiring, under an exemption with `allow_patterns` and its reason |
| An import continued by a backslash loses the names after it, and `import a, \` is not read at all; `import a; import b` is read up to the semicolon | Brackets for a long import, one statement per line [linter] |
| In an import in brackets, a `)` inside a comment ends the list | No bracket in a comment there |
| A line in a docstring or another text that starts with `import ` or `from … import ` counts as an import | Such text only in test code; indent an example by `>>> ` |
| A dir without `__init__.py` (a namespace package) is found by its module files only: a name that such a package would export resolves to nothing | Every dir of own code has its `__init__.py` [linter] |
| A top-level package outside `module_roots` counts as external and is not checked; mode `deps` reports `nothing-resolved` only when no import at all resolves | List every root; check with `blocks` that a known edge shows |
| `datetime.now()`, `date.today()` and `uuid4()` need only the import of a value type, which a pure kind may have | Text gate in pure kinds |
| `open()`, `print()` and `input()` need no import | Text gate in pure kinds |
| Stub files (`.pyi`) are not listed | Own code in `.py` |

## Language server
Run 2026-12-29 with pyright 1.1.408 on Node 24.14.0; what was not run says `unverified`.
- Pyright is the type checker of the presets and the language server: `pyright` checks, `pyright-langserver --stdio` serves.
- Install: `npm install -g pyright` (`npm prefix -g` must name a user dir first; else `npm config set prefix ~/.local`) or `pipx install pyright`. Never with root rights. `unverified`: neither install was run here.
- A src layout needs `"extraPaths": ["src"]` in `pyrightconfig.json`, or the names of the top package resolve to nothing.
- Claude Code: the plugin `pyright-lsp@claude-plugins-official`, which runs `pyright-langserver` for `.py` and `.pyi`.
- Proof: `pyright --version` prints a version (installed). Then the LSP call `goToDefinition` on a name imported from another module returns its line in that module (it answers for this project); run in a session with that plugin, on a flat layout.
