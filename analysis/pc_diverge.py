#!/usr/bin/env python3
"""First per-hart PC divergence between a Spike -l log and a NaxRiscv tracer.log.
Usage: pc_diverge.py spike.log tracer.log [nharts]"""
import re, sys
from collections import defaultdict
sp, nx = defaultdict(list), defaultdict(list)
spx = defaultdict(dict)  # hart -> index -> exception text that followed
for line in open(sys.argv[1], errors="ignore"):
    m = re.match(r"core\s+(\d+): 0x([0-9a-f]+) \((0x[0-9a-f]+)\) (.*)", line)
    if m:
        sp[int(m.group(1))].append((int(m.group(2), 16), m.group(4).strip())); continue
    m = re.match(r"core\s+(\d+): exception (\S+)", line)
    if m:
        h = int(m.group(1)); spx[h][len(sp[h]) - 1] = m.group(2)
for line in open(sys.argv[2]):
    m = re.match(r"rv commit (\d+) ([0-9a-f]+)", line)
    if m:
        nx[int(m.group(1))].append(int(m.group(2), 16))
def collapse(seq, dis=None):
    """Drop immediate repetitions of short blocks (spin-wait loops, len<=4)."""
    out, od = [], []
    for i, x in enumerate(seq):
        out.append(x); od.append(dis[i] if dis else "")
        for L in (1, 2, 3, 4):
            if len(out) >= 2 * L and out[-L:] == out[-2 * L:-L]:
                del out[-L:]; del od[-L:]; break
    return out, od


for h in sorted(nx):
    s = [p for p, _ in sp[h] if p >= 0x80000000]
    sdis = [d for p, d in sp[h] if p >= 0x80000000]
    off = len(sp[h]) - len(s)
    # spike logs trapping instructions too; nax commits only completed ones -> drop trapping ones from spike
    keep = [i for i in range(len(s)) if (i + off) not in spx[h]]
    s2 = [s[i] for i in keep]; d2 = [sdis[i] for i in keep]
    s2, d2 = collapse(s2, d2)
    n, _ = collapse(nx[h])
    k = next((i for i in range(min(len(s2), len(n))) if s2[i] != n[i]), None)
    print(f"hart {h}: spike {len(s2)} instrs, nax {len(n)} commits", end="")
    if k is None:
        print("  -> identical over common prefix"); continue
    print(f"  -> FIRST DIVERGENCE at index {k}")
    for i in range(max(0, k - 8), k + 3):
        a = f"{s2[i]:#x} {d2[i]}" if i < len(s2) else "-"
        b = f"{n[i]:#x}" if i < len(n) else "-"
        print(f"   {'>>' if i == k else '  '} {i:6d} spike {a:<50} nax {b}")
