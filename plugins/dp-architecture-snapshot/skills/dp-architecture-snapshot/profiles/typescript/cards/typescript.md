---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.mts"
  - "**/*.cts"
---
# Card: TypeScript (`**/*.{ts,tsx,mts,cts}`)
How to write the code rules of `conventions.md` § 5 and § 6 in TypeScript. A bracket names the gate that reports a break of the line by itself; review checks every line. A plain ban is stated with the setting that holds it (`presets/`, `language.json`), not here.

**Data and absence**
- Data is a type of `readonly` properties, `readonly T[]` and `ReadonlyMap`; state is plain objects, never a class with fields. [linter]
- A choice is a union told apart by a literal `kind`; absence is a case, `{ kind: 'none' }`. Own types hold no `null`, `undefined` or `?`. [linter]
- `items[0]` and `record[key]` may be `undefined`: turn that into a case on the spot. [compiler]
- Outside data (`JSON.parse`, a response body) is `unknown` until a parser returns an own type or a failure case. [linter]
- An expected failure is a returned case: no signature shows a `throw` or a rejected promise.

**Functional core and flow**
- `Date.now()`, `new Date()`, `Math.random()` and `performance.now()` need no import: pure code takes their values as parameters. [linter]
- Pure code takes no service: no port, logger or i18n object as a parameter or property. [structure check]
- A function that reads the outside (`now: () => number`, `t: (key: string) => string`) is a service too. Pure code returns the text key; rendering looks it up.
- The transition is `reduce(state: State, event: AppEvent): State`. A spread copies one level: spread each level that changes, and return the same object when nothing does.

**Boundary and tests**
- A block's API is its `api/index.ts`, which names each export. [linter]
- A test replaces only an API or a port at an end, by a function `fakePlayer(): Player` or the project's one mocking library, passed to the factory; never a pure function, a type of `impl/` or a module in the middle. `vi.mock`, `jest.mock`, `mock.module` and `vi.stubGlobal` reach any code: the same limit holds for them.
- A port's contract tests are a function `playerContract(create)` that the tests of the fake and of the real implementation call. [structure check: only that the files exist]

**Across blocks**
- Where the project has a UI, user-visible text comes from a key lookup, also in `title`, `alt`, `placeholder` and `aria-label`. [linter]
- An implementation constant is a `const` at the top of its user's module, a table is an object `as const`; a tunable is in the central config place. [linter]
- The wiring picks the implementation of a switched feature; `await import()` there keeps the other out of the start bundle.
- A measure point is a function that takes the port and returns the same type, applied in the wiring.
