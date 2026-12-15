# Benchmark results

This public dataset uses consistent Member 01 through Member 10 labels.
Personal names and academic IDs are omitted. Measured timing and quality values
are unchanged. The member-to-name mapping is not published.

## Hardware

| Member | CPU | OS | Cores / threads | RAM (GB) |
|---|---|---|---:|---:|
| Member 01 | 11th Gen Intel(R) Core(TM) i7-1185G7 @ 3.00GHz | Windows 10 | 4 / 8 | 15.73 |
| Member 02 | Intel(R) Core(TM) Ultra 9 285H | Windows 11 | 16 / 16 | 31.37 |
| Member 03 | 12th Gen Intel(R) Core(TM) i7-12700F | Windows 11 | 12 / 20 | 31.83 |
| Member 04 | 13th Gen Intel(R) Core(TM) i7-1360P | Windows 11 | 12 / 16 | 15.73 |
| Member 05 | 12th Gen Intel(R) Core(TM) i5-12400F | Windows 11 | 6 / 12 | 31.84 |
| Member 06 | Apple M4 | Darwin 27.0.0 | 10 / 10 | 16.0 |
| Member 07 | 13th Gen Intel(R) Core(TM) i5-13450HX | Windows 11 | 10 / 16 | 23.64 |
| Member 08 | 11th Gen Intel(R) Core(TM) i7-11800H @ 2.30GHz | Windows 11 | 8 / 16 | Unknown |
| Member 09 | Apple M3 | Darwin 25.5.0 | 8 / 8 | 16.0 |
| Member 10 | 13th Gen Intel(R) Core(TM) i7-13700KF | Windows 10 | 16 / 24 | 31.82 |

## Data files

| File | Contents |
|---|---|
| [approved_baseline.json](data/approved_baseline.json) | Approved historical Stage 1 means for 100 images |
| [trials.json](data/trials.json) | 1,440 Stage 3 timing observations |
| [summary.json](data/summary.json) | 480 configuration summaries |
| [suite_totals.json](data/suite_totals.json) | Combined four-algorithm runtimes and scaling |
| [validation.json](data/validation.json) | 4,000 reconstruction correctness records |
| [hardware.json](data/hardware.json) | CPU, OS, memory and recorded software versions |
| [dimensions.json](data/dimensions.json) | Dimensions of the 100 reference MRI inputs |
| [quality_replay.json](data/quality_replay.json) | Untimed image quality measurements |

Run `python -B results/verify_results.py` from the repository root to recalculate
timing summaries and compare published checksums. This requires only Python's
standard library and does not perform new compression experiments.

Historical speedup uses each member's approved Stage 1 baseline. Pool scaling
compares one and eight workers within Stage 3. Historical Stage 1 values are only
published for the 100-image comparisons available in the approved group table.
Dataset files, the original report, personal source archives and the original
evidence ZIP are not part of this public data release.
