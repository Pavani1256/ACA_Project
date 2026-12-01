#!/usr/bin/env python3
"""Check a Hartbreaker-generated litmus test for per-location coherence violations.

Hartbreaker (USE_ADDR_REGS, Dartagnan backend) writes each failing step as a litmus test
under run-data/litmus/. Every store writes a unique value, so from the `exists` clause we
know which write each load read. RVWMO requires, for every address, one total coherence
order (co) of the writes that all harts agree with (SC per location). Per hart and per
address, consecutive accesses in program order imply co edges:

  W(v1) po W(v2)   ->  v1 <co v2
  W(v)  po R(r)    ->  r == v  or  v <co r        (CoWR)
  R(r)  po W(v)    ->  r <co v                     (CoRW)
  R(r1) po R(r2)   ->  r1 == r2 or r1 <co r2       (CoRR, the N1 rule)

with the initial value 0 first in co. A cycle in these edges means the observed outcome is
forbidden by RVWMO regardless of fences or ppo: a coherence bug. If no cycle is found, the
violation Dartagnan reported involves ordering (ppo/fences) across addresses instead.

Address registers: x2..x5 hold fixed addresses; `or xA, xA, xZ` with xZ = xor(x,x) = 0 only
adds a dependency and leaves the address unchanged.

Usage: python3 coherence_check.py <file.litmus>
"""
import re
import sys
from collections import defaultdict

src = open(sys.argv[1]).read()
init = re.search(r"\{(.*?)\}", src, re.S).group(1)
prog = src[src.index("P0"):src.index("exists")].splitlines()[1:]
exists = src[src.index("exists"):]
vals = {(int(h), f"x{r}"): int(v) for h, r, v in re.findall(r"(\d+):x(\d+)=(\d+)", exists)}

nharts = len(src[src.index("P0"):].splitlines()[0].split("|"))
addr_of = defaultdict(dict)
for h, r, a in re.findall(r"(\d+):(x\d+)=(\w+)", init):
    addr_of[int(h)][r] = a

events = {h: [] for h in range(nharts)}  # (kind, addr, value, line)
for lineno, line in enumerate(prog):
    cols = [c.strip().rstrip(";").strip() for c in line.split("|")]
    for h, ins in enumerate(cols[:nharts]):
        if not ins:
            continue
        m = re.match(r"(\w[\w.]*)\s*(.*)", ins)
        op, args = m.group(1), [a.strip() for a in m.group(2).split(",")] if m.group(2) else []
        regs = events[h]
        if op == "li":
            addr_of[h].setdefault("_li", {})[args[0]] = int(args[1])
        elif op == "sw":
            v = addr_of[h]["_li"][args[0]]
            base = re.search(r"\((x\d+)\)", args[1]).group(1)
            regs.append(("W", addr_of[h][base], v, lineno))
        elif op == "lw":
            base = re.search(r"\((x\d+)\)", args[1]).group(1)
            regs.append(("R", addr_of[h][base], vals[(h, args[0])], lineno))

# writer of each value
writer = {}
for h, evs in events.items():
    for k, a, v, ln in evs:
        if k == "W":
            writer[v] = (h, a, ln)

bad = 0
for addr in sorted({e[1] for evs in events.values() for e in evs}):
    edges = defaultdict(set)  # u -> v : u <co v, with reason
    why = {}
    def add(u, v, reason):
        if u != v:
            edges[u].add(v)
            why.setdefault((u, v), reason)
    for h, evs in events.items():
        seq = [e for e in evs if e[1] == addr]
        for (k1, _, v1, l1), (k2, _, v2, l2) in zip(seq, seq[1:]):
            r = f"hart{h}: {k1}({v1})@line{l1} po {k2}({v2})@line{l2}"
            if k1 == "W" and k2 == "W": add(v1, v2, r)
            elif k1 == "W" and k2 == "R" and v1 != v2: add(v1, v2, r + " [CoWR]")
            elif k1 == "R" and k2 == "W": add(v1, v2, r + " [CoRW]")
            elif k1 == "R" and k2 == "R" and v1 != v2: add(v1, v2, r + " [CoRR]")
    for v in list(writer):
        if writer[v][1] == addr:
            add(0, v, "init first")
    # find a cycle (DFS)
    color, parent = {}, {}
    def dfs(u):
        color[u] = 1
        for w in edges[u]:
            if color.get(w) == 1:
                cyc = [w]; x = u
                while x != w:
                    cyc.append(x); x = parent[x]
                return list(reversed(cyc))
            if w not in color:
                parent[w] = u
                c = dfs(w)
                if c: return c
        color[u] = 2
        return None
    sys.setrecursionlimit(10000)
    for n in list(edges):
        if n not in color:
            cyc = dfs(n)
            if cyc:
                bad += 1
                print(f"COHERENCE CYCLE at address {addr}: values {' -> '.join(map(str, cyc + [cyc[0]]))}")
                for u, v in zip(cyc, cyc[1:] + cyc[:1]):
                    print(f"   {u} <co {v}   because {why[(u, v)]}")
                break
if not bad:
    print("no per-location coherence cycle: violation is ordering across addresses (ppo/fence)")
