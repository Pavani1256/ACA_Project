# Status of NaxRiscv bug N1 (checked 2026-12-01)

**Conclusion: N1 is not fixed upstream. Build NaxRiscv master; no `NAX_COMMIT` pin is needed.**

## Evidence
- N1 is NaxRiscv issue #147 "LSU issue" (https://github.com/SpinalHDL/NaxRiscv/issues/147),
  opened 2025-10-15 by `bantierr` (signs as Quentin), most likely the paper's first author. Still **OPEN**.
- The maintainer (Dolu1990) traced it in the waveform and agreed:
  "Nax L1 cache doesn't fully implements RVWMO CoRR in its LSU. There is no ordering
  load -> load, only between store -> load/store".
- NaxRiscv's last commit is 9f452d5 (2026-01-23). Commits since the report touch FPU, CSR
  legality and the rvls/SpinalHDL submodules. **None touches `src/main/scala/naxriscv/lsu`**
  (last LSU change: 2024-02-05).
- Hartbreaker's last commit (414d2f5) is 2026-05-29, after NaxRiscv's last commit. So the current
  master is what the authors fuzzed.

## The bug (from the issue)
Hart 0, same address `a1`, with hart 1 storing 0 to the same address:
```
sd  a0, 0(a1)    # store 0x8006decc
lb  s2, 0(a1)    # reads 0xcc        (own store)
lbu s5, 0(a1)    # reads 0x0         (hart 1's store, newer in coherence order)
lwu sp, 0(a1)    # reads 0x8006decc  <- older value after a newer one: violates CoRR
```
A younger load to the same address returns a value that comes earlier in coherence order than
the value an older load returned. RVWMO forbids this (load value axiom + coherence; the CoRR
pattern in litmus/CoRR.litmus). Same-address loads *may* reorder only if they read the same
write (PPO rule 1 exception), which is not the case here.

## Consequences for the plan
- `scripts/build_naxriscv_pinned.sh` can run without `NAX_COMMIT`. Its warning ("bugs likely
  fixed") and the README caveat are wrong.
- The idea of using a "fixed NaxRiscv" as the control does not work: no fixed version exists.
  Control options: Rocket (`dualrocket`, needs the Chipyard build), or NaxRiscv run on programs that
  cannot show the pattern (e.g. fences between every pair of loads).
- Naming caveat: upstream's `plot_tte.py` labels the `naxriscv_mcm` time-to-exposure run as "N1",
  but `toleratebugs.py` uses the key "n1" to tolerate a CLINT-timing issue in interrupt runs
  (`naxriscv_int`). Confirm the N1/N2 numbering against the paper's bug table.
  **Resolved (2026-12-02):** paper Table IV: N1 = illegal load-load re-ordering, N2 = CLINT access
  size restriction. The "n1" key in `toleratebugs.py` is upstream's internal name; the flag makes MSIP
  writes `sb`, which is the N2 trigger (see `notes/n2_results.md`).
