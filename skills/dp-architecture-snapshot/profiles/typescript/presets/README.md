# TypeScript presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `tsconfig.strict.json` | beside `tsconfig.json`, which gets `"extends": "./tsconfig.strict.json"` | the compiler has no baseline: turn on `strict` first, then `noUncheckedIndexedAccess` | run on TypeScript 5.8.3 and 6.0.3 |
| `eslint.config.mjs` | the project root; fill the globs at its top. Dev packages: `eslint` (9.33 or later), `typescript-eslint`, `typescript` | `npx eslint --suppress-all` writes `eslint-suppressions.json`, which is committed; `--prune-suppressions` drops what is fixed | loaded in Node 26 with stand-ins for the packages; rules and options checked against docs; no rule or selector run |

Before relying on `eslint.config.mjs`, write one violation per selector in a scratch file and see each reported.

## Card rules held elsewhere
Each line of `cards/typescript.md` names its gate; those not in these files:
- Structure check: none on the card.
- Boundary test: a port's contract tests.
- None, held by review: `?` only for a component's slots (the config allows it in all rendering dirs); a failure is a returned case; pure `reduce`; `sort()` on an argument; the wiring picks the implementation; the trace wrapper.
