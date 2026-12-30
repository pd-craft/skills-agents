# Code rules for every language

A language card brings these to whoever writes the code and gives their form in that language; planning and review read them too. A project's own rule or recorded exception wins over a rule here. The bracket after a rule names its gate, which reports a break by itself once the project has turned it on: a part of the structure check; "compiler", "type checker" or "linter", whose setting is in the language profile's presets; or "lint", a pattern that mode `lint` of the check runs. Rule numbers are fixed, because other files cite them; they do not follow the order.
Rules 1, 2, 7 and 8, the design rules of the architecture with a store, effects and a functional core, are in `design-store.md`; rules 3, 5 and 6, the code conventions, in `code.md`. A language card brings `code.md` too, and `design-store.md` with the rule set `store`.

An **end** of a flow is where input enters (the boundary) or output leaves (rendering, a port: an API in front of IO, the platform or another system). The **wiring** is the one place that builds implementations and hands them out.

## Design rules
Planning decides how these apply; where the plan is silent, the coder follows them. Review checks every one, with or without a bracket.

**4. Tests only where they protect, through the public surface.**
   - A test calls what other blocks call: a block's API, or a function that a block of pure logic offers. Nothing inside a block is tested on its own; a pure helper inside a service is covered through the service's API.
   - Gets a test, and review raises its absence: pure logic that decides or computes; what an API or a port promises beyond passing a call on; a limit that nothing else checks (a hot path's allocation); a fixed bug, its failing test first.
   - No test for glue, wiring, layout, a plain accessor or a design value (a colour, a size, a duration). No test count and no coverage figure is a goal.
   - Each test has a case that fails on a wrong value.
   - Pure code is tested by input and output, with nothing replaced.
   - A test replaces only a block's API or a port at an end, by a fake or a mocking library, one way per project: the one its tests already use, else a hand-written fake. A test that must replace anything else shows a side effect in the wrong place: move it to an end.
   - A fake that the tests of several blocks share passes the port's contract tests, as the real implementation does; one that a single block's tests use needs none.
   - A test across blocks is written only for what no single block's test can show. It runs on the real wiring or in a rig, a named test set-up that wires real implementations; the wiring itself gets no test.
