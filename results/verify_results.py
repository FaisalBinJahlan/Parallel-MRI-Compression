"""Verify the public benchmark data. No MRI processing or timing runs."""
from pathlib import Path
from collections import defaultdict, Counter
from statistics import mean, median, stdev
from math import isclose, isfinite
import hashlib, itertools, json

ROOT = Path(__file__).resolve().parent
def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))
def check(condition, message):
    if not condition:
        raise ValueError(message)
def same(a,b):
    return isclose(a,b,rel_tol=1e-10,abs_tol=1e-9)

for path,digest in read("checksums.json").items():
    check(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest, "Checksum: "+path)
baseline=read("data/approved_baseline.json")
trials=read("data/trials.json")
summary=read("data/summary.json")
validation=read("data/validation.json")
hardware=read("data/hardware.json")
members={f"Member {i:02d}" for i in range(1,11)}
algorithms={"Huffman","RLE","K-Means","ROI K-Means"}
check(set(baseline)==members and {r["member"] for r in hardware}==members,"Member labels")
check((len(trials),len(summary),len(validation),len(hardware))==(1440,480,4000,10),"Record counts")
groups=defaultdict(list)
def key(r):
    return r["member"],r["images"],r["algorithm"],r["workers"]
for row in trials:
    check(isfinite(row["seconds"]) and row["seconds"]>0,"Positive finite runtime")
    groups[key(row)].append(row)
expected=set(itertools.product(members,[20,50,100],algorithms,[1,2,4,8]))
check(set(groups)==expected,"Configuration coverage")
means={k:mean(r["seconds"] for r in rows) for k,rows in groups.items()}
check({key(r) for r in summary}==expected,"Summary coverage")
for k,rows in groups.items():
    check(Counter(r["repeat"] for r in rows)==Counter([1,2,3]),"Repetitions")
for row in summary:
    k=key(row);m,n,a,p=k
    values=[r["seconds"] for r in groups[k]]
    for field,value in {"mean_s":mean(values),"sample_sd_s":stdev(values),"median_s":median(values),"images_per_s":n/mean(values),"pool_scaling":means[m,n,a,1]/means[k]}.items():
        check(same(row[field],value),"Summary arithmetic: "+field)
    check(row["fastest"]==(p==min([1,2,4,8],key=lambda w:means[m,n,a,w])),"Fastest workers")
    if n==100:
        check(same(row["approved_s"],baseline[m][a]),"Approved baseline")
        check(same(row["stage1_speedup"],baseline[m][a]/means[k]),"Historical speedup")
        check(same(row["stage1_efficiency_pct"],100*baseline[m][a]/means[k]/p),"Historical efficiency")
    else:
        check(row["stage1_speedup"] is None and row["stage1_efficiency_pct"] is None,"Missing baseline rule")
def total(m,n,p):
    return sum(means[m,n,a,p] for a in algorithms)
totals=read("data/suite_totals.json")
check(len(totals)==120 and {(r["member"],r["images"],r["workers"]) for r in totals}==set(itertools.product(members,[20,50,100],[1,2,4,8])),"Combined coverage")
for row in totals:
    m,n,p=row["member"],row["images"],row["workers"]
    check(same(row["combined_seconds"],total(m,n,p)),"Combined runtime")
    check(same(row["pool_scaling"],total(m,n,1)/total(m,n,p)),"Combined scaling")
for m,n in itertools.product(members,[20,50,100]):
    check(min([1,2,4,8],key=lambda p:total(m,n,p))==8,"Combined winner")
check(Counter((r["member"],r["algorithm"]) for r in validation)==Counter({(m,a):100 for m,a in itertools.product(members,algorithms)}),"Validation coverage")
check(all(r["exact_match"] for r in validation),"Parallel reference reconstruction match")
check(all(r["mse"]==0 for r in validation if r["algorithm"] in {"Huffman","RLE"}),"Lossless reconstruction")
historical=median(sum(baseline[m].values())/total(m,100,8) for m in members)
pool=median(total(m,100,1)/total(m,100,8) for m in members)
print(f"PASS: 10 numbered members, 1,440 timings, 480 configurations, 4,000 correctness records.")
print(f"100-image medians: historical speedup {historical:.5f}x; pool scaling {pool:.5f}x.")
