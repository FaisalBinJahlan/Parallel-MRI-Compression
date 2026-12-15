"""Audit a completed run's coverage, arithmetic and unchanged reference files."""
import argparse
import itertools
import json
import math
import statistics
from collections import Counter,defaultdict
from pathlib import Path,PureWindowsPath

import stage3_benchmark as b


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",type=Path)
    args=p.parse_args()
    info=json.loads((args.run/"run_info.json").read_text(encoding="utf-8"))
    if info["status"]!="complete":raise ValueError("Incomplete run")
    baseline_dir=Path(info["baseline_directory"])
    # Portable package fallback if the original absolute checkout is unavailable.
    if not baseline_dir.is_dir():
        saved=info["baseline_directory"]
        folder=PureWindowsPath(saved).name if "\\" in saved else Path(saved).name
        baseline_dir=b.ROOT/"baselines"/folder
    _,workloads,baseline=b.load_baseline(baseline_dir)
    for name,expected in info["baseline_file_hashes"].items():
        if b.digest(baseline_dir/name)!=expected:raise ValueError("Historical baseline changed")
    if b.digest(b.ROOT/"stage3_benchmark.py")!=info["runner_sha256"]:
        raise ValueError("Runner differs from measured version")
    selected={n:workloads[n] for n in info["sizes"]}
    b.verify_images(b.ROOT/"dataset_subset",selected)
    raw=b.read_csv(args.run/"raw_timings.csv")
    summary=b.read_csv(args.run/"summary.csv")
    groups=defaultdict(list)
    for r in raw:
        size=int(r["workload_images"])
        if r["manifest_sha256"]!=workloads[size]["sha256"]:
            raise ValueError("Timed workload does not match baseline")
        if r["correctness_passed"]!="True":raise ValueError("Failed correctness prerequisite")
        key=(size,r["algorithm"],int(r["workers"]),int(r["chunksize"]),r["pool_mode"])
        groups[key].append(r)
    expected=set(itertools.product(info["sizes"],b.ALGORITHMS,info["workers"],
                                   set(info["chunksizes"]),set(info["pool_modes"])))
    if set(groups)!=expected or len(raw)!=len(expected)*info["repeats"]:
        raise ValueError("Missing or extra configurations")
    if len(summary)!=len(expected):raise ValueError("Incomplete summaries")
    summary_keys={(int(s["workload_images"]),s["algorithm"],int(s["workers"]),
                   int(s["chunksize"]),s["pool_mode"]) for s in summary}
    if summary_keys!=expected:raise ValueError("Duplicate or missing summary cells")
    for key,samples in groups.items():
        if Counter(int(r["repeat"]) for r in samples)!=Counter(range(1,info["repeats"]+1)):
            raise ValueError("Invalid repetition coverage")
        if any(not math.isfinite(float(r["runtime_seconds"])) or float(r["runtime_seconds"])<=0 for r in samples):
            raise ValueError("Invalid recorded runtime")
    for s in summary:
        key=(int(s["workload_images"]),s["algorithm"],int(s["workers"]),int(s["chunksize"]),s["pool_mode"])
        samples=groups[key]
        times=[float(r["runtime_seconds"]) for r in samples]
        mean=statistics.mean(times)
        old=float(baseline[key[:2]]["mean_seconds"])
        required={"mean_seconds":mean,"median_seconds":statistics.median(times),
                  "stdev_seconds":statistics.stdev(times) if len(times)>1 else 0,
                  "submitted_sequential_seconds":old,"throughput_images_s":key[0]/mean}
        if not info["compatibility_issues"]:
            required.update(historical_speedup=old/mean,worker_efficiency_percent=100*old/mean/key[2])
        elif s["historical_speedup"] or s["worker_efficiency_percent"]:
            raise ValueError("Incompatible baseline produced derived ratios")
        for field,value in required.items():
            if not math.isclose(float(s[field]),value,rel_tol=1e-12,abs_tol=1e-12):
                raise ValueError(f"Incorrect summary arithmetic: {field}")
    checks=json.loads((args.run/"correctness.json").read_text(encoding="utf-8"))
    if len(checks)!=info["correctness_cases"] or not all(c["exact_parallel_match"] for c in checks):
        raise ValueError("Incorrect validation evidence")
    for c in checks:
        if c["algorithm"] in ("Huffman","RLE") and c["mse"]!=0:
            raise ValueError("Lossless check failed")
    result={"status":"passed","timed_batches":len(raw),"complete_configurations":len(expected),
            "correctness_cases":len(checks),"runner_matches_measured_hash":True,
            "submitted_baseline_unchanged":True,"images_still_match":True,
            "coverage_and_summary_arithmetic_verified":True}
    b.dump_json(args.run/"audit.json",result)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
