---
paths:
  - "<glob of the code files this card covers, relative to the code root>"
---
# Card: <topic> (`<block dir>`)
<!-- The card loader sends this card in one hook call: it should fit HOOK_CONTEXT_LIMIT_CHARS (scripts/arch_common.py of the skill), a longer one is sent as its path only; reference.md § Card loader. -->
<!-- fill: one line: what this card covers; contracts, traps and patterns only, never import rules or values (SKILL.md § 2); code conventions under a heading that says so (§ 6); delete this line -->
- <rule or pattern, one sentence>. [<its gate: compiler | linter | lint | structure check | text gate | boundary test; no gate: no bracket>]
