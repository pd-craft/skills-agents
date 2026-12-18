---
name: dp-clangd-lsp
description: "C and C++ language server (clangd) through Claude Code's LSP tool: load before the first LSP call on C or C++ code, when choosing between the LSP and rg for a C++ question (definition, callers, type, overrides), when an LSP answer is empty or odd, when setting up or repairing the clangd plugin of a project, and before briefing a subagent that searches C++ code. A project skill may add its compile database and build presets."
---

# clangd LSP: setup, readiness, tool choice, blind spots

C, C++ sources and headers only; build files, generated code without a compile command, strings and JNI names → `rg`. A project skill wins where it says more. In tables `\|` stands for `|`.
Measured with clangd 23.1.7 (2026-12); other versions: re-check before relying on a fact.

## Setup (once per project, only when the user asks; the plugin goes in the repo the user names)
- Server: `clangd` on PATH (`clangd --version`).
- Compile database: clangd looks for it per file, upwards from the file (`compile_commands.json`, also in a `build/` subdir), or where a `.clangd` file says (`CompileFlags: CompilationDatabase: <dir>`, relative to that `.clangd`). So the session's root does not matter, unlike kotlin-lsp. CMake writes it with `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`; a Gradle `externalNativeBuild` writes it under `.cxx/<variant>/<hash>/<abi>/` (the hash changes). Configure first in the checkout or worktree you navigate.
- Plugin: a repo plugin's `.lsp.json` (layout and install: skill `dp-kotlin-lsp` § Setup; one plugin may hold both servers):
  `{"clangd": {"command": "clangd", "args": ["--background-index"], "extensionToLanguage": {".c": "c", ".h": "cpp", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp"}}}`. Map `.h` to `c` only in a C project; list only the extensions the repo uses (`git ls-files | sed 's/.*\.//' | sort | uniq -c`).
- `claude plugin disable` any other plugin that claims the same extensions (Claude Code docs: the first registered server handles an extension). Plugins load at session start.
- The background index goes next to the compile database (`<db dir>/.cache/clangd/index/`): keep it git-ignored (a `build/` dir usually is).

## Readiness
- The tool is deferred: `ToolSearch select:LSP`. The server starts on the first LSP call; the background index fills in after, so cross-file answers can be partial for a while.
- "No LSP server available for file type": no enabled plugin claims the extension (`claude plugin list`), or `command -v clangd` is empty. `rg` and the compiler until fixed; say so once.
- Start check (first C++ LSP use per compile database, i.e. per checkout or worktree): `goToDefinition` on a call to a function defined in another `.cpp` → its definition line. Empty: no compile command for the file (check the database exists and lists the file: `grep -c '<file name>' <db dir>/compile_commands.json`), or the index is not ready: retry after 20 s once, then `rg` for the session and tell the user.
- Never start a second server by hand, never kill a server process.
- Positions are 1-based, on the symbol name: `rg -n --column 'name\('`.

## Choose the tool
| Question | Use | Not |
|---|---|---|
| Literal text, log line, macro name in a build file, JNI `Java_…` symbol or registration string | `rg -n`, scoped | LSP |
| Where is X defined, name unique (`rg -c` of its definition = 1) | `rg -n` | `workspaceSymbol` |
| Where is X defined: overload, template specialisation, operator, same name in several namespaces | `goToDefinition` from a usage | `rg` + reading by hand |
| Declaration in a header vs definition in a `.cpp` | `goToDefinition` from a usage (definition), `hover` (declaration and type) | |
| Type of `auto`, a template argument, an expression | `hover` | Read |
| Who calls X: `rg -w X` hits only X itself | `rg -w -n` | |
| Who calls X: otherwise (overloads, members with common names) | `findReferences`, or `prepareCallHierarchy` → `incomingCalls` | `rg` + filtering by hand |
| Overrides of a virtual function | `goToImplementation` | |
| Outline of a long file | `documentSymbol` | Read whole |

## Blind spots
- One configuration only: the compile database's flags. Code under another `#if` branch (another platform, build type or preset) gets no answers and stale diagnostics; `rg` and that build.
- A file missing from the database (a header used by no `.cpp`, a new file before re-configure) gets guessed flags: answers may be wrong.
- Diagnostics come from clangd and the project's `.clang-tidy`; they are not the build. No diagnostic is never "compiles"; build.
- Macros: `findReferences` on a macro finds expansions in indexed files only.
- Freshness after a new file or a build-file change: re-configure, and re-check names with `rg -w`.
- An empty or short answer is never proof of absence: check the position, retry once, then `rg`.

## Token rules
- `rg -c` before `findReferences` on a common name; over ~150 hits → scope `rg` per dir instead.
- Read only the ranges an outline, a definition or an `rg` hit names.
- Subagent briefs for C++ search name this skill and the project skill.
