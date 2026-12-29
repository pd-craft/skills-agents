# TypeScript presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `tsconfig.strict.json` | beside `tsconfig.json`, which gets `"extends": "./tsconfig.strict.json"` | the compiler has no baseline: turn on `strict` first, then `noUncheckedIndexedAccess` | run on TypeScript 5.8.3 and 6.0.3 |
| `eslint.config.mjs` | the project root; fill the globs at its top. Dev packages: `eslint` (9.33 or later), `typescript-eslint`, `typescript` (below 6.1; a project on 7: `layout.md`, Language server) | `npx eslint --suppress-all` writes `eslint-suppressions.json`, which is committed; `--prune-suppressions` drops what is fixed | run on ESLint 10.17.0 and 9.33.0, typescript-eslint 8.77.0, TypeScript 6.0.3: each rule and selector on a violating and a clean sample |

## Rules held elsewhere
A rule that no compiler setting and no linter rule holds is not in these files: the text gates are in `language.json` and `layout.md`, and what no gate holds is a line without a bracket in `code-rules.md`, `architecture-code-rules.md`, `code-conventions.md` or `cards/typescript.md`. The config allows `?` in all rendering dirs, not only for a component's slots.
