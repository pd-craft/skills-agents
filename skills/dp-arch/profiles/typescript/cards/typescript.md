---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.mts"
  - "**/*.cts"
include: [rules/design.md, rules/code.md]
---
# Card: TypeScript (`**/*.{ts,tsx,mts,cts}`)
The TypeScript form of the rules in `design.md` and `code.md`, read with this card (`include:` above), and of `design-store.md` in a project with the rule set `store`; a line here adds only what the language adds. Groups, brackets and what review checks: as there.

**Data and absence** (code conventions)
- Data is a type of `readonly` properties, `readonly T[]` and `ReadonlyMap`; state is plain objects, never a class with fields. [linter]
- A choice is a union told apart by a literal `kind`; absence is a case, `{ kind: 'none' }`. Own types hold no `null`, `undefined` or `?`. [linter]
- `items[0]` and `record[key]` may be `undefined`: turn that into a case on the spot. [compiler]
- Outside data (`JSON.parse`, a response body) is `unknown` until a parser returns an own type or a failure case. [linter]
- An expected failure is a returned case: no signature shows a `throw` or a rejected promise.

**Functional core and flow** (design)
- `Date.now()`, `new Date()`, `Math.random()` and `performance.now()` need no import: pure code takes their values as parameters. [linter]
- Pure code takes no port, logger or i18n object as a parameter or property; a service is never a module-level instance that other modules import. [structure check]
- A function that reads the outside (`now: () => number`, `t: (key: string) => string`) is a service too.
- The transition is `reduce(state: State, event: AppEvent): State`. A spread copies one level: spread each level that changes, and return the same object when nothing does.

**Boundary and tests** (design)
- A block's API is its entry file, `api/index.ts` or, in a project that uses barrels, the block's `index.ts`. It names each export; a barrel only re-exports. [linter]
- The class that implements an API is not exported; its module exports `createPlayer(…): Player`. [compiler]
- A fake is a function `fakePlayer(): Player`, passed to the factory. `vi.mock`, `jest.mock`, `mock.module` and `vi.stubGlobal` reach any code: rule 4 holds for them too.
- The contract tests of a shared fake (rule 4) are a function `playerContract(create)` that the tests of the fake and of the real implementation call.

**Text and constants** (code conventions)
- User-visible text is a key lookup, also in `title`, `alt`, `placeholder` and `aria-label`. [linter]
- An implementation constant is a module-level `const` of its user's module, a table is an object `as const`. [linter]

**Across blocks** (design)
- `await import()` in the wiring keeps the implementation of a switched-off feature out of the start bundle.
- A measure point is a function that takes the port and returns the same type, applied in the wiring.
