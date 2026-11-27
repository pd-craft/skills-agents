# The local coder: Qwen 27B or Inkling 2 Mini

One at a time on port 8000, each with one slot; the rows they take: SKILL.md §1. The 27B first, Inkling at the end.

## Qwen 27B

RedHatAI Qwen3.8-27B MXFP4 with the DFlash2 drafter on Sly (status label `sly-27b`), port 8000, started by
`/home/dev/.config/claude/local_vllm_direct/vllm.sh serve|stop|status` (`serve`: server only; `start`: plus a Claude session); or the IQ4 `.rad` on radiance (`rad-27b`,
`/home/dev/work/dp-craft/amd/stack/serve/radiance/start_qwen38_27b_iq4r-l-v4_rad.sh`). Both serve the same name. Free. Agentic coding and usual implementation;
while it is up it takes every SKILL.md §1 row with a local worker (Checkable, Focused, Implementation). Not for web
search (no web tools on the local route), the Opus row or reviews.

- **Speed:** decode 87/96/82 tokens/s at 10k/50k/100k (Ornith: 220/205/175), measured in
  `/home/dev/work/dp-craft/amd/docs/findings/radiance/2026-11-04-1746-ornith15-radiance-vs-sly-35b-27b.md`.
- **One session at a time:** `vllm.sh` runs it with `MAXSEQS=1`; `local.sh` queues a second run.
- **System prompt:** the server's chat template (`dp-sharp`) always adds the `dp` terse prompt, so `local.sh` adds none.
- **Clean session:** no CLAUDE.md or project settings. Put the project's rules that matter into the brief, or pass
  `--append-system-prompt-file <file>` after it.
- **Run:** `cd` into the repo, then `local.sh --model 27b --profile code --out <file> "<brief>"`. The `code` profile
  allows edits, pytest, vitest, tsc, `npm test`, `npm run` and read-only git.
- **Code-writer roles:** `local.sh --model 27b --agent <name> --out <file> "<brief>"` runs the repo's
  `.claude/agents/<name>.md` with its rules and tools: the `code` profile plus LSP and `npx tsx`. Like the retired
  `local-agent.sh`, it loads the project's settings, hooks and CLAUDE.md, and tells the worker not to call `local.sh`
  itself. Pass `--agent` only when that file exists. It needs the project settings: in a clean session
  (`--setting-sources ""`) the repo's agents are "not found" (tested 2026-11-06 in dp-forge).
- **Turns:** 80 by default (`local-agent.sh` had 20); `MAX_TURNS=N` or a trailing `--max-turns N` changes it.
- **Check:** run the tests yourself; treat "all tests pass" in its reply as a claim.

## Inkling 2 Mini

Inkling 2 Mini IQ4R on radiance (status label `rad-inkling`, served name `inkling2-mini-iq4r`, 200k context), started
by `/home/dev/work/dp-craft/amd/stack/serve/radiance/start_inkling2_mini_iq4r_rad.sh serve|stop`. The owner runs it in
the 27B's place (2026-11-27); its quality is under test. Run: `local.sh --model inkling`, the same profiles and
`--agent` as the 27B, one slot.

- **Name its tools:** without the offered tools named in the brief it called `Bash` under the `read` profile, and the
  unparsed call came back as its result text; with them named, the same task passed (smoke test 2026-11-27).
- **Code profile limits:** no `jq`, no `git log`, no LSP; give `git diff --stat <base>..HEAD -- <paths>` and Grep in
  their place.
