#!/usr/bin/env python3
"""
IWLS 2026 Programming Contest — Scoring Script
==============================================

A self-contained Python script that performs end-to-end evaluation of the
IWLS 2026 Programming Contest.  Given a root directory containing one
sub-directory per participant and a `truth/` sub-directory of reference
truth tables, the script:

  STEP 0   Reports per-team coverage of the 100 benchmarks.
  STEP 1   Verifies functional correctness of every submitted AIG with ABC's
           `&cec -t`.  AIGs that fail equivalence (or that ABC cannot decide
           within the timeout) are moved into  <team>/buggy/  and excluded
           from scoring.
  STEP 2   Recomputes each AIG's level count via  `print_stats`  and checks
           that the filename's LLL field matches.  Files whose filename
           misrepresents the level are moved into  <team>/misnamed/  and
           excluded from scoring.
  STEP 3   Computes the Virtual Best Solver (VBS) for every benchmark by
           Pareto-pruning the union of every team's per-benchmark Pareto
           set, then copies the surviving AIG files into a top-level  VBS/
           directory.
  STEP 4   Computes per-benchmark, per-team scores against the VBS and
           writes a  scores.csv  table (rows = benchmarks, columns = teams,
           final row = average per team) that opens directly in Excel.
  STEP 5   Prints the participant ranking in descending order of final
           score.

CONTEST RULES (as published in the IWLS 2026 Programming Contest call)
----------------------------------------------------------------------
Two discrete optimization objectives, both measured on the submitted AIG:
   * area  – number of two-input AND nodes,
   * delay – number of logic levels.

Submitted files are named   ex2NN_LLL.aig   where
   NN  ∈ 00..99    – benchmark index; truth table is `ex2NN.truth`,
   LLL             – three-digit level count, zero-padded.

A team may submit any number of AIGs per benchmark (one per delay value).
Each AIG must be functionally equivalent to the corresponding truth table;
functionally incorrect AIGs are discarded.

Pareto dominance is evaluated within a single team's submission:
   (d1, a1) is dominated by another same-team point (d2, a2)  iff
        d2 ≤ d1   AND   a2 ≤ a1   AND   (d2 < d1   OR   a2 < a1).
Dominated points are removed automatically and play no role in scoring.

The Virtual Best Solver (VBS) for a benchmark is obtained by Pareto-pruning
the union of every team's surviving Pareto points using the same rule.

Per-delay score at one VBS delay value L:
        score(L) = ⌊ 100 · VBS_area_at_L / team_best_area_with_level_≤_L ⌋
with  score(L) = 0  if the team has no Pareto point with level ≤ L.

Per-benchmark score for one team is the arithmetic mean of score(L) over
every delay value L that appears in the VBS Pareto set for that benchmark.

Final score is the floating-point mean of the per-benchmark scores across
all 100 benchmarks.

INPUT LAYOUT
------------
   <root>/
      truth/             ex200.truth … ex299.truth     (provided)
      <team A>/          ex2NN_LLL.aig …               (submitted)
      <team B>/          ex2NN_LLL.aig …
      …                                                (3–30 teams)

OUTPUT LAYOUT (added by this script)
------------------------------------
   <root>/
      <team>/buggy/      AIGs that failed equivalence checking,
      <team>/misnamed/   AIGs whose filename level disagrees with `print_stats`,
      VBS/               AIGs that survive the global VBS Pareto-pruning,
      scores.csv         per-benchmark per-team scores + final-mean row.

USAGE
-----
   python score_iwls2026.py [--root .] [--workers N] [--timeout S]

REQUIREMENTS
------------
* Python ≥ 3.8 (standard library only — no pip dependencies).
* ABC (https://github.com/berkeley-abc/abc) available on $PATH.

ABC INVOCATIONS USED
--------------------
* AIG stats:
      abc -c "read_aiger <file.aig>; print_stats"
  We parse the  `and = N`  and  `lev = M`  fields from stdout.

* Functional equivalence vs. a truth table (the command named in the
  contest announcement and explicitly required by the organizers):
      abc -c "read_truth -xf <truth>; st; &get; &cec -t <file.aig>"
  We look for the strings  'NOT EQUIVALENT'  or  'EQUIVALENT'  in stdout.

REPRODUCIBILITY NOTES
---------------------
* The script never modifies anything inside `truth/`; all writes go to
  `<team>/buggy/`, `<team>/misnamed/`, `VBS/`, or `scores.csv`.
* The script is safe to re-run: the `buggy/` and `misnamed/` sub-folders
  are kept, and `VBS/` is wiped clean before re-population.  Running
  again will re-verify whatever AIGs remain at the top level of each
  team's directory.
* All Pareto-frontier computations are done in pure Python with
  deterministic sorts, so the resulting scores are reproducible across
  machines given the same input AIGs and same ABC version.
"""

