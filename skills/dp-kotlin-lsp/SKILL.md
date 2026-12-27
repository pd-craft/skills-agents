---
name: dp-kotlin-lsp
description: "Kotlin language server (JetBrains kotlin-lsp) through Claude Code's LSP tool: load before the first LSP call on Kotlin code, when choosing between the LSP and rg for a Kotlin question (definition, callers, type, outline, library source), when an LSP answer is empty or odd, when setting up or repairing the Kotlin LSP plugin of a project, and before briefing a subagent that searches Kotlin code. A project skill may add its start-check symbols and paths."
---

# Kotlin LSP: setup, readiness, tool choice, blind spots

`S=${CLAUDE_SKILL_DIR}/scripts`

Kotlin files only (`.kt`); `.kts` build files (mapped to the server, answers untested), other languages, resources and XML → `rg`. A project skill (e.g. `<project>-kotlin-lsp`) wins where it says more. In tables `\|` stands for `|`.
Measured on a Gradle KMP + Android project with kotlin-lsp 271.3588.0 and 271.6135.0 (2026-12; the readiness facts: 271.6135.0); other versions: re-check before relying on a number.

## Setup (once per project, only when the user asks; the plugin goes in the repo the user names: a project may keep `.claude/` out of its code repo)
- Host: Linux (the proxy uses `flock`, `fork` and a Unix socket), `python3` ≥ 3.8, JetBrains `kotlin-lsp` on PATH (`kotlin-lsp --version`). It runs the IntelliJ engine headless: its log and files say `intellij-server` / `idea-system`.
- Claude Code roots every LSP server at the session's directory and gives no other workspace folder; kotlin-lsp imports Gradle only from its workspace folders, so a session outside the Gradle root gets silent `@ERROR` answers. kotlin-lsp also keeps one index database per workspace path: a second server on it fails ("Another process holds the database").
- Fix for both: a repo plugin whose Kotlin server runs `$S/kotlin-lsp-proxy.py`, a stdio bridge to the one shared server of the workspace (its first argument). Every session and subagent on the machine uses that server. The first caller starts it, under a lock so only one starts; it ends by itself after the script's `IDLE_TIMEOUT` without a client.
- Server dir: `~/.cache/JetBrains/IntelliJServer/servers/<dir name>-<path hash>/` (socket, `server.err`, log `system/system/log/intellij-server.log`). The proxy rewrites only the `initialize` request: workspace = its first argument, `initializationOptions.indexDir` = the server's slot `~/.cache/JetBrains/IntelliJServer/slots/<dir name>-<path hash>-<n>/` (the first one no server holds; a full index, about 350 MB for a mid-size KMP app, kept between servers). `import-result` there holds `ok` or the error of the last import: a client that joins a loaded workspace gets no import result from the server.
- Proxy tests (fake server, about 5 s): `python3 -I $S/tests/test_proxy.py`; run them after a change to the proxy.
- Plugin layout: `<repo>/.claude/marketplace/.claude-plugin/marketplace.json` (`name`, `owner`, `plugins: [{name, source: "./<plugin>"}]`), `<plugin>/.claude-plugin/plugin.json` (`{"name": "<plugin>", "version": "1.0.0", "lspServers": "./.lsp.json"}`), `<plugin>/.lsp.json`:
  `{"kotlin-lsp": {"command": "python3", "args": ["-I", "<S>/kotlin-lsp-proxy.py", "${CLAUDE_PROJECT_DIR}/<path to the Gradle root>", "kotlin-lsp"], "extensionToLanguage": {".kt": "kotlin", ".kts": "kotlin"}, "startupTimeout": 270000}}` (`<S>` as an absolute path, or `${HOME}/.claude/skills/dp-kotlin-lsp/scripts` to work on every machine; `startupTimeout` stays above the proxy's `READY_TIMEOUT_S`, or Claude Code gives up before the proxy can name the cause).
- Install: `claude plugin validate <repo>/.claude/marketplace`, `claude plugin marketplace add <repo>/.claude/marketplace --scope project` (writes this machine's absolute path into the committed `.claude/settings.json`: another clone path redoes this step), `claude plugin install <plugin>@<marketplace> --scope project`; `claude plugin disable` any other plugin that claims `.kt` (Claude Code docs: the first registered server handles an extension). `claude plugin list` shows `Read from:` the repo dir: edits apply in the next session.
- An EAP build expires and then exits at start; the LSP error says so: install the newest release.
- Session-start hook, so the first call waits less: `hooks.SessionStart` in the repo's `.claude/settings.json`, command `python3 -I <S>/kotlin-lsp-proxy.py --warm "$CLAUDE_PROJECT_DIR/<path to the Gradle root>" kotlin-lsp`. It returns at once and prints nothing; in the background it starts the server when none runs and stays connected until the import ends (the import stops when its last client leaves).
- The Gradle import runs in the environment of the session that starts the server: an Android project needs `ANDROID_HOME` or `local.properties` before the session starts.
- Plugins load at session start: a running session keeps its old plugin entry.

## Readiness
- The tool is deferred in the main session: `ToolSearch select:LSP`. An agent whose `tools` list names `LSP` calls it directly. Without the session-start hook the first LSP call starts the server.
- "No LSP server available for file type: .kt": no enabled plugin claims `.kt` (`claude plugin list`). The server fails to start: run the plugin's `command` and `args` from `.lsp.json` by hand with `</dev/null`; its stderr names the missing piece (proxy path, `kotlin-lsp`, `python3`). Either way `rg` and the compiler until fixed; say so once.
- The start is synchronous: the proxy answers `initialize` only when the workspace is imported and indexed, so the first LSP call waits (about 50 s after a server start, up to 10 s on a running server) and its answer is right. Never an empty or `@ERROR` answer because of a running import.
- "Kotlin LSP not ready: <cause>": the import failed (Gradle's message follows), the server ended, or `READY_TIMEOUT_S` passed. `noBuildSystemFound`: the proxy argument is not the root of a build (a dir of loose `.kt` files is not supported). Fix the named cause and call again: the next call starts over. Not fixable now → `rg` for the session; tell the user once.
- Never start a second server by hand, never kill a server process; a stuck one → the user.
- Positions are 1-based, on the symbol name, not its keyword: `rg -n --column -P 'fun \KName\('` (`\K` moves the column to the name; same for `val`, `class`, `object`). Columns are bytes, equal to characters on ASCII lines.

## Start check (first Kotlin LSP use in a session, before acting on any answer)
The project skill names a function in a shared source set that another module calls (fallback: pick one with `rg`).
1. `hover` on its declaration → the full signature with its annotations, no `@ERROR`.
2. `goToDefinition` on a call in the other module → the declaration line.
- Both pass → report "Kotlin LSP ready" in one line.
- `@ERROR` or an empty definition after a call that did not fail: the wrong workspace (check the plugin's proxy argument) or a dependency the import could not resolve (server log, § Setup, Server dir). `rg` for the session; tell the user once.

## Choose the tool
| Question | Use | Not |
|---|---|---|
| Literal text, log line, string key, Gradle or version-catalogue entry; `external fun` ↔ its native name | `rg -n`, scoped | LSP |
| Where is X defined, name unique (`rg -c` of its declaration = 1) | `rg -n -e 'fun X\b' -e 'class X\b' -e 'object X\b' -e 'val X\b'` | `workspaceSymbol` |
| Where is X defined: overload, extension, operator, `invoke`, same name in several source sets | `goToDefinition` from a usage (resolves the overload used there) | `rg` + reading by hand |
| Which module and source set owns X | `workspaceSymbol` with the exact name (answers `<project>.<module>.<sourceSet>`) | |
| Type of an inferred `val`, a lambda's `it`, an expression | `hover` (own code, Android SDK) | Read |
| Signature or source of a library function at the pinned version | `goToDefinition` → a `-sources.jar` path; read it per Recipes | `hover` (see Blind spots) |
| Who calls X: `rg -w X` hits only X itself (no same-name member, overload or local) | `rg -w -n` | |
| Who calls X: otherwise, e.g. `copy`, `onCreate`, `invoke`, common names | `findReferences`, or `prepareCallHierarchy` → `incomingCalls` | `rg` + filtering by hand |
| What does a function call | `outgoingCalls` (lists generated code too) | |
| Outline of a file over ~150 lines | `documentSymbol` | Read whole |
| Implementers of an own interface or sealed type | `goToImplementation`; cross-check with `rg` for `: X` | |

## Blind spots
- Wrong workspace: see Start check. An answer from that state looks normal.
- The server reads the checkout its proxy argument names: in another worktree, `rg` and the compiler.
- `hover` on a library `@Composable` → `null`; `goToImplementation` on a library type → `null`. Neither proves anything.
- Results under `*/build/generated/` are not edit targets: edit their source.
- Android: only the `debug` variant is imported; release-only source sets get no answers.
- A library without a sources jar resolves to a `.class`: no source.
- Diagnostics: none arrived after a broken in-memory change. No diagnostic is never "compiles"; build.
- Freshness is untested after Bash, git or new files: re-check a name with `rg -w` over the tree. A Gradle change (module, dependency, source set) needs a new server: tell the user.
- An empty or short answer is never proof of absence: check the position, retry once, then `rg`.

## Recipes
- **Library source at the pinned version:** `goToDefinition` → `jar:///<jar>!/<path>`; read the range with `unzip -p '<jar>' '<path>' | sed -n '<from>,<to>p'` (jar under `~/.gradle/caches`, read only). Empty answer or several overloads → `unzip -l '<jar>' | grep '<File>.kt'`, read every overload.
- **Trace a flow:** start at the symptom with `rg` (log text, string key, action name) → from the first Kotlin hit: `incomingCalls`, `outgoingCalls`, `goToDefinition`; at a string or native hop, `rg` the string and continue. Record the chain as `file:line` hops.
- **Impact before a rename, delete or signature change:** `findReferences` from the declaration (per overload), then `rg -w` and a build; the LSP never proves "unused".
- **Rename:** the tool has no rename operation: Edit every site from the impact list, then build.

## Token rules
- `rg -c` before `findReferences` on a public name; over ~150 hits → scope `rg` per module instead.
- Read only the ranges an outline, a definition or an `rg` hit names. Do not re-query what is in context unless the file changed since.
- Batch independent LSP and `rg` calls in one message, except during the Start check.
- Subagent briefs for Kotlin search name this skill and the project skill.
