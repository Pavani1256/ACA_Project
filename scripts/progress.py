#!/usr/bin/env python3
"""Live progress tracker for a campaign run.

  python3 scripts/progress.py <run-id> --profile <profile>   # refresh every 30 s (Ctrl+C to quit)
  python3 scripts/progress.py n2a --profile naxriscv_int --once   # print once
  python3 scripts/progress.py smoke --profile naxriscv_mcm --every 10
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("run_id", nargs="?", default="night1b")
ap.add_argument("--profile", default="naxriscv_mcm")
ap.add_argument("--every", type=int, default=30)
ap.add_argument("--once", action="store_true")
a = ap.parse_args()
pdir = os.path.join(ROOT, "run-data", "campaigns", a.profile)
log = os.path.join(pdir, f"{a.run_id}.jsonl")
G, Y, R, B, D, X = "\033[32m", "\033[33m", "\033[31m", "\033[1m", "\033[2m", "\033[0m"


def bar(frac, width=40):
    frac = max(0.0, min(1.0, frac))
    full = int(frac * width)
    return "█" * full + "░" * (width - full)


def fmt(sec):
    sec = int(max(0, sec))
    return f"{sec // 3600}h {sec % 3600 // 60:02d}m"


def running():
    try:
        out = subprocess.run(["docker", "ps", "--format", "{{.Image}}"], capture_output=True,
                             text=True, timeout=10).stdout.split()
        return out.count("run:v1"), out.count("naxriscv:v1")
    except Exception:
        return None, None


def mem_avail_gb():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) / 1e6


def classes():
    try:
        out = subprocess.run([sys.executable, os.path.join(ROOT, "analysis", "classify_run.py"),
                              pdir, a.run_id], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r"SUMMARY: (.*) \(total", out)
        return m.group(1) if m else "?"
    except Exception as e:
        return f"classifier failed: {e}"


def render():
    if not os.path.exists(log):
        return f"no log yet: {log}"
    lines = [json.loads(l) for l in open(log) if l.strip()]
    meta = lines[0]["meta"]
    recs = [r for r in lines if "seed" in r]
    ended = any("end" in r for r in lines)
    st = os.stat(log)
    start = getattr(st, "st_birthtime", None) or (st.st_mtime - (recs[-1]["t_wall_s"] if recs else 0))
    budget = meta["budget_hours"] * 3600
    elapsed = time.time() - start
    n = len(recs)
    viol = sum(r["outcome"] != "pass" for r in recs)
    avg = sum(r["dur_s"] for r in recs) / n if n else None
    rate = n / elapsed * 3600 if n and elapsed > 0 else 0
    est_total = int(rate * budget / 3600) if rate else None
    nrun, nsim = running()
    state = (f"{G}FINISHED{X}" if ended else
             f"{G}RUNNING{X}" if nrun else f"{R}NOT RUNNING (stopped/crashed?){X}")
    end_at = dt.datetime.fromtimestamp(start + budget).strftime("%a %H:%M")
    out = [
        f"{B}Campaign {a.run_id}{X}  ({a.profile}, {meta['workers']} workers, {meta['budget_hours']} h budget)   {state}",
        "",
        f"  Time      {bar(elapsed / budget)} {min(100, 100 * elapsed / budget):5.1f}%",
        f"            elapsed {fmt(elapsed)}   remaining {fmt(budget - elapsed)}   ends ~{end_at}",
        f"  Programs  {n} done" + (f"  (~{est_total} expected by the end)" if est_total else "")
        + (f"   avg {avg / 60:.1f} min/program, {rate:.1f}/hour" if avg else ""),
        f"  Results   {G}pass {n - viol}{X}   {Y if viol else ''}flagged {viol}{X if viol else ''}",
    ]
    if viol:
        out.append(f"  Classes   {classes()}")
    out += ["", f"  {D}Last programs:{X}"]
    for r in recs[-5:][::-1]:
        c = G if r["outcome"] == "pass" else Y
        out.append(f"    seed {r['seed']:>5}  {c}{r['outcome']:<14}{X} {r['dur_s'] / 60:5.1f} min")
    if not recs:
        out.append(f"    {D}(first results after ~5 min){X}")
    ma = mem_avail_gb()
    out += ["", f"  {D}Simulators running: {nsim}   RAM available: {ma:.1f} GB"
            + ("  <-- low!" if ma < 0.8 else "") + f"   updated {time.strftime('%H:%M:%S')}{X}"]
    return "\n".join(out)


if a.once:
    print(render())
else:
    try:
        while True:
            txt = render()
            print("\033[2J\033[H" + txt + f"\n\n  {D}refresh every {a.every}s, Ctrl+C to quit{X}", flush=True)
            time.sleep(a.every)
    except KeyboardInterrupt:
        pass