import argparse
import csv
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ────────────────────────────────────────────────────────────────────────────
# Constants
# ────────────────────────────────────────────────────────────────────────────
BENCH_INDICES = list(range(100))               # 0..99 → benchmarks ex200..ex299
NUM_BENCHMARKS = 100
# Accept only the official naming convention.  NN is the benchmark index
# (200..299 here, captured as a 3-digit string starting with '2') and LLL is
# the claimed level count (3 digits, zero-padded).
FILENAME_RE = re.compile(r"^ex(2\d{2})_(\d{3})\.aig$")
RESERVED_ROOT_SUBDIRS = {"truth", "VBS", "buggy", "misnamed"}
# Regexes that extract the AND-node count and level count from the textual
# output of ABC's `print_stats` command.
RE_AND = re.compile(r"\band\s*=\s*(\d+)")
RE_LEV = re.compile(r"\blev\s*=\s*(\d+)")


# ────────────────────────────────────────────────────────────────────────────
# ABC wrappers
# ────────────────────────────────────────────────────────────────────────────
def run_abc(cmd: str, timeout: int) -> str:
    """Run `abc -c "<cmd>"` and return combined stdout+stderr.

    Returns an empty string on FileNotFoundError or TimeoutExpired so that
    the caller can treat the result as "undecided"."""
    try:
        r = subprocess.run(
            ["abc", "-c", cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
        )
        return (r.stdout or "") + "\n" + (r.stderr or "")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def check_abc_available() -> Optional[str]:
    """Return ABC's first line of banner output, or None if ABC isn't found."""
    out = run_abc("quit", timeout=10)
    if not out.strip():
        return None
    return out.strip().splitlines()[0]


def aig_stats(path: Path, timeout: int) -> Optional[Tuple[int, int]]:
    """Return (and_count, level_count) by parsing `print_stats` output."""
    out = run_abc(f"read_aiger {path}; print_stats", timeout)
    m_and = RE_AND.search(out)
    m_lev = RE_LEV.search(out)
    if m_and and m_lev:
        return int(m_and.group(1)), int(m_lev.group(1))
    return None


def equivalent(truth_path: Path, aig_path: Path, timeout: int) -> Optional[bool]:
    """Return True / False / None  for equivalent / not equivalent / undecided.

    Implements the verification command explicitly required by the contest
    announcement:
        read_truth -xf <truth>; st; &get; &cec -t <aig>
    """
    cmd = f"read_truth -xf {truth_path}; st; &get; &cec -t {aig_path}"
    out = run_abc(cmd, timeout).upper()
    # Order matters: 'NOT EQUIVALENT' is a substring of '... NOT EQUIVALENT ...'
    # while 'EQUIVALENT' is also a substring of 'NOT EQUIVALENT', so we look
    # for the negative case first.
    if "NOT EQUIVALENT" in out:
        return False
    if "EQUIVALENT" in out:
        return True
    return None


# ────────────────────────────────────────────────────────────────────────────
# Data structures
# ────────────────────────────────────────────────────────────────────────────
class Participant:
    """One participant directory and all of its (post-verification) data."""

    __slots__ = ("dir", "name", "raw_files", "points", "pareto")

    def __init__(self, directory: Path):
        self.dir = directory
        self.name = directory.name
        # `points[bench]` ← list of (level, area, path) for AIGs that passed
        # both equivalence checking and filename/level agreement.
        self.points: Dict[int, List[Tuple[int, int, Path]]] = defaultdict(list)
        # `pareto[bench]` ← same shape but Pareto-pruned within the team.
        self.pareto: Dict[int, List[Tuple[int, int, Path]]] = defaultdict(list)


# ────────────────────────────────────────────────────────────────────────────
# Discovery helpers
# ────────────────────────────────────────────────────────────────────────────
def discover_participants(root: Path) -> List[Participant]:
    """Return one Participant per sub-directory of the root, skipping the
    reserved names `truth`, `VBS`, `buggy`, `misnamed`, and dotfiles."""
    out: List[Participant] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name in RESERVED_ROOT_SUBDIRS or entry.name.startswith("."):
            continue
        out.append(Participant(entry))
    return out


def discover_files(p: Participant) -> List[Path]:
    """List top-level `.aig` files in the participant directory (nested
    `buggy/` and `misnamed/` sub-directories from earlier runs are skipped
    because we only consider plain files at depth one)."""
    return sorted(fp for fp in p.dir.iterdir() if fp.is_file() and fp.suffix == ".aig")


def safe_move(src: Path, dst_dir: Path) -> None:
    """Move `src` into `dst_dir/<basename>`, overwriting an existing target.

    Robust to repeated runs of the script where a previous invocation may
    have already populated the destination."""
    dst_dir.mkdir(exist_ok=True)
    target = dst_dir / src.name
    if target.exists():
        target.unlink()
    shutil.move(str(src), str(target))


# ────────────────────────────────────────────────────────────────────────────
# Step 0 — coverage report
# ────────────────────────────────────────────────────────────────────────────
def step0_coverage(participants: List[Participant], truth_dir: Path) -> List[int]:
    """Print per-team coverage of the 100 benchmarks.  Returns the list of
    benchmark indices for which a truth table is actually present on disk
    (the rest cannot be scored)."""
    print("=" * 72)
    print("STEP 0 — Coverage check")
    print("=" * 72)

    available = [i for i in BENCH_INDICES if (truth_dir / f"ex2{i:02d}.truth").exists()]
    if len(available) != NUM_BENCHMARKS:
        missing = [i for i in BENCH_INDICES if i not in available]
        print(f"  warning: expected {NUM_BENCHMARKS} truth tables, found "
              f"{len(available)}.  Missing benchmark indices: "
              f"{', '.join(f'ex2{i:02d}' for i in missing)}")

    for p in participants:
        per_bench = defaultdict(int)
        bad_names = 0
        for fp in discover_files(p):
            m = FILENAME_RE.match(fp.name)
            if not m:
                bad_names += 1
                continue
            per_bench[int(m.group(1)) - 200] += 1
        missing = [i for i in available if i not in per_bench]
        total_files = sum(per_bench.values())
        miss_str = ""
        if missing:
            shown = ", ".join(f"ex2{i:02d}" for i in missing[:5])
            miss_str = f"  [missing: {shown}{'…' if len(missing) > 5 else ''}]"
        warn = f"  ({bad_names} non-conforming filenames)" if bad_names else ""
        print(f"  {p.name:<28} {total_files:>5d} files, "
              f"{len(per_bench):>3d}/{len(available)} benchmarks covered"
              f"{miss_str}{warn}")
    return available


# ────────────────────────────────────────────────────────────────────────────
# Steps 1 + 2 — verify equivalence, collect stats, detect misnamed
# ────────────────────────────────────────────────────────────────────────────
def step12_verify_and_stats(
    participants: List[Participant],
    truth_dir: Path,
    workers: int,
    timeout: int,
) -> None:
    """For every submitted AIG, in parallel:
        * run `&cec -t` against the corresponding truth table,
        * if it passes, run `print_stats` and compare the actual level
          count with the LLL field in the filename.
    File-level outcomes are then applied serially (so move operations
    don't race)."""
    print()
    print("=" * 72)
    print("STEP 1 + 2 — Verify equivalence and collect stats")
    print("=" * 72)

    # Build the work list of (participant, file, bench, claimed_level, truth).
    # Files that don't match the naming convention or that reference a missing
    # truth table are moved to `<team>/misnamed/` straight away.
    work = []
    pre_misnamed = defaultdict(int)
    for p in participants:
        for fp in discover_files(p):
            m = FILENAME_RE.match(fp.name)
            if not m:
                safe_move(fp, p.dir / "misnamed")
                pre_misnamed[p.name] += 1
                continue
            bench = int(m.group(1)) - 200
            level = int(m.group(2))
            truth = truth_dir / f"ex{m.group(1)}.truth"
            if not truth.exists():
                safe_move(fp, p.dir / "misnamed")
                pre_misnamed[p.name] += 1
                continue
            work.append((p, fp, bench, level, truth))

    if not work:
        print("  warning: no AIG files to verify.")
        return

    # ------------------------------------------------------------------ verify
    def process(item):
        p, fp, bench, level, truth = item
        eq = equivalent(truth, fp, timeout)
        if eq is False:
            return ("buggy", p, fp, bench, level, None, None)
        if eq is None:
            return ("undecided", p, fp, bench, level, None, None)
        stats = aig_stats(fp, timeout)
        if stats is None:
            return ("undecided", p, fp, bench, level, None, None)
        and_count, real_level = stats
        if real_level != level:
            return ("misnamed", p, fp, bench, level, and_count, real_level)
        return ("ok", p, fp, bench, level, and_count, real_level)

    print(f"  Verifying {len(work)} AIG files across {len(participants)} teams "
          f"using {workers} workers…")
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(process, item) for item in work]
        done = 0
        for fut in as_completed(futures):
            results.append(fut.result())
            done += 1
            if done % 50 == 0 or done == len(work):
                print(f"\r    progress: {done:>5d}/{len(work)}",
                      end="", flush=True)
    print(f"   (elapsed {time.time() - t0:.1f}s)")
    print()

    # --------------------------------------------------------- apply outcomes
    buggy = defaultdict(int)
    misnamed = defaultdict(int)
    valid = defaultdict(int)

    # Sort results so that printed lines are deterministic across runs.
    results.sort(key=lambda r: (r[1].name, r[2].name))

    for status, p, fp, bench, level, and_count, real_level in results:
        if status in ("buggy", "undecided"):
            buggy[p.name] += 1
            tag = "buggy" if status == "buggy" else "undecided"
            print(f"  [{tag:>9}] {p.name}/{fp.name}")
            safe_move(fp, p.dir / "buggy")
        elif status == "misnamed":
            misnamed[p.name] += 1
            print(f"  [{'misnamed':>9}] {p.name}/{fp.name}"
                  f"  (filename claims level {level}, ABC reports {real_level})")
            safe_move(fp, p.dir / "misnamed")
        else:                                          # status == "ok"
            valid[p.name] += 1
            p.points[bench].append((real_level, and_count, fp))

    print()
    print("  Per-team summary:")
    print(f"    {'team':<28} {'valid':>7} {'buggy':>7} {'misnamed':>9}")
    print(f"    {'-'*28} {'-'*7} {'-'*7} {'-'*9}")
    for p in participants:
        m_count = misnamed[p.name] + pre_misnamed[p.name]
        print(f"    {p.name:<28} {valid[p.name]:>7d} "
              f"{buggy[p.name]:>7d} {m_count:>9d}")


