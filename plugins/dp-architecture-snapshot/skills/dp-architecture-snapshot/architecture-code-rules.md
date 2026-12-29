# Code rules of the architecture with a store, effects and a functional core

Read with `code-rules.md`, whose first two paragraphs and fixed rule numbers hold here: these lines were part of it until the split.

## Design rules
Planning decides how these apply; where the plan is silent, the coder follows them. Review checks every one, with or without a bracket.

**1. Functional core.** Logic is pure functions over immutable data; every changing input is a parameter, time and random values too. Side effects live only in the kinds made for them. [structure check: pure kind, text gate; compiler or linter]
   - Side effects sit only at the two ends of a flow. Between the ends there are values only.
   - Pure code takes values, never a service, and returns values: the result, a text key, the description of an effect. An end performs it.
   - What pure code needs from outside is read at an end and passed in as a value. A service is handed on only where the value cannot be read ahead: as an explicit parameter down to the end that uses it, never a global, a singleton or a locator.

**2. One-way data flow.** Event, pure transition, new state, then views and effects. Views and effects never change state; an effect's result comes back as a new event. An app with state keeps it in a store; a request–response service has the same shape per request and needs no store; code without state or effects needs only rule 1.

**7. Switches and tunables come from the wiring.**
   - A feature switch is read once there, which picks the implementation; a block holds no switch. What rule 4 asks to test is tested with it on and off.
   - A tunable reaches a block as a parameter or as the config type of its API. A block never reads the central config place, and never fetches a tunable per event on a hot path.

**8. Trace and measure points** sit at boundaries (event in, state transition, effect start and end, port call), never inside pure code, and cost nothing on a hot path when off.
