# Python presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `ruff.toml` | named by `extend = "<path>"` in the project's `ruff.toml` or under `[tool.ruff]` of `pyproject.toml`; or its list copied into the project's `extend-select` | `ruff check --add-noqa` marks each finding of today with a `# noqa`, which is committed and removed line by line | run on ruff 0.15.6: each rule on a violating and a clean sample |
| `pyrightconfig.strict.json` | named by `"extends": "<path>"` in the project's `pyrightconfig.json`, beside its `include` and, for a src layout, `"extraPaths": ["src"]` | the type checker has no baseline: start with `"typeCheckingMode": "standard"`, fix, then switch to the file as shipped; or put `# pyright: basic` at the top of a file not yet cleaned | run on pyright 1.1.408: a private name used outside its module, an untyped parameter, a write to a frozen dataclass, a member read on a value that can be `None`, a needless `# type: ignore`, and a clean sample |

mypy in `strict` mode holds the same lines as pyright; no preset for it is shipped, and none was run.

## Rules held elsewhere
A rule that no type checker setting and no linter rule holds is not in these files: the text gates and the lint pattern are in `language.json` and `layout.md`, and what no gate holds is a line without a bracket in `code-rules.md`, `architecture-code-rules.md`, `code-conventions.md` or `cards/python.md`. Formatting and naming are the project's own choice and in no preset.
