#!/usr/bin/env python3
"""Summarize campaign JSONL logs written by scripts/campaign.py.

Usage: python analysis/summarize.py <run-data/campaigns/<profile>> [--out campaigns/<name>/summary.json] [--plot]

Reports per profile:
  - outcome counts (pass / mcm_violation / mcm_mismatch / rtl_timeout / solver_timeout / error)
  - throughput: programs/hour, mean seconds per program
  - time-to-exposure (TTE) per run in core-hours = wall time of first bug x workers
    (same definition as upstream's tests/stats_tte, which multiplies by core count)
"""
import argparse
import glob
import json
import os
import statistics as st
from collections import Counter

BUG = {"mcm_violation", "mcm_mismatch", "rtl_timeout"}


def load(path):
    meta, recs, end = {}, [], {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if "meta" in d:
                meta = d["meta"]
            elif "end" in d:
                end = d["end"]
            else:
                recs.append(d)
    return meta, recs, end


def summarize(run_dir):
    runs, counts = [], Counter()
    total_programs, total_wall_core_s = 0, 0.0
    durs = []
    for path in sorted(glob.glob(os.path.join(run_dir, "*.jsonl"))):
        meta, recs, end = load(path)
        if not recs:
            continue
        w = meta.get("workers", recs[0].get("workers", 1))
        wall = end.get("wall_s", max(r["t_wall_s"] for r in recs))
        c = Counter(r["outcome"] for r in recs)
        counts.update(c)
        total_programs += len(recs)
        total_wall_core_s += wall * w
        durs += [r["dur_s"] for r in recs if r["outcome"] == "pass"]
        bugs = [r for r in recs if r["outcome"] in BUG]
        first = min(bugs, key=lambda r: r["t_wall_s"]) if bugs else None
        runs.append(dict(
            run_id=meta.get("run_id", os.path.basename(path)),
            workers=w, wall_s=wall, programs=len(recs), outcomes=dict(c),
            first_bug_seed=first["seed"] if first else None,
            first_bug_outcome=first["outcome"] if first else None,
            tte_core_hours=round(first["t_wall_s"] * w / 3600, 3) if first else None,
            config=meta,
        ))
    ttes = [r["tte_core_hours"] for r in runs if r["tte_core_hours"] is not None]
    return dict(
        runs=runs,
        outcome_counts=dict(counts),
        programs=total_programs,
        core_hours=round(total_wall_core_s / 3600, 2),
        programs_per_core_hour=round(total_programs / (total_wall_core_s / 3600), 2)
        if total_wall_core_s else None,
        mean_pass_dur_s=round(st.mean(durs), 1) if durs else None,
        runs_with_bug=len(ttes), total_runs=len(runs),
        tte_core_hours_median=round(st.median(ttes), 3) if ttes else None,
        tte_core_hours_all=ttes,
    )


def plot(summary, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
    oc = summary["outcome_counts"]
    ax[0].bar(list(oc), list(oc.values()))
    ax[0].set_title("Outcomes")
    ax[0].tick_params(axis="x", rotation=30)
    ttes = summary["tte_core_hours_all"]
    if ttes:
        ax[1].boxplot(ttes)
    ax[1].set_title("Time to exposure (core-hours)")
    fig.tight_layout()
    fig.savefig(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--out")
    ap.add_argument("--plot", action="store_true")
    a = ap.parse_args()
    s = summarize(a.run_dir)
    print(json.dumps({k: v for k, v in s.items() if k != "runs"}, indent=2))
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w") as f:
            json.dump(s, f, indent=2)
        if a.plot:
            plot(s, os.path.splitext(a.out)[0] + ".png")


if __name__ == "__main__":
    main()
