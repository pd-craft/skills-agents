# Conventions: structure rules of the architecture with a store, effects and a functional core

Read with `conventions.md`, whose first paragraph, terms, sections and rule numbers hold here: these lines were part of it until the split. The rules for the code itself: `architecture-code-rules.md`.

## 1. Structure
7. Only the composition root and rigs import or build an implementation; all other code receives it as a parameter. [structure check: wiring]
8. An API's signatures hold only its own types, types of pure logic and the language's value, collection and stream types; a type that two APIs share is pure logic. The state API is pure: the app-wide state type, the events, the transition and the interface that shows the state and takes events; its implementation holds the state. The state type is never in pure logic or a service or effect API. [structure check: import direction, pure kind]
9. A service does not import the state kind. An effect's implementation may: it turns state changes into calls and results into events. Logic worth reusing sits in a service or in pure logic. [structure check: import direction]

Rules 10 to 12: `conventions.md`.

13. On a hot path an API passes primitives or existing objects: the boundary allocates nothing.

## 2. Placing: what a thing does decides its kind

| It… | Goes to the kind for |
|---|---|
| holds state that other blocks read or change | state, behind an API (rule 1.8): one owner per piece of state |
| starts a side effect because an event or a state change happened | effects, behind an API |

## 5. Across all blocks
2. **A tunable**, a value a person may want to set or tune easily, lives in the project's one central config place, as typed code of the project's language, not a data file by default.
   - A block states the shape of the config it needs as a type in its API and cannot tell where the values come from: the central code, the central state or a file. How they reach it: `architecture-code-rules.md` rule 7.
   - A value used across languages or by the build is generated from one source.
