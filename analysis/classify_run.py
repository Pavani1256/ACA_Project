#!/usr/bin/env python3
"""Classify every program of a campaign run into a clear category.

For each record in run-data/campaigns/<profile>/<run_id>.jsonl:
  pass            Dartagnan: the observed outcome is allowed by RVWMO (legal nondeterminism).
  ADDR_MISMATCH   Violation reported, but some store went to a different address in hardware
                  than Hartbreaker recorded -> the generated litmus test describes the wrong
                  program, so the verdict is not trustworthy (false-alarm class of smoke seed 0).
  N1_CANDIDATE    Violation with a per-address coherence cycle (CoRR etc.) and no address
                  mismatch -> the N1 bug pattern (NaxRiscv issue #147).
  ORDERING        Violation, no mismatch, no coherence cycle -> ppo/fence ordering across
                  addresses; needs manual triage.
  NO_DATA         Violation but litmus/trace files missing.
  rtl_timeout / error / ...  as reported by campaign.py.

Address check: Hartbreaker's failure text lists, per hart and in order, each sw with its
`dest` address; the litmus test lists the same sw's in order with unique values (li x1, v).
The raw NaxRiscv trace ("rv store com <hart> <id> <size> <addr> <value>") gives where each
value really went. A test store whose value lands only at another test address = mismatch.

Usage: python3 classify_run.py <profile_dir> <run_id> [--traces DIR] [--litmus DIR]
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("profile_dir")
ap.add_argument("run_id")
ap.add_argument("--traces")
ap.add_argument("--litmus")
args = ap.parse_args()
data = os.path.abspath(os.path.join(args.profile_dir, "..", ".."))
traces = args.traces or os.path.join(data, "traces", args.run_id)
litdir = args.litmus or os.path.join(data, "litmus")


def hb_stores(fail_txt):
    """Per hart, ordered list of sw dest addresses (Hartbreaker's view)."""
    out, hart = defaultdict(list), None
    for line in fail_txt.splitlines():
        m = re.match(r"HART(\d+):", line)
        if m:
            hart = int(m.group(1)); continue
        m = re.match(r"s[bhwd]\s+exec @(0x[0-9a-f]+) dest: (0x[0-9a-f]+)", line)
        if m and hart is not None:
            out[hart].append((int(m.group(1), 16), int(m.group(2), 16)))
    return out


def lit_store_values(lit):
    """Per hart, ordered list of stored values in the litmus program."""
    prog = lit[lit.index("P0"):lit.index("exists")].splitlines()
    n = len(prog[0].split("|"))
    li, out = defaultdict(dict), defaultdict(list)
    for line in prog[1:]:
        for h, ins in enumerate([c.strip().rstrip(";").strip() for c in line.split("|")][:n]):
            m = re.match(r"li (x\d+), (\d+)", ins)
            if m:
                li[h][m.group(1)] = int(m.group(2))
            m = re.match(r"s[bhwd] (x\d+),", ins)
            if m:
                out[h].append(li[h][m.group(1)])
    return out


def hw_stores(trace_txt):
    out = defaultdict(list)  # hart -> [(addr, value)]
    for m in re.finditer(r"^rv store com (\d+) \d+ \d+ ([0-9a-f]+) ([0-9a-f]+)$", trace_txt, re.M):
        out[int(m.group(1))].append((int(m.group(2), 16), int(m.group(3), 16)))
    return out


def addr_mismatches(fail_txt, lit, trace_txt):
    hb, lv, hw = hb_stores(fail_txt), lit_store_values(lit), hw_stores(trace_txt)
    test_addrs = {d for h in hb for _, d in hb[h]}
    bad = []
    for h in hb:
        if len(hb[h]) != len(lv[h]):
            bad.append(f"hart{h}: {len(hb[h])} sw in Hartbreaker vs {len(lv[h])} in litmus")
            continue
        for (pc, dest), v in zip(hb[h], lv[h]):
            got = {a for a, val in hw[h] if val == v and a in test_addrs}
            if got and dest not in got:
                bad.append(f"hart{h} sw@{pc:#x} value {v}: Hartbreaker {dest:#x}, "
                           f"hardware {', '.join(hex(a) for a in sorted(got))}")
    return bad


def coherence(litpath):
    r = subprocess.run([sys.executable, os.path.join(HERE, "coherence_check.py"), litpath],
                       capture_output=True, text=True)
    return r.stdout.strip() if "COHERENCE CYCLE" in r.stdout else None


# [addr-fix runs] number of Hartbreaker addresses corrected from the trace, per seed
fixes = Counter()
fixlog = os.path.join(args.profile_dir, f"{args.run_id}_addrfix.jsonl")
if os.path.exists(fixlog):
    for line in open(fixlog):
        d = json.loads(line)
        m = re.search(r"_naxriscv_(\d+)_", d.get("elf") or "")
        if m:
            # older log lines compared absolute hw addresses with offset dests: count real ones only
            fixes[int(m.group(1))] += sum(
                1 for f in d["fixes"]
                if int(f["hw"], 16) - (0 if f.get("offsets") else 0x80000000) != int(f["hb"], 16))

rows, counts = [], Counter()
log = os.path.join(args.profile_dir, f"{args.run_id}.jsonl")
for line in open(log):
    rec = json.loads(line)
    if "seed" not in rec:
        continue
    seed, cat, detail = rec["seed"], rec["outcome"], ""
    if rec["outcome"] == "mcm_violation":
        fail = open(os.path.join(args.profile_dir, "failures", f"{args.run_id}_seed{seed}.txt")).read()
        step = re.search(r"Found MCM violation in step: (\d+)", fail).group(1)
        lits = glob.glob(os.path.join(litdir, f"step{step}_*_naxriscv_{seed}_*.litmus"))
        trs = glob.glob(os.path.join(traces, f"rtl*_naxriscv_{seed}_*.tracer.log"))
        if not lits or not trs:
            cat, detail = "NO_DATA", f"litmus={len(lits)} trace={len(trs)}"
        else:
            lit = open(lits[0]).read()
            mm = addr_mismatches(fail, lit, open(trs[0]).read())
            cyc = coherence(lits[0])
            if mm:
                cat = "ADDR_MISMATCH"
                detail = f"{len(mm)} stores misplaced, e.g. {mm[0]}" + ("; also coherence cycle" if cyc else "")
            elif cyc:
                cat, detail = "N1_CANDIDATE", cyc.splitlines()[0]
            else:
                cat = "ORDERING"
    counts[cat] += 1
    if fixes.get(seed) and seed in fixes:
        detail = (detail + "; " if detail else "") + f"{fixes[seed]} addresses corrected from trace"
    rows.append((seed, cat, rec.get("dur_s"), detail))

print(f"{'seed':>6}  {'category':<14} {'dur_s':>7}  detail")
for s, c, d, x in rows:
    print(f"{s:>6}  {c:<14} {d!s:>7}  {x}")
print("\nSUMMARY:", ", ".join(f"{k}={v}" for k, v in counts.most_common()), f"(total {len(rows)})")
