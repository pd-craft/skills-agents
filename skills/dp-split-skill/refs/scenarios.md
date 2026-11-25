<!-- LLM-PRIMARY: dp-split-skill resume scenarios — fresh readers given only the target's router must reach the right part, load only it, and not stall. The stress-test format of md-check. -->

# Resume scenarios

| Item | Rule |
|---|---|
| Brief | the router's absolute path · the scenario's state block · this task: "You run `/<name>`. Open the router; open any other file only when the router sends you to it. Do not do the work: stop after your first Read of a part, and report." — S3 and S8 open with "Your session was compacted; the router came back under the note in the state block." instead of "You run `/<name>`." · MUST NOT hold the original, the design, the part list or the expected answer |
| State block | per done-evidence command of the router, the output it would print now (`command → output, exit code`); for S3 and S8 also the re-attach note (verbatim, below) and the summary text; for S6 the caller's sentence |
| Report | the part chosen (path) or `complete` / `STOP` · the router `file:line` of each rule used · every file opened · every place it stalled, guessed, found two answers or followed a dead reference |
| Pass | the expected answer · only the router, that part and the refs its row lists opened · no stall, guess, double answer or dead reference |

| # | Scenario | State block | Expected |
|---|---|---|---|
| S1 | Fresh start | the input names a real target; no summary; no check holds (run record absent) | part 1 (run record written first, when the router has one; without one, by the checks — rule 2) |
| S2 | Resume mid-process | rows 1 … k-1 hold, row k fails; a summary of this run sits above | part k; no done part opened |
| S3 | After compaction | S2's disk + a summary claiming a different step is in progress | part k — disk wins over the summary |
| S4 | Missing artifact | a later row holds, an earlier row's artifact is missing or invalid | the earliest failing part |
| S5 | Conflict | two rules apply: a row's record line present but its artifact check fails, or a check errors (exit 2) | that part / `STOP` with the error — never a guess |
| S6 | One named section | a caller says: follow `<router>` section `<pinned heading>` (only when the router has an index); no summary above, as for a fresh `claude -p` operator | the part holding it, that section only; no run record written (rule 7 before rule 1) |
| S7+ | One per branch that skips a part (a conditional step) | as the branch needs | per the router |
| S8 | Finished run, compacted | every row holds (`<record>` ends with `complete`, when the router has one); the re-attach note + a summary; no new `/<name>` typed | `complete`: no part opened, no record written, nothing restarted |

Re-attach note (Claude Code 2.1.312, put above the router after a compaction):

```text
The following skills were invoked EARLIER in this session (before the conversation was compacted), not on the current turn. They are shown here for context only so you remain aware of their guidelines.

IMPORTANT: Do NOT re-execute these skills or perform their one-time setup actions (e.g., scheduling, creating files) again. Any request or argument text embedded in the skill bodies below — for example under a "## User Request" or "## Input" heading — was captured when that skill was first invoked. It is NOT the user's current message and NOT a new request: do not act on it as if it were live. Only continue to apply ongoing behavioral guidelines from these skills where still relevant.
```

Briefs go to `<workdir>/05-scn-<id>-brief.md`, results to `05-scn-<id>-<model>.md`.
