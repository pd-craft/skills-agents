# Code rules for every language

A language card brings these to whoever writes the code and gives their form in that language; planning and review read them too. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, which reports a break by itself once the project has turned it on: a part of the structure check; "compiler" or "linter", whose setting is in the language profile's presets; or "lint", a pattern that mode `lint` of the check runs. A gate sees only a part of a rule: review checks every rule, with or without a bracket.

An **end** of a flow is where input enters (the boundary) or output leaves (rendering, a port: an API in front of IO, the platform or another system). The **wiring** is the one place that builds implementations and hands them out.

## Design rules
Planning decides these and review checks them; a gate sees only a part.

1. **Functional core.** Logic is pure functions over immutable data; every changing input is a parameter, time and random values too. Side effects live only in the kinds made for them. [structure check: pure kind, text gate; compiler, linter or lint]
   - Side effects sit only at the two ends of a flow. Between the ends there are values only.
   - Pure code takes values, never a service, and returns values: the result, a text key, the description of an effect. An end performs it.
   - What pure code needs from outside is read at an end and passed in as a value. A service is handed on only where the value cannot be read ahead: as an explicit parameter down to the end that uses it, never a global, a singleton or a locator.
2. **One-way data flow.** Event, pure transition, new state, then views and effects. Views and effects never change state; an effect's result comes back as a new event. An app with state keeps it in a store; a request–response service has the same shape per request and needs no store; code without state or effects needs only rule 1.
4. **Tests only where they protect, through the public surface.**
   - A test calls what other blocks call: a block's API, or the public functions of pure code. Nothing inside a block is tested on its own.
   - Worth a test: pure logic that decides or computes; the contract of an API or a port; a limit that nothing else checks (a hot path's allocation); a fixed bug, its failing test first.
   - No test for glue, wiring, layout, a plain accessor or a design value (a colour, a size, a duration). No test count and no coverage figure is a goal.
   - Each test has a case that fails on a wrong value.
   - Pure code is tested by input and output, with nothing replaced.
   - A test replaces only a block's API or a port at an end, by a fake or a mocking library, one way per project. A test that must replace anything else shows a side effect in the wrong place: move it to an end.
   - A fake that the tests of several blocks share passes the port's contract tests, as the real implementation does; one that a single block's tests use needs none.
   - Integration is tested only at the wiring or in a rig, a named test set-up that wires real implementations.
7. **Switches and tunables come from the wiring.**
   - A feature switch is read once there, which picks the implementation; a block holds no switch. What rule 4 asks to test is tested with it on and off.
   - A tunable reaches a block as a parameter or as the config type of its API. A block never reads the central config place, and never fetches a tunable per event on a hot path.
8. **Trace and measure points** sit at boundaries (event in, state transition, effect start and end, port call), never inside pure code, and cost nothing on a hot path when off.

## Code conventions
How a line or a type is written; held by their gates, never by review.

3. **No null or undefined in own code, own data types first.** [compiler, linter or lint]
   - Own data types, state and API signatures hold no nullable type.
   - Absence and failure are named cases of a type.
   - No sentinel value (`-1`, an empty text) stands in for null or absence, except a named one on a hot path where a wrapper would allocate.
   - A nullable value from a platform or library is converted to a named case where it enters.
   - A UI component may mirror its framework's optional slot or callback parameter.
5. **User-visible text** comes only from resources, by key; code and data carry keys. Log, trace and developer text is not user-visible. Skipped in a project without UI. [linter or lint]
6. **No literal with a meaning in logic.** An implementation constant is named in the file of its only user; a tunable comes from outside (rule 7). [compiler or linter]
