# Stage 3: Parallel Medical Image Compression

ARTI 503, Group G3. This directory contains the reference parallel benchmark
supplied with the Stage 3 evidence package. The files in `../stage1-sequential/` preserve the historical sequential implementation.

## What runs in parallel

`stage3_benchmark.py` distributes complete images to Python worker processes
using the spawn start method. Each worker runs the original Huffman, RLE,
K-Means or ROI K-Means implementation. The reported configuration uses 20, 50
and 100 images; 1, 2, 4 and 8 workers; chunksize 1; a fresh pool per batch; and
three repetitions. Fresh-pool timings include process startup and shutdown.
Sequential calls before timing check correctness; they do not replace the
submitted Stage 1 timing values.

## Files

- `stage3_benchmark.py`: reference parallel timing runner.
- `benchmark_sequential.py` and `scripts/`: original reference dependencies.
- `check_sources.py`: source hash and syntax check; performs no benchmark.
- `evidence/input_manifest.json`: expected ordered image paths and byte hashes.
- `evidence/original_source_hashes.json`: original dependency hashes.
- `analyse_results.py`: figures and summaries for new member runs.
- `verify_results.py`: local run audit; expects the original baseline path and
  the dataset at `stage3-parallel/dataset_subset`.

The compressors match the [Stage 1 source revision](https://github.com/srt8-k/Parallel-Computer-project/tree/18043870b751c5d11b65ddc1308f183cc3348fc6).
The sequential wrapper preserves the algorithm and timing logic. Its member prompts and help
examples use member numbers in this public copy; its checksum is updated accordingly.
Keep `.gitattributes`: the runner checks exact file bytes.

## Setup

Use Python 3.10 or newer on Windows or macOS. Open a terminal in this `stage3-parallel`
directory, preferably using an isolated Python environment, and install:

```text
python -m pip install -r requirements.txt
python check_sources.py
```

Use `python3` if that is the Python command on your Mac.
Download the [MRI dataset](https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset)
separately. The dataset directory must contain the original `Training` and
`Testing` folders with the expected image bytes. The benchmark takes its exact
20/50/100 image lists from each member's Stage 1 manifest; it does not select new
images. The Stage 1 folder must contain `benchmark_manifest.txt`,
`raw_timings.csv`, `summary.csv` and `system_info.json`.

Check the original inputs without running compression:

```text
python stage3_benchmark.py --baseline "PATH_TO_STAGE1_RESULTS" --dataset "PATH_TO_MRI_DATASET" --sizes 20 50 100 --workers 1 2 4 8 --check-only
```

To conduct a new experiment with the reference configuration:

```text
python stage3_benchmark.py --baseline "PATH_TO_STAGE1_RESULTS" --dataset "PATH_TO_MRI_DATASET" --sizes 20 50 100 --workers 1 2 4 8 --chunksizes 1 --pool-modes cold --repeats 3
```

The example requires at least eight logical CPUs. For smaller systems, reduce
the requested workers and report the different experimental design. Results are
written into a fresh directory under `results/`.

## Relation to the submitted report

These program files preserve the reference evidence version. For a Stage 1
manifest with an additional parent-directory prefix, the documented member-specific
path-compatible variant remains in the evidence archive. Do not edit reference
hashes to bypass a mismatch.

Historical report comparisons use the approved Stage 1 group table. New local
runner summaries use the baseline supplied to that run. To verify the public timing tables, run `python -B ../results/verify_results.py`.
The submitted report and original evidence archive are kept outside this public repository.
The source upload does not change existing measurements or establish a new run.
Datasets, member result folders and reports are supplied separately.
