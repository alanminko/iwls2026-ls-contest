# IWLS 2026 Submission Scoring Report

Generated from the original IWLS 2026 scoring workspace on 2026-05-24.

## Summary

The contest description and `score_iwls2026.py` agree on the main evaluation flow:

1. Teams submit binary AIGER `.aig` files named `ex2NN_LLL.aig`.
2. Each AIG is checked against `truth/ex2NN.truth` using ABC.
3. ABC recomputes area and delay; the filename delay field must match the computed level count.
4. Each team's points are Pareto-pruned by `(level, area)`.
5. The union of all team Pareto sets is Pareto-pruned again to form the virtual best solver (VBS).
6. Teams are scored delay-by-delay against the VBS and averaged across all 100 benchmarks.

The script makes sense for this directory and produced a complete result. The main caveats are:

- The script passes paths into ABC without shell-style quoting inside the ABC command string. This works here because the root and participant subdirectory names used by the scorer have no spaces, but it would be fragile if the scoring root or team subdirectories contained spaces.
- The script mutates an expanded scoring tree: failed or undecided equivalence checks are moved to `<team>/buggy/`, and level/name problems are moved to `<team>/misnamed/`.
- The public repository stores participant submissions as `*.tar.gz` archives. To reproduce the published scores, unpack the archives into one directory per participant before running the script.

## Extraction

Each zip file in a participant subdirectory was extracted into that same subdirectory. Archives that contained nested paths were flattened so that the `.aig` files are directly visible to `score_iwls2026.py`, which only scans top-level files in each participant directory.

Pre-extraction archive inspection found only `.aig` files, all with conforming basenames, and no duplicate basenames inside any archive.

| Team subdir | Extracted AIGs | Notes |
|---|---:|---|
| `cuhk` | 708 | flat archive |
| `freiburg` | 668 | flat archive |
| `hkust` | 581 | flat archive |
| `lix` | 233 | archive had nested paths; flattened |
| `ningbo` | 668 | archive had nested paths; flattened |
| `nthu` | 1754 | flat archive |
| `ntu` | 1269 | flat archive |
| `nup` | 1935 | archive had nested paths; flattened |
| `sjtu1` | 728 | flat archive |
| `sjtu2` | 213 | flat archive |
| `thu` | 742 | flat archive |
| `ucla` | 1054 | flat archive |

Total extracted top-level participant AIGs: 10,553.

## Script Steps

### Step 0: Coverage

The script checks for 100 truth tables `truth/ex200.truth` through `truth/ex299.truth`. It then scans each participant directory for top-level `.aig` files matching `ex2NN_LLL.aig` and reports how many benchmarks each team covers.

Result: all 100 truth tables were present, and all 12 participant subdirectories covered 100/100 benchmarks before validation.

### Steps 1 and 2: Equivalence, Stats, and Naming

For each conforming top-level `.aig`, the script runs ABC equivalence:

```text
abc -c "read_truth -xf <truth>; st; &get; &cec -t <file.aig>"
```

If ABC reports not equivalent, or if the result is undecided/timeout, the file is moved to `<team>/buggy/`.

For files that pass equivalence, the script runs:

```text
abc -c "read_aiger <file.aig>; print_stats"
```

It parses `and = N` as area and `lev = M` as delay. If `M` does not match the `LLL` field in the filename, the file is moved to `<team>/misnamed/`. Otherwise the point `(level, area, path)` is kept for scoring.

Run settings:

- Command: `python3 score_iwls2026.py --root . --workers 8 --timeout 60`
- ABC: `/usr/local/bin/abc`
- Python: 3.12.3
- Verification/stat collection elapsed time: 1418.8 seconds

Validation summary:

| Team | Valid | Buggy | Misnamed |
|---|---:|---:|---:|
| `cuhk` | 708 | 0 | 0 |
| `freiburg` | 668 | 0 | 0 |
| `hkust` | 565 | 16 | 0 |
| `lix` | 233 | 0 | 0 |
| `ningbo` | 668 | 0 | 0 |
| `nthu` | 1754 | 0 | 0 |
| `ntu` | 1269 | 0 | 0 |
| `nup` | 1935 | 0 | 0 |
| `sjtu1` | 728 | 0 | 0 |
| `sjtu2` | 213 | 0 | 0 |
| `thu` | 742 | 0 | 0 |
| `ucla` | 1054 | 0 | 0 |

