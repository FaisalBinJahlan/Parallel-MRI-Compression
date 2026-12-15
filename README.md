# Parallel MRI Compression

**Sequential and parallel medical image compression, compared across multicore CPUs.**

An ARTI 503 group project exploring how image-level multiprocessing changes the
runtime of Huffman, Run-Length Encoding, K-Means and ROI K-Means compression.
The repository brings together the original Stage 1 implementation, the Stage 3
parallel benchmark, and the measured results, published under member numbers.

**[Sequential code](stage1-sequential/) · [Parallel code](stage3-parallel/) ·
[Benchmark results](results/) · [Hardware comparison](results/README.md#hardware)**

## At a glance

| Experiment | Design |
|---|---|
| Workloads | The original ordered sets of 20, 50 and 100 MRI images |
| Algorithms | Huffman, RLE, K-Means and ROI K-Means |
| Parallelism | 1, 2, 4 and 8 Python worker processes |
| Repetitions | 3 per configuration |
| Devices | 10 Windows and macOS machines |
| Recorded measurements | 1,440 timed batches across 480 configurations |
| Correctness checks | 4,000 image/algorithm comparisons against sequential reconstructions |

For the combined workload, **eight workers were fastest on all ten devices at
all three workload sizes**. At 100 images, the median speedup over the approved
historical Stage 1 baseline was **4.18×**. The median scaling from one to eight
pool workers was **3.96×**. These are different comparisons: the historical
baseline was recorded earlier, while pool scaling uses the Stage 3 timing protocol.

These results describe the tested configurations. Individual algorithms can
favor different worker counts. Parallel reconstructions matched their sequential
references; Huffman and RLE are lossless for the benchmark input representation,
while the K-Means approaches trade image fidelity for a smaller representation.
Compression ratios in the report estimate representations rather than complete
serialized files.

## Repository guide

| Location | Contents |
|---|---|
| [`stage1-sequential/`](stage1-sequential/) | Sequential implementation from the original Stage 1 revision, including the runner, four algorithms, procedure and public team workbook |
| [`stage3-parallel/`](stage3-parallel/) | Reference multiprocessing runner, required algorithm dependencies, input checks and run analysis tools |
| [`results/`](results/) | Timing records, configuration summaries, correctness data and hardware specifications under member numbers |
| [`SOURCES.md`](SOURCES.md) | Source attribution and preservation details |

The sequential wrapper inside `stage3-parallel/` is a dependency and an untimed
correctness reference. The original sequential experiment lives separately in
`stage1-sequential/`.

## Run the sequential implementation

Use **Python 3.10 or newer**. From the repository root:

```text
python -m pip install -r stage3-parallel/requirements.txt
cd stage1-sequential
python benchmark_sequential.py --member "Member 01" --dataset "PATH_TO_MRI_DATASET"
```

This command performs a new sequential experiment. The approved historical
numbers used in the submitted report are preserved in the evidence separately.
See the original [Stage 1 procedure](stage1-sequential/STAGE1.md).

## Run the parallel implementation

From the repository root, install the dependencies as above, then:

```text
cd stage3-parallel
python check_sources.py
python stage3_benchmark.py --baseline "PATH_TO_STAGE1_RESULTS" --dataset "PATH_TO_MRI_DATASET" --sizes 20 50 100 --workers 1 2 4 8 --check-only
```

To run the reference timing grid:

```text
python stage3_benchmark.py --baseline "PATH_TO_STAGE1_RESULTS" --dataset "PATH_TO_MRI_DATASET" --sizes 20 50 100 --workers 1 2 4 8 --chunksizes 1 --pool-modes cold --repeats 3
```

Use `python3` where needed on macOS. The example requires at least eight logical
CPUs. Each timed batch creates a fresh process pool and includes startup and
shutdown. Correctness comparisons run outside the timed region.

The baseline folder must contain the original `benchmark_manifest.txt`,
`raw_timings.csv`, `summary.csv` and `system_info.json`. Image paths and order
come from that manifest; image bytes are checked against the supplied hashes.
See the [parallel guide](stage3-parallel/README.md) for details. The reference
runner expects the original manifest path layout.

## Verify the reported results

No MRI images or third-party Python packages are needed for this check:

```text
python -B stage3-parallel/check_sources.py
python -B results/verify_results.py
```

The first command checks reference source hashes and syntax. The second recalculates the published benchmark summaries and checks timing
coverage, historical comparisons and correctness records. Neither command runs a new compression benchmark.
The same checks are configured in [GitHub Actions](.github/workflows/verify.yml).

Useful data files:

- [Approved Stage 1 baselines](results/data/approved_baseline.json)
- [Individual Stage 3 timing observations](results/data/trials.json)
- [Per-configuration summaries](results/data/summary.json)
- [Combined workload totals](results/data/suite_totals.json)
- [Correctness evidence](results/data/validation.json)
- [Hardware specifications](results/data/hardware.json)

## Dataset and sources

MRI images come from the [Brain Tumor MRI Dataset on Kaggle](https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset).
Download the dataset separately and keep its `Training` and `Testing` directory
layout. Image files are not included in this repository.

The sequential project is preserved from
[srt8-k/Parallel-Computer-project](https://github.com/srt8-k/Parallel-Computer-project/tree/18043870b751c5d11b65ddc1308f183cc3348fc6).
The original compressor implementations come from
[FaisalBinJahlan/medical-image-project](https://github.com/FaisalBinJahlan/medical-image-project).
This repository collects the work of **Group G3**. Public data use Member 01
through Member 10 instead of personal names. The submitted report and original
evidence archive remain separate from this public repository.
