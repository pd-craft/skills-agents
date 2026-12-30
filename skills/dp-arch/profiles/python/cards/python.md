---
paths:
  - "**/*.py"
include: [rules/design.md, rules/code.md]
---
# Card: Python (`**/*.py`)
The Python form of the rules in `design.md` and `code.md`, read with this card (`include:` above), and of `design-store.md` in a project with the rule set `store`; a line here adds only what the language adds. Groups, brackets and what review checks: as there.

**Data and absence** (code conventions)
- Data is a `@dataclass(frozen=True, slots=True)` or a `NamedTuple`; a collection in it is a `tuple` or a `frozenset`, a signature takes `Sequence` and `Mapping`. A change is `dataclasses.replace()`. [type checker]
- No mutable default: not as an argument, not as a class attribute. [linter]
- A choice is a union of frozen classes, told apart by `match`; absence is a case of it (`Price | NoPrice`), never `X | None` or `Optional[X]`. [lint]
- A lookup that can miss (`dict.get`, `next(…, None)`, `re.match`) becomes a case in the same statement. [type checker]
- Outside data (`json.loads`, a response body, a row) is `object` until a parser returns an own type or a failure case; no `Any` in a signature. [linter]
- An expected failure is a returned case; a library's exception is caught by its type where it enters, never by a bare `except:` or `except Exception:`. [linter]
- Every signature is typed, parameters and return. [linter]

**Functional core and flow** (design)
- Pure code takes values (`now: datetime`, `roll: int`): it calls no clock, random source, `open`, `print` or environment read. [structure check]
- Pure code takes no port, logger or translator as a parameter or attribute; a service is never a module-level instance that other modules import, and no function rebinds a module-level name. [linter]
- A callable that reads the outside (`now: Callable[[], datetime]`) is a service too.
- The transition is `reduce(state: State, event: Event) -> State` over a union of events; it returns the same object when nothing changes.
- Importing a module only defines things: no file, network or environment access and no computed state at module level.

**Boundary and tests** (design)
- A block's API is its `api/__init__.py`, which lists each export in `__all__`; an interface there is a `typing.Protocol`. [structure check]
- The class that implements an API starts with `_` and is not exported; its module offers `create_player(…) -> Player`. [type checker]
- Imports stand at module level, one statement per line, so the structure check and a reader see every dependency. [linter]
- A fake is a function `fake_player() -> Player`, passed to the factory. `unittest.mock.patch` and `monkeypatch.setattr` reach any code: rule 4 holds for them too.
- The contract tests of a shared fake (rule 4) are a function `player_contract(create)` that the tests of the fake and of the real implementation call.

**Text and constants** (code conventions)
- User-visible text is a key lookup, also in an exception's message that a user will read. Log text is not user-visible.
- An implementation constant is a module-level `Final` of its user's module; a fixed set of texts is a `Literal` or an `Enum`. [linter]

**Across blocks** (design)
- A switched-off feature is a second factory, `disabled_player() -> Player`, that the wiring picks; a block holds no `if enabled:`.
- A measure point is a class that takes the port and offers the same Protocol, put around it in the wiring only when tracing is on.
