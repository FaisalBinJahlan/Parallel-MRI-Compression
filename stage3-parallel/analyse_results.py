"""Create figures and tables from completed Stage 3 runs only."""
import argparse
import csv
import json
from pathlib import Path

import stage3_benchmark as bench
import matplotlib.pyplot as plt


def historical_control_note(rows):
    controls=[r for r in rows if int(r["workers"])==1 and r["pool_mode"]=="cold"
              and r["historical_speedup"] and float(r["historical_speedup"])>1]
    if not controls:return ""
    cases="; ".join(f"{r['algorithm']}, {r['workload_images']} images: {float(r['historical_speedup']):.2f}x"
                    for r in controls)
    return ("One-worker controls already exceed the historical reference in some cells ("+cases+
            "). One worker adds no image-level concurrency. Ratios above parity in these controls "
            "show historical-condition effects; derived efficiencies above 100% must not be presented "
            "as proof of superlinear parallelization. The historical best ratios cannot be attributed "
            "entirely to adding workers.")


def analyse(run, output):
    info=json.loads((run/"run_info.json").read_text(encoding="utf-8"))
    if info["status"]!="complete":
        raise ValueError(f"Incomplete run: {run}")
    rows=bench.read_csv(run/"summary.csv")
    expected=(len(info["sizes"])*len(bench.ALGORITHMS)*len(info["workers"])*
              len(set(info["chunksizes"]))*len(set(info["pool_modes"])))
    if len(rows)!=expected or any(int(r["repeats"])!=info["repeats"] for r in rows):
        raise ValueError("Incomplete configuration coverage")
    output.mkdir(parents=True,exist_ok=False)
    best=[]
    for mode in info["pool_modes"]:
        for name in bench.ALGORITHMS:
            data=[r for r in rows if r["algorithm"]==name and r["pool_mode"]==mode]
            fig,axes=plt.subplots(2,2,figsize=(12,8),layout="constrained")
            for size in info["sizes"]:
                subset=[r for r in data if int(r["workload_images"])==size]
                winner=min(subset,key=lambda r:float(r["mean_seconds"]))
                best.append(dict(member=info["member"],cpu=info["current_system"]["cpu_model"],
                                 architecture=info["current_system"]["architecture"],**winner))
                for chunk in sorted(set(info["chunksizes"])):
                    series=sorted([r for r in subset if int(r["chunksize"])==chunk],key=lambda r:int(r["workers"]))
                    x=[int(r["workers"]) for r in series]
                    label=f"{size} images, chunk={chunk}"
                    axes[0,0].errorbar(x,[float(r["mean_seconds"]) for r in series],
                                      yerr=[float(r["stdev_seconds"]) for r in series],
                                      marker="o",capsize=3,label=label)
                    axes[1,1].plot(x,[float(r["throughput_images_s"]) for r in series],marker="o",label=label)
                    if all(r["historical_speedup"] for r in series):
                        axes[0,1].plot(x,[float(r["historical_speedup"]) for r in series],marker="o",label=label)
                        axes[1,0].plot(x,[float(r["worker_efficiency_percent"]) for r in series],marker="o",label=label)
            titles=[("Mean runtime (seconds)",axes[0,0]),("Historical speedup",axes[0,1]),
                    ("Worker efficiency (%)",axes[1,0]),("Throughput (images/second)",axes[1,1])]
            for title,ax in titles:
                ax.set_title(title);ax.set_xlabel("Worker processes");ax.grid(alpha=.25)
                if ax.get_legend_handles_labels()[0]:ax.legend(fontsize=8)
            axes[0,1].axhline(1,color="gray",linestyle="--",linewidth=1)
            fig.suptitle(f"{info['member']} | {name} | {mode}\n"+
                         ("New pool per batch: startup and shutdown included" if mode=="cold" else
                          "Ready pool: startup and shutdown excluded; separate experiment"))
            fig.savefig(output/(name.lower().replace(" ","_")+"_"+mode+".png"),dpi=170)
            plt.close(fig)
    bench.save_csv(output/"best_measured.csv",best)
    text=[f"# Measured Stage 3 results: {info['member']}","",
          f"CPU: {info['current_system']['cpu_model']}. Architecture: {info['current_system']['architecture']}.","",
          f"{info['timed_runs']} timed batches; {info['repeats']} repetitions per configuration. "
          f"{info['correctness_cases']} image/algorithm cases matched untimed sequential reference outputs.","",
          "Submitted Stage 1 means are preserved. Ratios use historical measurements, not a new sequential run.","",
          "| Images | Algorithm | Pool | Best measured workers | Chunk | Mean s | SD s | Submitted seq s | Historical ratio | Efficiency % |",
          "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in best:
        ratio=f"{float(row['historical_speedup']):.3f}" if row["historical_speedup"] else "unavailable"
        eff=f"{float(row['worker_efficiency_percent']):.1f}" if row["worker_efficiency_percent"] else "unavailable"
        text.append(f"| {row['workload_images']} | {row['algorithm']} | {row['pool_mode']} | {row['workers']} | {row['chunksize']} | "
                    f"{float(row['mean_seconds']):.6f} | {float(row['stdev_seconds']):.6f} | "
                    f"{float(row['submitted_sequential_seconds']):.6f} | {ratio} | {eff} |")
    text += ["", "## Interpretation limits", "", historical_control_note(rows), "",
             "Best measured means best among the configurations tested, not a guaranteed global optimum. "
             "Three repetitions describe variability; they do not establish statistical significance. "
             "A ratio below 1 is a slowdown. Do not discard it or replace the submitted baseline.","",
             "Cold-pool and ready-pool results have different timing scopes and must be reported separately. "
             "Worker efficiency is per requested process, not per physical core; heterogeneous CPUs contain unequal cores.","",
             "Old native-library thread settings, Pillow versions and image-byte hashes were not saved in Stage 1. "
             "Current input bytes match Assignment 2 and ordered paths match the submitted Stage 1 manifests. "
             "The historical comparison can still be affected by system load, thermals, OS updates and unrecorded settings.","",
             "Do not pool cross-machine times into one speedup calculation. Each member uses their own submitted baseline."]
    (output/"RESULTS.md").write_text("\n".join(text)+"\n",encoding="utf-8")
    return best


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",nargs="+",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():raise ValueError("Choose a fresh output directory")
    args.output.mkdir(parents=True)
    combined=[]
    for run in args.runs:
        combined.extend(analyse(run,args.output/run.name))
    bench.save_csv(args.output/"team_best_measured.csv",combined)
    print(f"Created figures, measured tables and result notes in {args.output.resolve()}")


if __name__=="__main__":main()