HKUST files moved to `hkust/buggy/`:

- `ex204_018.aig`
- `ex206_000.aig`
- `ex209_004.aig`
- `ex210_004.aig`
- `ex219_022.aig`
- `ex219_024.aig`
- `ex223_020.aig`
- `ex223_021.aig`
- `ex225_021.aig`
- `ex225_022.aig`
- `ex226_016.aig`
- `ex255_004.aig`
- `ex259_017.aig`
- `ex259_019.aig`
- `ex260_002.aig`
- `ex261_011.aig`

No misnamed files were found.

### Step 3: VBS

The script first Pareto-prunes each team's valid points per benchmark. A point is dominated if another same-team point has no worse level and no worse area, with at least one strict improvement.

It then unions the team Pareto sets per benchmark, Pareto-prunes the union, and copies the surviving global Pareto AIGs into top-level `VBS/`.

Result:

- VBS coverage: 100/100 benchmarks
- VBS files copied: 2186
- VBS frontier size: min 2, median 17, max 78

### Step 4: Scores

For each benchmark and each VBS delay value `L`, the script finds the team's best area among team Pareto points with level `<= L`. If no such point exists, the team receives 0 for that delay. Otherwise:

```text
score(L) = floor(100 * VBS_area_at_L / team_best_area_with_level_<=L)
```

The per-benchmark score is the average across VBS delay values. The final team score is the average across all 100 benchmarks.

The script wrote `scores.csv`.

### Step 5: Ranking

Final ranking:

Here `AIGs` is the number of correct team-local Pareto points after validation and per-team Pareto pruning, summed over all benchmarks. `L_min` is the average, across benchmarks with at least one correct AIG for that team, of the minimum correct submitted level for that benchmark. `L_max` is the corresponding average of the maximum correct submitted level. `N_ave` is the average AIGER AND-node count over correct AIGs only.

| Rank | Team | AIGs | L_min | L_max | N_ave | Final score |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `nup` | 1935 | 12.9 | 70.2 | 3912.4 | 90.2396 |
| 2 | `nthu` | 1754 | 13.2 | 40.4 | 3057.4 | 74.5007 |
| 3 | `freiburg` | 668 | 13.8 | 28.0 | 4661.8 | 65.4952 |
| 4 | `ntu` | 1269 | 13.7 | 37.8 | 3356.3 | 61.3668 |
| 5 | `ningbo` | 668 | 13.5 | 23.9 | 9493.1 | 53.9156 |
| 6 | `ucla` | 1052 | 13.4 | 39.2 | 6324.6 | 48.9431 |
| 7 | `thu` | 742 | 14.2 | 31.7 | 3810.8 | 44.6263 |
| 8 | `sjtu1` | 728 | 13.2 | 26.9 | 5571.6 | 39.5174 |
| 9 | `cuhk` | 708 | 14.3 | 24.5 | 7356.0 | 35.1767 |
| 10 | `hkust` | 565 | 14.4 | 24.2 | 8512.3 | 23.2751 |
| 11 | `sjtu2` | 213 | 14.9 | 16.3 | 11799.6 | 21.9820 |
| 12 | `lix` | 233 | 20.5 | 22.0 | 21291.1 | 7.6552 |

HKUST has no correct AIG remaining for 10 benchmarks after validation: `ex206`, `ex209`, `ex210`, `ex223`, `ex225`, `ex226`, `ex255`, `ex259`, `ex260`, and `ex261`. Its `L_min` and `L_max` averages are therefore over the 90 benchmarks with at least one correct AIG.

## Files Produced or Modified in the Original Scoring Run

- Extracted participant `.aig` files into each team subdirectory.
- Moved 16 HKUST failed-equivalence files into `hkust/buggy/`.
- Created `VBS/` with 2186 global Pareto AIGs.
- Created `scores.csv`.
- Created this scoring report.
