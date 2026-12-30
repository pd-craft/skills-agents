# Slice runs: one reviewer per slice

You are the caller of the review. You start the runs and read their replies; you open no source file and no result body, and you fix nothing afterwards: findings and decisions go to the owner.

- Every run is the agent `dp-arch-reviewer`. At most two run at once.
- One run per slice that the scope step printed; an overview has slice 00 alone.
- The brief of a run, and nothing more: `<D>`, the slice, its list `<D>/slice-<NN>.tsv`, its result file `<D>/slice-<NN>.md`, and the plan file when a plan's commits are reviewed.
- Never in a brief: a conclusion, an earlier finding or report, a guess at a cause, a word on what to read or skip.
