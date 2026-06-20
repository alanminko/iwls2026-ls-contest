## Problems and Results of IWLS 2026 Programming Contest

This repository contains the benchmarks of the [IWLS 2026](https://www.iwls.org/)
Programming Contest, the circuits produced by the participants, the evaluation
script, and the final contest results.

The goal of the contest was to synthesize
[AIGs](https://en.wikipedia.org/wiki/And-inverter_graph) in
[binary AIGER format](http://fmv.jku.at/aiger/) for 100 completely-specified
multi-output Boolean functions represented using truth tables. Unlike previous
years, the 2026 contest evaluated a delay/area Pareto trade-off rather than a
single best circuit per benchmark. The two optimization objectives were:

- **Area**: number of internal two-input AND nodes.
- **Delay**: number of logic levels.

For detailed rules and evaluation criteria, please refer to this year's
[contest description](IWLS_2026_Programming_Contest.pdf).

The contest was organized by Alan Mishchenko and Attila Jurecska
(IWLS 2026 Contest Chairs).

---

### Benchmarks

The [benchmarks](benchmarks/truth) available in this repository include 100
truth tables, named `ex200.truth` through `ex299.truth`. They are also
available as one compressed archive:

- [iwls2026_truth_tables.tar.gz](benchmarks/iwls2026_truth_tables.tar.gz)

The high-level descriptions of the benchmarks are not disclosed because this is
a logic-synthesis competition and the participants are encouraged to develop
optimization methods that are broadly applicable rather than tailored to known
circuits.

---

### Evaluation

Submitted AIGs were checked for functional equivalence against the corresponding
truth table using [ABC](https://github.com/berkeley-abc/abc). Functionally
incorrect AIGs were discarded. Correct submissions were Pareto-pruned within
each team. The union of all team-local Pareto sets was then Pareto-pruned again
to form the virtual best solver (VBS).

The evaluation script is available here:

- [score_iwls2026.py](score_iwls2026.py)

To reproduce the scores, unpack the benchmark truth tables and participant
submission archives into the layout expected by the scoring script:

```text
<root>/
  truth/
    ex200.truth ... ex299.truth
  cuhk/
    ex2NN_LLL.aig ...
  freiburg/
    ex2NN_LLL.aig ...
  ...
```

Then make sure ABC is available on `$PATH` and run:

```bash
python3 score_iwls2026.py --root . --workers 8 --timeout 60
```

The script writes `scores.csv`, creates a `VBS/` directory, and moves files
that fail validation into per-team `buggy/` or `misnamed/` subdirectories.
When reproducing from the public archives, leave HKUST's
`functionally_incorrect/` subdirectory nested inside the HKUST directory; the
scorer considers only top-level `.aig` files, so these already-excluded files
are preserved for reference but are not scored again.

The complete score table and scoring report are available here:

- [scores.csv](results/scores.csv)
- [evaluation_notes.md](results/evaluation_notes.md)
- [scoring_report.md](results/scoring_report.md)
- [pareto_tables](results/pareto_tables)
- [pareto_tables.tar.gz](results/pareto_tables.tar.gz)
- [pareto_plots](results/pareto_plots)
- [pareto_plots.tar.gz](results/pareto_plots.tar.gz)

The virtual best solver (VBS) Pareto-frontier AIGs used for evaluation are
available as a compressed archive:

- [virtual_best_solver.tar.gz](virtual_best_solver.tar.gz)

The [Pareto frontier tables](results/pareto_tables) give one text table per
benchmark. Each table lists the VBS delay levels and the exact-level participant
Pareto entries at those levels. The same tables are also available as one
downloadable archive, [pareto_tables.tar.gz](results/pareto_tables.tar.gz).

The [Pareto frontier plots](results/pareto_plots) visualize the same data as
PNG images, with area on the x-axis and delay on the y-axis. They are also
available as [pareto_plots.tar.gz](results/pareto_plots.tar.gz).

---

### Final Standings

`AIGs` is the number of correct team-local Pareto AIGs after validation and
per-team Pareto pruning. `L_min` and `L_max` are the average minimum and maximum
correct submitted level per testcase. `N_ave` is the average AND-node count over
correct AIGs. `Score` is the final contest score.

| Rank | Team | AIGs | L_min | L_max | N_ave | Score |
|---:|---|---:|---:|---:|---:|---:|
| 1 | JetBrains / NUP / EPFL / MBZUAI | 1935 | 12.9 | 70.2 | 3912.4 | 90.2396 |
| 2 | National Tsing Hua University / CUHK | 1754 | 13.2 | 40.4 | 3057.4 | 74.5007 |
| 3 | University of Freiburg | 668 | 13.8 | 28.0 | 4661.8 | 65.4952 |
| 4 | ALCom Lab, National Taiwan University | 1269 | 13.7 | 37.8 | 3356.3 | 61.3668 |
| 5 | Ningbo University | 668 | 13.5 | 23.9 | 9493.1 | 53.9156 |
| 6 | UCLA | 1052 | 13.4 | 39.2 | 6324.6 | 48.9431 |
| 7 | AIR, Tsinghua University | 742 | 14.2 | 31.7 | 3810.8 | 44.6263 |
| 8 | Shanghai Jiao Tong University (S. Liu) | 728 | 13.2 | 26.9 | 5571.6 | 39.5174 |
| 9 | Chinese University of Hong Kong | 708 | 14.3 | 24.5 | 7356.0 | 35.1767 |
| 10 | HKUST (GZ) | 565 | 14.4 | 24.2 | 8512.3 | 23.2751 |
| 11 | Shanghai Jiao Tong University (Y. Huang) | 213 | 14.9 | 16.3 | 11799.6 | 21.9820 |
| 12 | LIX, Ecole Polytechnique | 233 | 20.5 | 22.0 | 21291.1 | 7.6552 |

For HKUST, `L_min` and `L_max` are averaged over 90 benchmarks because 10
benchmarks had no correct HKUST AIG after validation.

Please refer to the
[results presentation](IWLS_2026_Contest_Presentation.pdf) for more details.

---

### Submissions

With the participants' permission, the circuits submitted to the contest can be
found here:

- [submissions](submissions)

The public submission archives were generated from the unzipped AIG files used
for scoring. They are not the original submitted zip files. Each archive
contains the functionally correct AIGs for one participant. The HKUST archive
also contains a `functionally_incorrect/` subdirectory with submitted AIGs that
did not pass equivalence checking and were excluded from scoring.

| Archive | Team |
|---|---|
| [cuhk.tar.gz](submissions/cuhk.tar.gz) | Chinese University of Hong Kong |
| [freiburg.tar.gz](submissions/freiburg.tar.gz) | University of Freiburg |
| [hkust.tar.gz](submissions/hkust.tar.gz) | HKUST (GZ) |
| [lix.tar.gz](submissions/lix.tar.gz) | LIX, Ecole Polytechnique |
| [ningbo.tar.gz](submissions/ningbo.tar.gz) | Ningbo University |
| [nthu.tar.gz](submissions/nthu.tar.gz) | National Tsing Hua University / CUHK |
| [ntu.tar.gz](submissions/ntu.tar.gz) | ALCom Lab, National Taiwan University |
| [nup.tar.gz](submissions/nup.tar.gz) | JetBrains / NUP / EPFL / MBZUAI |
| [sjtu1.tar.gz](submissions/sjtu1.tar.gz) | Shanghai Jiao Tong University (S. Liu) |
| [sjtu2.tar.gz](submissions/sjtu2.tar.gz) | Shanghai Jiao Tong University (Y. Huang) |
| [thu.tar.gz](submissions/thu.tar.gz) | AIR, Tsinghua University |
| [ucla.tar.gz](submissions/ucla.tar.gz) | UCLA |

---

### Winners

Congratulations to the winners:

1. JetBrains / NUP / EPFL / MBZUAI
2. National Tsing Hua University / CUHK
3. University of Freiburg

Winner presentations can be found here:

- [Team NUP](presentations/IWLS_2026_Contest_Presentation_Team_NUP.pdf)
- [Team NTHU/CUHK](presentations/IWLS_2026_Contest_Presentation_Team_NTHU_CUHK.pdf)
- [Team Freiburg](presentations/IWLS_2026_Contest_Presentation_Team_Freiburg.pdf)

---
