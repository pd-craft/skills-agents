---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.mts"
  - "**/*.cts"
---
# Card: TypeScript (`**/*.{ts,tsx,mts,cts}`)
The TypeScript form of `conventions.md` § 5 and § 6.

**Data and absence**
- The project config sets `strict` by name: it is off by default before TypeScript 6.0, and then no type shows null. Gate: compiler setting `strict`
- Data is a type of `readonly` properties, `readonly T[]` and `ReadonlyMap`. A `readonly` property does not stop an assignment to a mutable type. Gate: linter rule, ESLint `no-restricted-syntax` (property without `readonly`, mutable array type)
- State is plain objects, never a class with fields. Gate: linter rule, ESLint `no-restricted-syntax` (class in pure and API files)
- A choice is a union told apart by a literal `kind`; absence is a case, `{ kind: 'none' }`. Own types hold no `null`, `undefined` or `?`. Gate: linter rule, ESLint `no-restricted-syntax` (null and undefined types, optional members and parameters)
- Only a component's props may have `?`, for a slot or callback that is optional in the framework too. Gate: none
- `items[0]` and `record[key]` may be `undefined`: turn that into a case on the spot. Gate: compiler setting `noUncheckedIndexedAccess`
- No non-null `!`. Gate: linter rule, `@typescript-eslint/no-non-null-assertion`
- No `any`. Gate: linter rule, `@typescript-eslint/no-explicit-any`
- Outside data (`JSON.parse`, a response body) is `unknown` until a parser returns an own type or a failure case. Gate: linter rule, `@typescript-eslint/no-unsafe-assignment`
- No `as` that narrows; `as const` is fine. Gate: linter rule, `@typescript-eslint/no-unsafe-type-assertion`
- `switch` over a union names every case and has no `default`. Gate: linter rule, `@typescript-eslint/switch-exhaustiveness-check` with `allowDefaultCaseForExhaustiveSwitch: false`

**Failure**
- An expected failure is a returned case: no signature shows a `throw` or a rejected promise. Gate: none
- Every promise is awaited or handed on. Gate: linter rule, `@typescript-eslint/no-floating-promises`

**Functional core and flow**
- `Date.now()`, `new Date()`, `Math.random()` and `performance.now()` need no import: pure code takes their values as parameters. Gate: linter rule, ESLint `no-restricted-syntax` (these calls)
- Pure code takes no service: no port, logger or i18n object as a parameter or property. Gate: structure check: import direction, pure kind
- A function that reads the outside (`now: () => number`, `t: (key: string) => string`) is a service too. Pure code returns the text key; rendering looks it up. Gate: none
- `window`, `document`, `fetch`, `process` and timers are used only in a port's implementation. Gate: linter rule, ESLint `no-restricted-globals`
- A function never writes to its argument. Use `toSorted()`, not `sort()`, which the rule misses. Gate: linter rule, ESLint `no-param-reassign` with `props: true`
- The transition is `reduce(state: State, event: AppEvent): State`. A spread copies one level: spread each level that changes, and return the same object when nothing does. Gate: none

**Boundary**
- A block's API is its `api/index.ts`, which names each export; `export *` publishes what is added later. Gate: linter rule, ESLint `no-restricted-syntax` (`export *`)
- A test replaces only an API or a port at an end, by a function that returns the API type (`fakePlayer(): Player`) or the project's one mocking library, passed to the factory; never a pure function, a type of `impl/` or a module in the middle. Gate: none
- `vi.mock`, `jest.mock`, `mock.module` and `vi.stubGlobal` reach any code: only on an API, or on a package or global behind a port at an end. Gate: none
- A port's contract tests are a function `playerContract(create)` that the tests of the fake and of the real implementation call. Gate: boundary test

**Across blocks**
- User-visible text comes from a key lookup, also in `title`, `alt`, `placeholder` and `aria-label`. Gate: linter rule, ESLint `no-restricted-syntax` (JSX text, literals in these attributes)
- A constant is a `const` at the top of its user's module, a table is an object `as const`: the rule reports numbers in an array. Gate: linter rule, `@typescript-eslint/no-magic-numbers`
- The wiring picks the implementation of a switched feature; `await import()` there keeps the other out of the start bundle. Gate: none
- A measure point is a function that takes the port and returns the same type, applied in the wiring. Gate: none