# ────────────────────────────────────────────────────────────────────────────
# Pareto helpers
# ────────────────────────────────────────────────────────────────────────────
def pareto_filter(points: List[tuple]) -> List[tuple]:
    """Return only the non-dominated points from a list of tuples whose
    first two coordinates are (level, area).

    Dominance rule: (d1,a1) is dominated by (d2,a2) iff  d2 ≤ d1  AND
    a2 ≤ a1  AND  (d2 < d1  OR  a2 < a1).

    Sorting the input by (level asc, area asc) reduces the test to:
       "keep p iff p.area is strictly smaller than every earlier-kept area"
    which preserves at most one point per level and at most one point per
    distinct area.  When two points have identical (level, area), only the
    first one (in input order, since Python's sort is stable) is kept."""
    sorted_pts = sorted(points, key=lambda t: (t[0], t[1]))
    out: List[tuple] = []
    best_area = math.inf
    for pt in sorted_pts:
        if pt[1] < best_area:
            out.append(pt)
            best_area = pt[1]
    return out


# ────────────────────────────────────────────────────────────────────────────
# Step 3 — virtual best solver
# ────────────────────────────────────────────────────────────────────────────
def step3_vbs(
    participants: List[Participant], vbs_dir: Path
) -> Dict[int, List[tuple]]:
    """Compute the VBS for every benchmark and copy the surviving AIGs to
    VBS/.  Returns vbs[bench] → list of (level, area, src_path, team_name)
    sorted by level ascending."""
    print()
    print("=" * 72)
    print("STEP 3 — Virtual best solver (VBS)")
    print("=" * 72)

    # Wipe and recreate VBS/ so stale survivors from a previous run don't leak.
    if vbs_dir.exists():
        for old in vbs_dir.iterdir():
            if old.is_file():
                old.unlink()
    vbs_dir.mkdir(parents=True, exist_ok=True)

    # Step 3a — Pareto-prune each team's points (the contest description says
    # dominated points are removed automatically).  This is also a natural
    # pre-filter before the global union: it keeps the union short.
    for p in participants:
        for bench, pts in p.points.items():
            p.pareto[bench] = pareto_filter(pts)

    # Step 3b — for each benchmark, take the union across teams and prune.
    vbs: Dict[int, List[tuple]] = {}
    for bench in BENCH_INDICES:
        union = []
        for p in participants:
            for (lvl, ar, fp) in p.pareto.get(bench, []):
                union.append((lvl, ar, fp, p.name))
        vbs[bench] = pareto_filter(union)

    # Step 3c — copy the surviving AIGs into VBS/.
    copied = 0
    covered = 0
    for bench, pts in vbs.items():
        if pts:
            covered += 1
        for (lvl, ar, fp, team) in pts:
            try:
                shutil.copy2(fp, vbs_dir / fp.name)
                copied += 1
            except OSError as e:
                print(f"  warning: could not copy {fp} → {vbs_dir}: {e}")
    print(f"  VBS covers {covered}/{NUM_BENCHMARKS} benchmarks; "
          f"copied {copied} AIGs into {vbs_dir}.")

    # Print VBS frontier size distribution as a quick sanity check.
    sizes = sorted(len(v) for v in vbs.values())
    if sizes:
        print(f"  VBS frontier size — min {sizes[0]}, "
              f"median {sizes[len(sizes)//2]}, max {sizes[-1]}.")
    return vbs


