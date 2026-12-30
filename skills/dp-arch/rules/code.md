# Code conventions for every language

Read with `design.md`, whose first two paragraphs and fixed rule numbers hold here: these lines were part of it until the split.

## Code conventions
Their gates hold these, never review. What no gate reports, a whole rule or the part its gate does not see, is held by nothing: the line only guides the coder.

**3. No null or undefined in own code.** [compiler, linter or lint]
   - Own data types, state and signatures hold no nullable type; a private function and a local value count too.
   - A value that can be missing: first remove the absence (a default, an empty list, a start value); else name it as a case where it is missing: a selection is `NothingChosen` or `Chosen(item)`, a load is `Loading`, `Ready(data)` or `Failed(reason)`. The item's own type gets no such case.
   - A failure is a named case that carries its reason.
   - No sentinel value (`-1`, an empty id) stands in for absence, except a named one on a hot path where a wrapper would allocate. An empty text or list is a value where empty and missing mean the same.
   - A nullable value from a platform or library is converted to a named case where it enters.
   - A UI component may mirror its framework's optional slot or callback parameter.

**5. User-visible text** comes only from resources, by key; code and data carry keys. Log, trace and developer text is not user-visible. Skipped in a project without UI. [linter or lint]

**6. No literal with a meaning in logic.** An implementation constant is named in the file of its only user; a tunable: rule 7. [compiler or linter]
