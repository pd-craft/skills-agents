# Code rules for every language

A language card brings these to whoever writes the code and gives their form in that language; planning and review read them too. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, which reports a break by itself once the project has turned it on: a part of the structure check; "compiler" or "linter", whose setting is in the language profile's presets; or "lint", a pattern that mode `lint` of the check runs. Rule numbers are fixed, because other files cite them; they do not follow the order.

An **end** of a flow is where input enters (the boundary) or output leaves (rendering, a port: an API in front of IO, the platform or another system). The **wiring** is the one place that builds implementations and hands them out.

## Design rules
Planning decides how these apply; where the plan is silent, the coder follows them. Review checks every one, with or without a bracket.

**1. Functional core.** Logic is pure functions over immutable data; every changing input is a parameter, time and random values too. Side effects live only in the kinds made for them. [structure check: pure kind, text gate; compiler or linter]
   - Side effects sit only at the two ends of a flow. Between the ends there are values only.
   - Pure code takes values, never a service, and returns values: the result, a text key, the description of an effect. An end performs it.
   - What pure code needs from outside is read at an end and passed in as a value. A service is handed on only where the value cannot be read ahead: as an explicit parameter down to the end that uses it, never a global, a singleton or a locator.

**2. One-way data flow.** Event, pure transition, new state, then views and effects. Views and effects never change state; an effect's result comes back as a new event. An app with state keeps it in a store; a request–response service has the same shape per request and needs no store; code without state or effects needs only rule 1.

**4. Tests only where they protect, through the public surface.**
   - A test calls what other blocks call: a block's API, or a function that a block of pure logic offers. Nothing inside a block is tested on its own; a pure helper inside a service is covered through the service's API.
   - Gets a test, and review raises its absence: pure logic that decides or computes; what an API or a port promises beyond passing a call on; a limit that nothing else checks (a hot path's allocation); a fixed bug, its failing test first.
   - No test for glue, wiring, layout, a plain accessor or a design value (a colour, a size, a duration). No test count and no coverage figure is a goal.
   - Each test has a case that fails on a wrong value.
   - Pure code is tested by input and output, with nothing replaced.
   - A test replaces only a block's API or a port at an end, by a fake or a mocking library, one way per project: the one its tests already use, else a hand-written fake. A test that must replace anything else shows a side effect in the wrong place: move it to an end.
   - A fake that the tests of several blocks share passes the port's contract tests, as the real implementation does; one that a single block's tests use needs none.
   - A test across blocks is written only for what no single block's test can show. It runs on the real wiring or in a rig, a named test set-up that wires real implementations; the wiring itself gets no test.

**7. Switches and tunables come from the wiring.**
   - A feature switch is read once there, which picks the implementation; a block holds no switch. What rule 4 asks to test is tested with it on and off.
   - A tunable reaches a block as a parameter or as the config type of its API. A block never reads the central config place, and never fetches a tunable per event on a hot path.

**8. Trace and measure points** sit at boundaries (event in, state transition, effect start and end, port call), never inside pure code, and cost nothing on a hot path when off.

## Code conventions
Their gates hold these, never review. What no gate reports, a whole rule or the part its gate does not see, is held by nothing: the line only guides the coder.

**3. No null or undefined in own code.** [compiler, linter or lint]
   - Own data types, state and signatures hold no nullable type; a private function and a local value count too.
   - A value that can be missing: first remove the absence (a default, an empty list, a start value); else name it as a case where it is missing: a selection is `None` or `Chosen(item)`, a load is `Loading`, `Ready(data)` or `Failed(reason)`. The item's own type gets no such case.
   - A failure is a named case that carries its reason.
   - No sentinel value (`-1`, an empty id) stands in for absence, except a named one on a hot path where a wrapper would allocate. An empty text or list is a value where empty and missing mean the same.
   - A nullable value from a platform or library is converted to a named case where it enters.
   - A UI component may mirror its framework's optional slot or callback parameter.

**5. User-visible text** comes only from resources, by key; code and data carry keys. Log, trace and developer text is not user-visible. Skipped in a project without UI. [linter or lint]

**6. No literal with a meaning in logic.** An implementation constant is named in the file of its only user; a tunable: rule 7. [compiler or linter]
