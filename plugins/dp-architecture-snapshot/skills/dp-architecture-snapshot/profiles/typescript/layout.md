# TypeScript: layout, config place, traps, language server

Read at set-up and before editing the check config. Patterns for writing the code: `cards/typescript.md`.

## Block and API
- A block is a dir. Its API is the dir `api/` with the entry `api/index.ts`; its implementation is `impl/`.
- `api/` holds the interface, a type of functions, and the readonly types in its signatures. `impl/` exports one factory, `createPlayer(config, …): Player`, which only the wiring imports.
- Others import the dir, never a file in it: `import type { Player } from '@/services/player/api'`. The resolver `path` finds its `index.ts`.
- The language has no visibility between "this file" and "everyone": what a file exports, any file can import. Only the structure check keeps `impl/` private.
- `aliases` in the config repeats `paths` of `tsconfig.json`: `{"@/": "src/", "@test/": "test/"}`.

## Greenfield layout
```
src/
  app/wiring.ts                        composition root
  app/config/tunables.ts               central config place
  domain/<topic>/<name>.ts             pure logic
  services/<name>/api/index.ts         interface and its types
  services/<name>/impl/<name>.ts       the factory
  state/<name>/, effects/<name>/       as services/<name>/
test/                                  only what `code-rules.md` rule 4 asks for
  domain/<topic>/<name>.test.ts
  services/<name>/api/fake/fake<Name>.ts
  services/<name>/api/<name>.contract.ts     the suite, given a factory
  services/<name>/api/fake<Name>.test.ts     the contract on the fake
  services/<name>/impl/<name>.test.ts        the real one, through its API
```

Values for the kinds of `templates/arch-check.json` (`state_*` and `effect_*`: as `service_*`, with the dir `state` or `effects`; `state_api` is `pure` and holds the state type, the events and the transition), and `app` for the composition root:
```json
[
  {"name": "domain", "globs": ["{src,test}/domain/**"],
   "block_regex": "^(?:src|test)/(?P<block>domain/[^/]+)/"},
  {"name": "service_api", "globs": ["{src,test}/services/*/api/**"],
   "block_regex": "^(?:src|test)/(?P<block>services/[^/]+)/api/",
   "required_globs": ["src/{block}/api/index.ts"]},
  {"name": "service_impl", "globs": ["{src,test}/services/*/impl/**"],
   "block_regex": "^(?:src|test)/(?P<block>services/[^/]+)/impl/"},
  {"name": "app", "repo": "code", "language": "typescript", "globs": ["{src,test}/app/**"],
   "can_wire_impl": true, "may_import_kinds": ["*"]}
]
```
- A fake or a mock set-up lives in `api/fake/` of the API it replaces.
- Test code gets the exemption `{"glob": "test/**", "reason": "test code", "allow_patterns": true, "allow_impure": true}`: fakes lie in the API kind, and the runner `node:test` is an impure import.
- Add the project's own IO packages (HTTP client, database) and its logger and i18n packages to `impure_imports`.

## Central config place
No other kind may import `app`, so a block gets its tunables only through its config type.
```ts
export type PlayerConfig = { readonly retryLimit: number; readonly timeoutMs: number }; // services/player/api
export const tunables = { player: { retryLimit: 3, timeoutMs: 5000 } } as const;       // app/config/tunables.ts
const player: Player = createPlayer(tunables.player, clock);                           // app/wiring.ts
```

## Traps of the structure check
| It misses or misreads | Do |
|---|---|
| An `import` or `export` split over several lines is found by its closing line, `} from '…'`; one with a comment before that bracket on the line is not seen | One name per line, `} from '…'` alone on the last, as formatters write it |
| An alias, a `package.json` `imports` entry or a workspace package that is not in `aliases` counts as external and is not checked | Add each to `aliases` in the same change as to `tsconfig.json` or `package.json`. A workspace package gets `"<package>"`, the dir of its entry `index.ts`, and `"<package>/"`, the dir of its subpaths |
| `import type` counts like any import, so types alone can close a cycle | Move the shared type to `domain/` |
| A barrel file above the blocks (`services/index.ts`) hides which block is used | None above `api/`: such a file belongs to no kind, and mode `cover` reports it |
| `import(name)`, `` import(`…`) `` and `import('…' + name)` are not seen | Dynamic import only in the wiring, with a quoted path. Text gate: an `import(` whose first argument is not one quoted path |
| Declaration files (`.d.ts`, `.d.mts`, `.d.cts`) are excluded, and what `declare global` adds needs no import | In them only types for untyped packages, never own types |
| An import line inside a template literal counts as an import, and the words `import(s)` in a message trip the text gate | Such fixture text only in test code; reword the message |
| `.js`, `.jsx`, `.vue` and `.svelte` files are not listed | Own code in the extensions of `language.json` |

## Language server
Run 2026-12-27 with `typescript-language-server` 6.1.0 and `typescript` 6.0.3 and 7.1.2, installed in a project; what was not run says `unverified`.
- `typescript-language-server` drives the `tsserver` of a TypeScript up to 6. It refuses a project whose package `typescript` is 7 or the package `@typescript/typescript6`. It needs Node 22.22.2 or later.
- Install: `npm install -g typescript-language-server typescript@6`. `npm prefix -g` must name a user dir first; else `npm config set prefix ~/.local`. Never with root rights. `unverified`: the global form was not run.
- typescript-eslint loads the package `typescript` and needs it below 6.1. A project that compiles with 7 installs both, `typescript@npm:@typescript/typescript6` and `typescript-7@npm:typescript@7`; `npx tsc` is then 6, and 7 is `node node_modules/typescript-7/bin/tsc`.
- TypeScript 7 brings its own server, `tsc --lsp --stdio`: for a project without a TypeScript 6.
- Claude Code: the plugin `typescript-lsp@claude-plugins-official`, or an own plugin (layout: skill `dp-kotlin-lsp`, Setup) whose `.lsp.json` runs `typescript-language-server --stdio` for `.ts`, `.mts` and `.cts` (`typescript`) and `.tsx` (`typescriptreact`). `unverified`: no session has loaded the plugin.
- Proof: `typescript-language-server --version` prints a version (installed). Then the LSP call `goToDefinition` on a name imported from another block's `api` returns its line in that `index.ts` (it answers for this project). While the project loads, the answer is the import line itself: ask again.
