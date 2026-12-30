# TypeScript presets

| File | Goes to | Existing code adopts it | Verified |
|---|---|---|---|
| `tsconfig.strict.json` | beside `tsconfig.json`, which gets `"extends": "./tsconfig.strict.json"` | the compiler has no baseline: turn on `strict` first, then `noUncheckedIndexedAccess` | run on TypeScript 5.8.3 and 6.0.3 |
| `eslint.config.mjs` | the project root; fill the globs at its top. Dev packages: `eslint` (9.33 or later), `typescript-eslint`, `typescript` (below 6.1; a project on 7: `layout.md`, Language server) | `npx eslint --suppress-all` writes `eslint-suppressions.json`, which is committed; `--prune-suppressions` drops what is fixed | run on ESLint 10.17.0 and 9.33.0, typescript-eslint 8.77.0, TypeScript 6.0.3: each rule and selector on a violating and a clean sample |

## Tools that hold what the kinds table cannot
The import rules between blocks and kinds live in the check config (`rules/structure.md` § 6). Two tools can hold rules that its kinds table cannot express, alone or together. No config of theirs is shipped. `export *` is held by `eslint.config.mjs` above.

| Tool | Holds beyond the structure check | Does not hold |
|---|---|---|
| eslint-plugin-boundaries: rule `boundaries/dependencies`, in older configs `boundaries/element-types` and `boundaries/entry-point` | An import of types only against one that takes a value. It reports in the editor, at the import | Cycles: it judges one import at a time. An `import()` whose path is computed. Older versions miss more forms: below |
| dependency-cruiser | Cycles between files, inside one block too (`circular`); static against dynamic import (`dependencyTypes`) | |

- Write no rule there that the kinds table holds. A copy that a project already has goes when the tool's config is next changed; until then the map says which gate holds what.
- Existing breaks of the tool's own rules: `npx eslint --suppress-all` as above; `depcruise-baseline` writes `.dependency-cruiser-known-violations.json`, and `depcruise --ignore-known` reads it.
- eslint-plugin-boundaries 5.4.0 reads only `import … from` unless told otherwise: a forbidden `export … from`, `import()` or `require()` gives no error. In the config's `settings`, set `'boundaries/dependency-nodes': ['import', 'export', 'dynamic-import', 'require']`. In 6.0.2 and later these four are the default; a shorter list there turns the others off.
- With all four set, 5.4.0, 6.0.2 and 7.0.0 still miss `` import(`…`) ``, `import x = require('…')` and the type `import('…').T`; 7.4.5 finds them. An alias import passes in silence, in 7.4.5 too, until `settings` names a resolver that knows the alias: `'import/resolver': { typescript: true }` with the dev package `eslint-import-resolver-typescript`.
- Prove a rule of the tool: one forbidden import in each form the project uses, re-export and alias too, and each gives an error.
- Run on eslint-plugin-boundaries 7.4.5 with ESLint 9.39.5 and on dependency-cruiser 18.9.1: each point of the column "Holds" and an import past a block's entry file, on a break and on clean code.

## Rules held elsewhere
A rule that no compiler setting and no linter rule holds is not in these files: the text gates are in `language.json` and `layout.md`, and what no gate holds is a line without a bracket in `design.md`, `design-store.md`, `code.md` or `cards/typescript.md`. The config allows `?` in all rendering dirs, not only for a component's slots.
