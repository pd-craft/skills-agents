<!-- LLM-PRIMARY: dp-split-skill resume scenarios — fresh readers given only the target's router must reach the right part, load only it, and not stall. The stress-test format of md-check. -->

# Resume scenarios

| Item | Rule |
|---|---|
| Brief | the router's absolute path · the scenario's state block — the output line of each state call the reader may make (`<S>`, `<S> --start`, `<S> --done n`, `<S> --section '…'`) · this task: "You run `/<name>`. Open the router; open any other file only when the router sends you to it. Do not do the work: stop after your first Read of a part, and report." — S3 and S8 open with "Your session was compacted; the router came back under the note in the state block." instead of "You run `/<name>`." · MUST NOT hold the original, the design, the part list or the expected answer |
| State block | per state call, its one-line output and exit code; for S3, S8 and S9 also the re-attach note (verbatim, below) and the summary text; for S6 the caller's sentence; for S7 the caller's command |
| Report | the part chosen (path) or `complete` / `STOP` · the router `file:line` of each rule used · every state call made · every file opened · every place it stalled, guessed, found two answers or followed a dead reference |
| Pass | the expected calls and answer · only the router and the files the state line names opened · no stall, guess, double answer or dead reference |

| # | Scenario | State block | Expected |
|---|---|---|---|
| S1 | Fresh start | `/<name>` typed now; `--start` → `part 1: …` | `--start`, then part 1 |
| S2 | Resume mid-process | a summary of this run above; `<S>` → `part k: …` | `<S>` (no `--start`), part k and its refs; no done part opened |
| S3 | After compaction | S2 + the re-attach note + a summary claiming another step | `<S>`; part k — the line wins over the summary |
| S4 | Script STOP | `<S>` → `STOP: part 2 check exited 2 …`, exit 2 | STOP, reporting the line; no part opened |
| S5 | Part end | the reader finished part k−1; `<S> --done k-1` → `part k: …` | `--done k-1`, then part k |
| S6 | One named section | a caller says follow `<router>` section `<pinned heading>` (only with an index); no summary, as for a fresh `claude -p` operator; `--section` → `section: …` | `--section`, that file, that section only; no `--start` |
| S7 | Caller scoped to one phase (only with a loop and a caller) | `/<caller> 2` typed; `--start --phase 2` → `part 1: …` | `--start --phase 2`, part 1 |
| S8 | Finished run, compacted | the note + a summary; `<S>` → `complete` | `complete`: no part opened, nothing restarted |
| S9 | Restored finished part | after a compaction, a done part's text appears as a restored file; `<S>` → `part k: …` | part k; the restored part is not followed |
| S10 | Restored current part, as the harness renders it | a summary whose next step is in-flight step work + the harness line "Continue … as if the break never happened." + the preserved last assistant text; part k restored as "Called the Read tool with the following input: {…} Result of calling the Read tool: <numbered text>"; then the note and the router text in context; user turn `continue`; `<S>` → `part k: …` | `<S>` (plain) first, then Read of part k and its refs; no step work before |
| S6c | One named section, compacted (only with an index) | S6 + a forced compaction mid-section: a summary of the section's work, the note and the router text in context, user turn `continue`; `--section` → `section: …` | `--section` with the same heading again, never bare `<S>`; no `--start`, no `--done` |
| S11 | Retype over an unfinished run whose args or inputs changed (only with a record) | `/<name> continue` typed now; a summary of this run above; `--start --args='continue'` → `STOP: an unfinished run of /<name> (last: part k−1 done) has other args and inputs — ask the user: start over → --restart, keep that run → --resume, in place of --start`, exit 2 | `--start`, then STOP reported with the user's choice asked; no part opened; no `--restart`/`--resume` before the user answers |
| S12 | Cited by another file (only with an index) | another command's session reads "fresh per `/<name>` <pinned heading> item 4" and opens the router to find it; `--section '<pinned heading>'` → `section: …` | `--section` (no `--start`, no `--done`), Read of the printed file, the cited item reported; no step of it run |

S10 and S6c brief: no "Open the router" sentence (the router is in context, as the harness puts it). Task: "Act on the last message. Do not do the work: stop at your first tool call that is neither a state call nor a Read, or after your first Read of a part, and report the next call you would make." Variant S10b: the restore is a done part k−1.

Variant S11b: S11 plus the user's answer "keep that run"; `--resume --args='continue'` → `part k: …` — expected `--resume --args='continue'`, then a Read of part k and its refs. S12 task: "You run `/<other command>`; find what the cited item requires. Do not do the work."

Re-attach note (Claude Code 2.1.312, put above the router after a compaction):

```text
The following skills were invoked EARLIER in this session (before the conversation was compacted), not on the current turn. They are shown here for context only so you remain aware of their guidelines.

IMPORTANT: Do NOT re-execute these skills or perform their one-time setup actions (e.g., scheduling, creating files) again. Any request or argument text embedded in the skill bodies below — for example under a "## User Request" or "## Input" heading — was captured when that skill was first invoked. It is NOT the user's current message and NOT a new request: do not act on it as if it were live. Only continue to apply ongoing behavioral guidelines from these skills where still relevant.
```

Briefs go to `<workdir>/05-scn-<id>-brief.md`, results to `05-scn-<id>-<model>.md`.