# ────────────────────────────────────────────────────────────────────────────
# Step 4 — scoring & CSV
# ────────────────────────────────────────────────────────────────────────────
def per_delay_scores(
    team_pareto: List[tuple], vbs_pts: List[tuple]
) -> List[int]:
    """Return [score(L) for L in VBS delays] for one (team, benchmark)."""
    # The team's pruned Pareto set is small (≤ a few dozen points); a
    # straight linear scan per VBS delay is fine and easy to read.
    team_sorted = sorted(team_pareto, key=lambda t: t[0])
    scores: List[int] = []
    for (L, vbs_area, _, _) in vbs_pts:
        # Find the team's smallest area among points with level ≤ L.
        best = None
        for (tl, ta, _) in team_sorted:
            if tl > L:
                break
            if best is None or ta < best:
                best = ta
        if best is None:
            scores.append(0)                            # nothing eligible
        elif best == 0:
            # Trivial benchmarks: define 0/0 = 100, else 0.
            scores.append(100 if vbs_area == 0 else 0)
        else:
            scores.append(math.floor(100.0 * vbs_area / best))
    return scores


def step4_score_and_csv(
    participants: List[Participant],
    vbs: Dict[int, List[tuple]],
    csv_path: Path,
) -> Dict[str, float]:
    """Write `scores.csv` and return {team_name: final_score}."""
    print()
    print("=" * 72)
    print("STEP 4 — Per-benchmark scoring  →  scores.csv")
    print("=" * 72)

    # per_bench[team_name][bench_idx] = arithmetic mean of per-delay scores
    per_bench: Dict[str, Dict[int, float]] = {p.name: {} for p in participants}
    for bench in BENCH_INDICES:
        vbs_pts = vbs.get(bench, [])
        for p in participants:
            if not vbs_pts:
                # Either the benchmark had no truth file or no team produced
                # any valid AIG for it; nobody can score above 0 here.
                per_bench[p.name][bench] = 0.0
                continue
            sc = per_delay_scores(p.pareto.get(bench, []), vbs_pts)
            per_bench[p.name][bench] = sum(sc) / len(sc)

    # Final = floating-point mean over all 100 benchmarks (per contest rules).
    finals = {
        p.name: sum(per_bench[p.name][b] for b in BENCH_INDICES) / NUM_BENCHMARKS
        for p in participants
    }

    # Write CSV: header row, one row per benchmark, final mean row.
    team_names = [p.name for p in participants]
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["benchmark"] + team_names)
        for bench in BENCH_INDICES:
            row = [f"ex2{bench:02d}"]
            for name in team_names:
                row.append(f"{per_bench[name][bench]:.4f}")
            w.writerow(row)
        w.writerow(["FINAL_AVG"] + [f"{finals[name]:.4f}" for name in team_names])
    print(f"  Wrote {csv_path}")
    return finals


