"""Stage 3: parallel batches matched to an immutable, submitted Stage 1 run.

No sequential performance measurement is made. Sequential calls in validation
are untimed correctness oracles. Historical baseline values are never edited.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path, PurePosixPath

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent/".cache"/"matplotlib"))

import numpy as np
from PIL import Image, __version__ as pillow_version

import benchmark_sequential as original

ROOT = Path(__file__).resolve().parent
ALGORITHMS = dict(original.ALGORITHMS)
NATIVE_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False,
                                   allow_nan=False), encoding="utf-8")


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def safe_relative(value):
    p = PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or "\\" in value or ":" in value:
        raise ValueError(f"Unsafe image path: {value}")
    return p


def parse_manifest(path):
    workloads = {}
    size = None
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        header = re.fullmatch(r"### WORKLOAD (\d+) IMAGES \| SHA256 ([0-9a-f]{64})", line)
        if header:
            size = int(header[1])
            if size in workloads:
                raise ValueError("Duplicate workload")
            workloads[size] = {"sha256": header[2], "paths": []}
        elif size is None:
            raise ValueError("Image path before workload header")
        else:
            safe_relative(line)
            workloads[size]["paths"].append(line)
    if not workloads:
        raise ValueError("Empty Stage 1 manifest")
    for size, workload in workloads.items():
        paths = workload["paths"]
        actual = hashlib.sha256("\n".join(paths).encode()).hexdigest()
        if len(paths) != size or len(set(paths)) != size or actual != workload["sha256"]:
            raise ValueError(f"Invalid Stage 1 manifest for {size} images")
    return workloads


def load_baseline(directory):
    directory = Path(directory).resolve()
    workloads = parse_manifest(directory / "benchmark_manifest.txt")
    system = json.loads((directory / "system_info.json").read_text(encoding="utf-8-sig"))
    rows = read_csv(directory / "summary.csv")
    raw = read_csv(directory / "raw_timings.csv")
    summary = {}
    for row in rows:
        size = int(row["workload_images"])
        key = (size, row["algorithm"])
        if key in summary:
            raise ValueError("Duplicate baseline summary row")
        if size not in workloads or row["manifest_sha256"] != workloads[size]["sha256"]:
            raise ValueError("Summary/manifest mismatch")
        if row["member"] != system["member"]:
            raise ValueError("Baseline member mismatch")
        mean = float(row["mean_seconds"])
        if not math.isfinite(mean) or mean <= 0:
            raise ValueError("Invalid baseline mean")
        samples = [r for r in raw if int(r["workload_images"]) == size
                   and r["algorithm"] == row["algorithm"]]
        if len(samples) != int(system["repeats"]):
            raise ValueError("Incomplete baseline repetitions")
        if len({r["repeat"] for r in samples}) != len(samples):
            raise ValueError("Duplicate baseline repetition")
        if any(r["manifest_sha256"] != row["manifest_sha256"] or
               r["member"] != system["member"] for r in samples):
            raise ValueError("Raw baseline identity mismatch")
        if abs(statistics.mean(float(r["runtime_seconds"]) for r in samples) - mean) > 0.000002:
            raise ValueError("Raw timings disagree with submitted summary")
        summary[key] = row
    return system, workloads, summary


def verify_images(dataset, workloads):
    dataset = Path(dataset).resolve()
    known = json.loads((ROOT / "evidence/input_manifest.json").read_text())
    expected = {row["path"]: row["sha256"] for row in known}
    records = []
    # Preserve the original order per workload; never rediscover/reselect images.
    for rel in dict.fromkeys(p for w in workloads.values() for p in w["paths"]):
        path = (dataset / rel).resolve()
        if not path.is_relative_to(dataset):
            raise ValueError("Image resolves outside dataset")
        actual = digest(path)
        if rel not in expected:
            raise ValueError(f"No verified image-byte reference for {rel}; obtain member's original inputs")
        if actual != expected[rel]:
            raise ValueError(f"Image content changed: {rel}")
        with Image.open(path) as image:
            image.verify()
        records.append({"path": rel, "sha256": actual})
    return records


def system_info():
    info = original.get_system_info()
    if platform.system() == "Windows":
        # CIM can be denied inside a restricted shell. Registry and kernel APIs
        # provide actual hardware evidence without asking the user to label it.
        import ctypes
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            info["cpu_model"] = winreg.QueryValueEx(key,"ProcessorNameString")[0].strip()
        length = ctypes.c_ulong(0)
        kernel = ctypes.windll.kernel32
        kernel.GetLogicalProcessorInformationEx(0, None, ctypes.byref(length))
        buffer = ctypes.create_string_buffer(length.value)
        if kernel.GetLogicalProcessorInformationEx(0, buffer, ctypes.byref(length)):
            offset, cores = 0, 0
            while offset < length.value:
                relation = ctypes.c_ulong.from_buffer(buffer,offset).value
                size = ctypes.c_ulong.from_buffer(buffer,offset+4).value
                if size < 8:
                    raise RuntimeError("Invalid Windows CPU topology record")
                cores += relation == 0
                offset += size
            info["physical_cores"] = cores
    if platform.system() == "Darwin":
        def sysctl(key):
            return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
        info.update(cpu_model=sysctl("machdep.cpu.brand_string"),
                    physical_cores=int(sysctl("hw.physicalcpu")),
                    ram_gb=round(int(sysctl("hw.memsize")) / 1024**3, 2))
    info.update(architecture=platform.machine(), pillow_version=pillow_version,
                python_executable=sys.executable, start_method="spawn",
                native_thread_environment={k: os.environ.get(k) for k in NATIVE_ENV},
                matplotlib_backend=os.environ["MPLBACKEND"])
    return info


def compatibility(baseline, current):
    issues = []
    for key in ("cpu_model", "physical_cores", "logical_threads", "operating_system",
                "python_version", "numpy_version"):
        old, new = str(baseline.get(key, "Unknown")), str(current.get(key, "Unknown"))
        if old in ("", "Unknown") or new in ("", "Unknown") or old != new:
            issues.append(f"{key}: baseline={old}; current={new}")
    return issues


def _init_worker():
    # Null writer matches the Stage 1 stdout suppression without accumulating text.
    sys.stdout = original._NullWriter()


def timed_task(job):
    name, index, path = job
    func = ALGORITHMS[name]
    if name in ("K-Means", "ROI K-Means"):
        func(Path(path), index)
    else:
        func(Path(path))
    return index


def probe_task(job):
    """Untimed validation; captures output without changing the original modules."""
    name, index, path = job
    original.reset_seed(index)
    roi_hash = None
    with contextlib.redirect_stdout(original._NullWriter()):
        if name == "Huffman":
            encoded, codes, ratio = original.huffman_encoding(path, bit_depth=8)
            with Image.open(path) as image:
                src = np.array(image.convert("L"))
            result = original.huffman_decoding(encoded, codes, src.shape)
        elif name == "RLE":
            encoded, shape, ratio, _ = original.RLE_encoding(path)
            result = original.RLE_decoding(encoded, shape)
        elif name == "K-Means":
            result, ratio = original.kmeans(path, k=8, iterations=10, show_result=False,
                                            savePath=None, medical_warning=False)
        else:
            result, ratio, roi = original.roi_kmeans_compression(
                path, k_roi=16, k_background=4, iterations=10,
                savePath=None, show_result=False)
            roi_hash = hashlib.sha256(roi.tobytes()).hexdigest()
    if name != "Huffman":
        with Image.open(path) as image:
            src = np.array(image.convert("RGB"))
    result = np.asarray(result)
    if result.shape != src.shape:
        raise AssertionError(f"Wrong output shape: {name}, {path}")
    if name in ("Huffman", "RLE") and not np.array_equal(src, result):
        raise AssertionError(f"Lossless reconstruction failed: {name}, {path}")
    mse = float(np.mean((src.astype(np.float64) - result.astype(np.float64)) ** 2))
    return {"index": index, "sha256": hashlib.sha256(result.tobytes()).hexdigest(),
            "shape": list(result.shape), "estimated_ratio": float(ratio), "mse": mse,
            "psnr_db": None if mse == 0 else 10 * math.log10(255**2 / mse),
            "psnr_infinite": mse == 0, "roi_sha256": roi_hash}


def validate_outputs(jobs, workers):
    with contextlib.redirect_stdout(original._NullWriter()):
        reference = list(map(probe_task, jobs))
    with mp.get_context("spawn").Pool(workers, initializer=_init_worker) as pool:
        parallel = pool.map(probe_task, jobs, chunksize=1)
    if reference != parallel:
        mismatch = [a["index"] for a, b in zip(reference, parallel) if a != b]
        raise AssertionError(f"Sequential/parallel outputs differ at image indices {mismatch}")
    return reference


def measure(jobs, workers, chunksize, mode):
    ctx = mp.get_context("spawn")
    if mode == "cold":
        start = time.perf_counter()
        with ctx.Pool(workers, initializer=_init_worker) as pool:
            completed = pool.map(timed_task, jobs, chunksize)
        elapsed = time.perf_counter() - start
        startup = None
    else:
        # Measure readiness with an initializer handshake so all requested workers
        # are loaded before timing; startup is reported separately, never hidden.
        ready = ctx.Queue()
        begin = time.perf_counter()
        with ctx.Pool(workers, initializer=_ready_worker, initargs=(ready,)) as pool:
            for _ in range(workers):
                ready.get(timeout=180)
            startup = time.perf_counter() - begin
            start = time.perf_counter()
            completed = pool.map(timed_task, jobs, chunksize)
            elapsed = time.perf_counter() - start
        ready.close()
        ready.join_thread()
    if completed != [job[1] for job in jobs]:
        raise AssertionError("Incomplete or misordered batch")
    return elapsed, startup


def _ready_worker(ready):
    _init_worker()
    ready.put(os.getpid())


def summarise(raw, baseline, comparable):
    groups = {}
    for row in raw:
        key = tuple(row[k] for k in ("workload_images", "algorithm", "workers", "chunksize", "pool_mode"))
        groups.setdefault(key, []).append(float(row["runtime_seconds"]))
    result = []
    for (size, name, workers, chunk, mode), values in sorted(groups.items()):
        mean = statistics.mean(values)
        old = float(baseline[(size, name)]["mean_seconds"])
        # Reused-pool dispatch has a different scope: never present its ratio as
        # the primary end-to-end speedup of a newly invoked batch.
        speedup = old / mean if comparable else None
        result.append(dict(workload_images=size, algorithm=name, workers=workers,
                           chunksize=chunk, pool_mode=mode, repeats=len(values),
                           mean_seconds=mean, stdev_seconds=statistics.stdev(values) if len(values)>1 else 0,
                           median_seconds=statistics.median(values), submitted_sequential_seconds=old,
                           historical_speedup=speedup,
                           worker_efficiency_percent=100*speedup/workers if speedup is not None else None,
                           throughput_images_s=size/mean,
                           comparison_scope="end_to_end" if mode=="cold" else "ready_pool_dispatch_only",
                           baseline_recorded_settings_match=comparable))
    return result


def save_csv(path, rows):
    if rows:
        original.write_csv(Path(path), rows, list(rows[0]))


def positive(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("Must be positive")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True,
                        help="Your OWN original Stage 1 result folder")
    parser.add_argument("--dataset", type=Path, default=ROOT/"dataset_subset")
    parser.add_argument("--sizes", nargs="+", type=positive, default=[20,50,100])
    parser.add_argument("--workers", nargs="+", type=positive)
    parser.add_argument("--chunksizes", nargs="+", type=positive, default=[1])
    parser.add_argument("--pool-modes", nargs="+", choices=["cold","reuse"], default=["cold"])
    parser.add_argument("--repeats", type=positive, default=3)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-only", action="store_true", help="Preflight only; no compression")
    args = parser.parse_args()
    workers = sorted(set(args.workers or [p for p in (1,2,4,8) if p <= (os.cpu_count() or 1)]))
    if max(workers) > (os.cpu_count() or 1):
        parser.error("Worker count exceeds available logical CPUs")
    old_system, workloads, baseline = load_baseline(args.baseline)
    selected = {n:workloads[n] for n in sorted(set(args.sizes)) if n in workloads}
    if len(selected) != len(set(args.sizes)):
        parser.error("Requested sizes are absent from your Stage 1 manifest")
    for n in selected:
        for name in ALGORITHMS:
            if (n, name) not in baseline:
                parser.error(f"Missing submitted baseline: {n}, {name}")
    hashes = json.loads((ROOT/"evidence/original_source_hashes.json").read_text())
    for rel, expected in hashes.items():
        if digest(ROOT/rel) != expected:
            raise ValueError(f"Original source changed: {rel}")
    images = verify_images(args.dataset, selected)
    current = system_info()
    issues = compatibility(old_system, current)
    print(f"Member: {old_system['member']}", flush=True)
    print(f"Verified {len(images)} image bytes; exact Stage 1 lists retained.", flush=True)
    print("Recorded baseline settings match." if not issues else
          "Baseline settings differ; speedup/efficiency will be blank: " + "; ".join(issues), flush=True)
    if args.check_only:
        return
    out = args.output or ROOT/"results"/(original.slugify(old_system["member"])+"_"+datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    out.mkdir(parents=True, exist_ok=False)
    baseline_hashes = {p.name:digest(p) for p in args.baseline.iterdir() if p.is_file()}
    dump_json(out/"run_info.json", {"status":"in_progress", "member":old_system["member"],
              "baseline_directory":str(args.baseline.resolve()), "baseline_file_hashes":baseline_hashes,
              "baseline_system":old_system, "current_system":current,
              "compatibility_issues":issues, "sizes":list(selected), "workers":workers,
              "chunksizes":args.chunksizes, "pool_modes":args.pool_modes,
              "repeats":args.repeats, "runner_sha256":digest(__file__),
              "native_threads_policy":"inherited; Stage 1 did not record native thread limits",
              "historical_input_byte_hashes_available":False,
              "note":"Current bytes match Assignment 2; Stage 1 hashes identify paths only."})
    dump_json(out/"input_manifest.json", images)
    raw, checks = [], []
    try:
        # Validate the union once using stable indices per workload. Other member
        # manifests need not be nested; keying by (algorithm,index,path) is vital.
        validated = {}
        for n, workload in sorted(selected.items(), reverse=True):
            paths = [str((args.dataset/p).resolve()) for p in workload["paths"]]
            for name in ALGORITHMS:
                jobs = [(name,i,p) for i,p in enumerate(paths)]
                missing = [job for job in jobs if job not in validated]
                if missing:
                    print(f"Untimed correctness: {name}, {len(missing)} images", flush=True)
                    evidence = validate_outputs(missing, max(workers))
                    for job, row in zip(missing,evidence):
                        validated[job] = row
                        checks.append(dict(algorithm=name, path=workload["paths"][job[1]],
                                           workers=max(workers), exact_parallel_match=True, **row))
                    dump_json(out/"correctness.json", checks)
        configs = [(n,name,p,c,m) for n in selected for name in ALGORITHMS
                   for p in workers for c in sorted(set(args.chunksizes))
                   for m in sorted(set(args.pool_modes))]
        for repeat in range(1,args.repeats+1):
            order = configs.copy()
            random.Random(503+repeat).shuffle(order)
            for n,name,p,chunk,mode in order:
                jobs = [(name,i,str((args.dataset/rel).resolve())) for i,rel in enumerate(selected[n]["paths"])]
                seconds, startup = measure(jobs,p,chunk,mode)
                raw.append(dict(member=old_system["member"], workload_images=n,
                                manifest_sha256=selected[n]["sha256"], algorithm=name,
                                workers=p, chunksize=chunk, pool_mode=mode, repeat=repeat,
                                runtime_seconds=seconds, pool_startup_seconds=startup,
                                correctness_passed=True))
                save_csv(out/"raw_timings.csv",raw)
                save_csv(out/"summary.csv",summarise(raw,baseline,not issues))
                print(f"{len(raw)}/{len(configs)*args.repeats}: {n} {name} p={p} chunk={chunk} {mode} {seconds:.4f}s",flush=True)
        for p in args.baseline.iterdir():
            if p.is_file() and digest(p) != baseline_hashes[p.name]:
                raise AssertionError("Baseline files changed during experiment")
        state = json.loads((out/"run_info.json").read_text(encoding="utf-8"))
        state.update(status="complete", timed_runs=len(raw), correctness_cases=len(checks))
        dump_json(out/"run_info.json",state)
    except BaseException as exc:
        dump_json(out/"failure.json", {"type":type(exc).__name__,"message":str(exc)})
        raise
    print(f"Completed. Send the entire folder: {out.resolve()}",flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
