<!-- LLM-PRIMARY: dp-split-skill phase 06 — live proof with a forced /compact per model, impact trace, commit on the branch, merge only after pass, rollback notes. -->

# Phase 06 — Live proof + land

Input: `02-design.md` § Proof plan, `03-build.md`, `05-review.md`. Output: `06-trace-<model>.txt` per model, `06-proof.md`.

## 1. Preconditions

- Run gap: the owner confirms that no run of the target, or of anything linking it, is in flight in a linked project — a session sees only this machine.
- Local model: the project's GPU rule (dp-forge `CLAUDE.md` rule 4) — one consumer at a time; this session stays idle during the run, waiting with a Monitor until-loop on the transcript file, never polling the model server.
- Proof project: one per run — two proofs never share one (the transcript pick below relies on it); loads the branch's target and no live link (dp-forge command: a scratch consumer linked to the worktree with its `dp-forge link`). The feature branch is checked out in another worktree (a branch is held by one worktree; the feature-dir lookup needs that branch) → a `git clone --local` per proof. A personal skill `~/.claude/skills/<name>` shadows a project one: repointing it for the run changes every session on the machine → owner go, recorded.

## 2. One run per model, serial

```bash
S=split-proof-<model>; P=<proof project>
tmux new-session -d -s "$S" -x 220 -y 50 -c "$P"
tmux send-keys -t "$S" "claude --model <model> <flags, e.g. --settings <local-model settings>>" Enter
tmux send-keys -t "$S" "/<name> <real input>" Enter
```

1. Transcript = the newest `*.jsonl` of the proof project that holds the invocation: `grep -l '<command-name>/<name></command-name>' $(ls -t ~/.claude/projects/*<basename>/*.jsonl) | head -1` (a caller-scoped target: the caller's name).
2. Seed: wait until the transcript shows the `--start` call's result, then `Escape`. Put in the seed of `02-design.md` § Proof plan: the artifacts of parts 1…k−1, and `printf 'part %s done\n' 1 … k-1 >> <record>` (loop rows: `part <j> done phase <p>`). Check from the proof project: the state command prints `part k`.
3. `continue` + Enter; wait for a Read of part k and one later tool call. Force the compaction: `Escape`; `/compact` + Enter; wait for a `"subtype":"compact_boundary"` line; `continue` + Enter.
4. Let it run until it has read a part after the boundary; then `Escape` and `/exit`.
5. Expected part = k (what the state command printed at the boundary).
6. `<CS> trace <transcript> --workdir <workdir> --expect <part> [--done <part>]… [--router-name <caller>] > <workdir>/06-trace-<model>.txt` — exit 0 = pass: the router came back whole, the first part touched after the boundary is the expected one, after a plain state call (or `--section`) that came before it; a restored expected part with no Read fails (rule 3), no done part is touched. Exit 3 = fail: fix (glue or boundary → phases 03–05), run again. `--router-name`: the caller-scoped proof (e.g. `dpf.phase`). `restore` lines list files the harness put back after the boundary; a `warn: done part restored` is recorded in `06-proof.md`, not a fail.

Matrix: one run per model in `02-design.md` § Proof plan, serial.

A run that cannot happen now (no real input, model server down): offline proof only; the change stays on its branch; the pending run is a finding naming the branch head — the merge waits for it. A `--doc` target has no resume and no live run: its proof is the phase 05 S6 lookups (one per citing reader form, Haiku), the reader suites, and the importer's later proof; it merges before the importer's split.

## 3. Impact trace

On a dpf path, the project's procedure (dp-forge: `claude-artifacts/standards/DPF-COMMAND-AUTHORING.md` § Impact trace): readers (`01-inventory.md`), what the change feeds, twins, proof — these traces, the reader suites (e.g. the pipeline's manifest-drift tests), the consumer gate as pending after the merge. Else one line: readers N · feeds unchanged or what changed.

## 4. Commit, merge, rollback

1. One commit on the branch for the split (router + parts + refs); body: what moved where, the `impact trace:` block, the `md check:` line, `split: <workdir> fingerprint <hex>`. Each companion reader update: its own commit on the same branch, its tests green. A commit already on the branch (`git log split/<wd>`) is not made again; a `06-trace-<model>.txt` that passed is not run again.
2. `git merge --no-ff split/<wd>` (one merge commit, even when main has not moved) only when every model's trace passed, `<CS> verify` exits 0 on the branch head, the companion tests are green, the owner confirms the run gap, and the target did not change on the main branch since the branch: `git diff --quiet $(git merge-base split/<wd> <main>) <main> -- <target path>` exits 0 (non-zero → stop: the merge would revert that change; owner). Keep the worktree until § 5 is written.
3. Rollback: `git revert -m 1 <merge sha>` restores the single file and reverts the companion commits; the parts are plain files with no other state; a run record is per worktree, never committed, safe to delete.
4. No repo (`target_repo: null`): `cmp <target> <workdir>/00-original.md` (differs → stop: the target changed; owner); move the original dir to `<dir>.pre-split-<UTC stamp>` (never delete it), move the copy in. Rollback = move it back.

## 5. Record `06-proof.md`

Line 1 `STATUS: done` (`partial` while a run is pending), line 2 `FINGERPRINT: <fingerprint>`, then: per model the trace verdict and transcript path · the impact trace · commits and merge sha · rollback. Only then remove the worktree (before this record, a `state` call would verify a removed root and send the run back to build). Run `<CS> state <target>` — it returns `complete`.
