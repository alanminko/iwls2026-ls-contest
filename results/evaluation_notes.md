## Notes on Evaluation

This note summarizes how the public results in this repository were produced.
For the authoritative implementation, see
[score_iwls2026.py](../score_iwls2026.py).

The public repository stores participant submissions as `*.tar.gz` archives.
To rerun the scorer, unpack these archives into one directory per participant,
unpack the truth-table archive as `truth/`, ensure ABC is available on `$PATH`,
and run:

```bash
python3 score_iwls2026.py --root . --workers 8 --timeout 60
```

The scorer expects expanded participant directories, not the archived public
layout directly.

A reproduction run from the public archives was performed with the command
above. The reproduced `scores.csv` matched the published
[scores.csv](scores.csv) exactly. In this public-archive layout, HKUST's
functionally incorrect files remain nested under `functionally_incorrect/`, so
they are ignored by the scorer's top-level `.aig` discovery and do not appear as
new `buggy/` files in the rerun.

### Inputs

- The benchmark set contains 100 truth tables, `ex200.truth` through
  `ex299.truth`.
- Each team submitted AIGs in binary AIGER format using the required
  `ex2NN_LLL.aig` naming convention.
- `LLL` is the claimed AIG logic level count.

### Validation

Each submitted AIG was checked against the corresponding truth table using ABC:

```text
read_truth -xf <truth>; st; &get; &cec -t <file.aig>
```

Functionally incorrect AIGs were excluded from scoring. The public submission
archives in [submissions](../submissions) contain the functionally correct AIGs.
The HKUST archive also contains a `functionally_incorrect/` subdirectory with
16 submitted AIGs that did not pass equivalence checking. No other team had a
functionally incorrect AIG in this scoring run.

### Area and Delay

For each functionally correct AIG, ABC was used to recompute area and delay:

```text
read_aiger <file.aig>; print_stats
```

The `and = N` field was used as area. The `lev = M` field was used as delay.
If the computed level did not match the `LLL` field in the filename, the file
would have been excluded as misnamed. No misnamed files were found.

### Pareto Filtering

Correct AIGs were Pareto-pruned within each team's submission. A point
`(level, area)` is dominated if another point from the same team has no larger
level and no larger area, with at least one strict improvement.

The virtual best solver (VBS) was then computed by taking the union of all
team-local Pareto sets for each benchmark and Pareto-pruning the union again.
The resulting VBS AIGs are available in
[virtual_best_solver.tar.gz](../virtual_best_solver.tar.gz).

For easier inspection, [pareto_tables](pareto_tables) contains one text table
per benchmark. Each row is a delay level from the benchmark's VBS Pareto
frontier. The participant columns contain AIG AND-node counts for exact-level
team-local Pareto entries at that delay; a blank entry means the participant
does not have a Pareto point exactly at that VBS delay. These tables are meant
to show the frontier data directly. The scoring rule still uses the best
participant area with level `<= L`, as described below.

The same frontier data is visualized in [pareto_plots](pareto_plots), with
area on the x-axis and delay on the y-axis. The VBS frontier is drawn in black.

### Scoring

Scoring is performed delay by delay against the VBS.

For one VBS delay value `L`, the participant's best eligible area is the
smallest area among that participant's Pareto points with level `<= L`. If the
participant has no eligible point, the score at that delay is 0. Otherwise the
per-delay score is an integer:

```text
floor(100 * VBS_area_at_L / participant_best_area_at_level_<=L)
```

The per-benchmark score is the floating-point average of the integer per-delay
scores over all VBS delay values for that benchmark.

The final score is the floating-point average of the 100 per-benchmark scores.

### Public Submission Archives

The `*.tar.gz` files in [submissions](../submissions) were generated from the
unzipped submission directories used in the scoring run. They are not the
original submitted zip files. This keeps the public repository compact while
preserving the exact AIG files considered by the evaluation.

For HKUST, the archive contains correct AIGs at the archive root and the
functionally incorrect AIGs in `functionally_incorrect/`.
