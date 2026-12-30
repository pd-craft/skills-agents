# Coverage gate, merge run and report

1. **Coverage gate.** `arch-review.py gate <D>` writes `<D>/gate.txt` and prints, per slice, what no run read. Exit 1: one more run per slice it names, with the brief of the slice runs but the list `<D>/slice-<NN>.todo.tsv` and the result file `<D>/slice-<NN>-2.md`; then the gate once more, whatever it says.
2. **Merge run**, not for an overview. One more run of the agent. Its brief, and nothing more: `<D>`, `merge`, the report path `<R>`, and the plan file as in the slice runs.
3. **Join.** `arch-review.py report <D> <R>` appends every slice result to the report, whole, and prints the findings counted by their head lines. An overview has one slice and no merge run: the call makes the result of slice 00 the report.
4. **Tell the owner**:
   - the report's path: it goes where the project's part says, else `<R>` stays where it is;
   - its `SUMMARY:`;
   - what the coverage gate left unread;
   - a result that step 3 names as not counted, and a sum that differs from the merge run's summary;
   - the highest peak context of the runs, when the project's part names a tool that shows it.

A range or a plan under review: tell also what the commit gate (`arch-check.py gate`) says at its head, from CI or, without one, run once with that head checked out and clean. The review reads the code conventions nowhere else. A failure of mode `lint`, the compiler or the linter is listed apart from the findings; a gate that stopped before them leaves the conventions "not checked".
