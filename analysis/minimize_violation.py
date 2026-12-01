#!/usr/bin/env python3
"""Shrink a failing Hartbreaker litmus test to a minimal forbidden core.

Dartagnan says FAIL when the `exists` outcome (the load values the CPU produced) is not
reachable under RVWMO. Dropping conjuncts makes the condition weaker; if it is still FAIL,
the dropped loads were not needed to make the outcome illegal. Classic ddmin over the
conjuncts gives a 1-minimal set of load values that RVWMO forbids together. Then unused
trailing instructions are not removed (the program stays as generated), so the core is
read together with the program text.

Run inside the `run` container (needs Java + Dat3M):
  python3 minimize_violation.py <in.litmus> <out.litmus>
"""
import os
import re
import subprocess
import sys
import tempfile

DAT = os.environ.get("DAT3M_HOME", "/opt/Dat3M")
src_path, out_path = sys.argv[1], sys.argv[2]
src = open(src_path).read()
head = src[:src.index("exists")]
conj = re.findall(r"\d+:x\d+=\d+", src[src.index("exists"):])
calls = 0


def forbidden(cs):
    global calls
    calls += 1
    body = head + "exists\n(" + " /\\ ".join(cs) + ")\n"
    with tempfile.NamedTemporaryFile("w", suffix=".litmus", delete=False, dir=os.path.dirname(out_path)) as f:
        f.write(body)
        p = f.name
    try:
        r = subprocess.run(["java", "-jar", "dartagnan/target/dartagnan.jar", "--property=program_spec",
                            "cat/riscv.cat", p], capture_output=True, text=True, cwd=DAT)
    finally:
        os.remove(p)
    res = [l for l in r.stdout.splitlines() if l.startswith("Result")]
    ok = bool(res) and "FAIL" in res[0]
    print(f"  [{calls}] {len(cs)} conjuncts -> {'FAIL (forbidden)' if ok else 'PASS'}", flush=True)
    return ok


assert forbidden(conj), "input is not a violation"
n = 2
while len(conj) >= 2:
    chunk = max(1, len(conj) // n)
    parts = [conj[i:i + chunk] for i in range(0, len(conj), chunk)]
    reduced = False
    for i in range(len(parts)):
        comp = [c for j, p in enumerate(parts) if j != i for c in p]
        if comp and forbidden(comp):
            conj, n, reduced = comp, max(n - 1, 2), True
            break
    if not reduced:
        if chunk == 1:
            break
        n = min(len(conj), n * 2)

with open(out_path, "w") as f:
    f.write(head + "exists\n(" + " /\\ ".join(conj) + ")\n")
core = " /\\ ".join(conj)
print(f"MINIMAL CORE ({len(conj)} load values, {calls} Dartagnan calls): {core}")