# ────────────────────────────────────────────────────────────────────────────
# Step 5 — final ranking
# ────────────────────────────────────────────────────────────────────────────
def step5_rank(
    participants: List[Participant], finals: Dict[str, float]
) -> None:
    print()
    print("=" * 72)
    print("STEP 5 — Final ranking")
    print("=" * 72)
    ordered = sorted(participants, key=lambda p: -finals[p.name])
    print()
    print(f"  {'rank':>4}  {'#':>3}  {'team (subdir)':<32}  {'final score':>12}")
    print(f"  {'-'*4}  {'-'*3}  {'-'*32}  {'-'*12}")
    for rank, p in enumerate(ordered, start=1):
        # `#` is the participant index assigned by sub-directory discovery
        # order (alphabetical) so organizers can cross-reference with the
        # CSV's column order.
        pidx = next(i for i, q in enumerate(participants, start=1) if q is p)
        print(f"  {rank:>4d}  {pidx:>3d}  {p.name:<32}  {finals[p.name]:>12.4f}")


# ────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ────────────────────────────────────────────────────────────────────────────
def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="IWLS 2026 Programming Contest scoring script.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=("Run from the directory that contains the participant "
                "sub-folders and `truth/`."),
    )
    ap.add_argument("--root", default=".",
                    help="Root directory (default: current dir).")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 4,
                    help="Number of parallel ABC processes "
                         "(default: number of CPU cores).")
    ap.add_argument("--timeout", type=int, default=60,
                    help="Per-ABC-call timeout in seconds (default: 60).")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    truth_dir = root / "truth"
    vbs_dir = root / "VBS"
    csv_path = root / "scores.csv"

    # ------------------------------------------------------------ pre-flight
    if not truth_dir.is_dir():
        print(f"error: {truth_dir} does not exist or is not a directory.",
              file=sys.stderr)
        return 1
    abc_banner = check_abc_available()
    if abc_banner is None:
        print("error: `abc` is not available on $PATH.  Install ABC "
              "(github.com/berkeley-abc/abc) and try again.", file=sys.stderr)
        return 1
    participants = discover_participants(root)
    if not participants:
        print(f"error: no participant sub-directories in {root}.",
              file=sys.stderr)
        return 1

    print(f"Root:      {root}")
    print(f"Truth dir: {truth_dir}")
    print(f"ABC:       {abc_banner}")
    print(f"Workers:   {args.workers}    (per-call timeout {args.timeout}s)")
    print(f"Participants ({len(participants)}): "
          f"{', '.join(p.name for p in participants)}")

    # ---------------------------------------------------------------- run all
    overall_t0 = time.time()
    step0_coverage(participants, truth_dir)
    step12_verify_and_stats(participants, truth_dir,
                            args.workers, args.timeout)
    vbs = step3_vbs(participants, vbs_dir)
    finals = step4_score_and_csv(participants, vbs, csv_path)
    step5_rank(participants, finals)
    print()
    print(f"Done.  Total elapsed: {time.time() - overall_t0:.1f}s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
