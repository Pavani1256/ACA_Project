# N1 reproduced: NaxRiscv CoRR violation (campaign night1b, seed 1030, 2026-12-01)

**Verdict: genuine NaxRiscv memory-model bug N1 (issue #147), confirmed in the raw RTL trace.**
Evidence archived in `run-data/n1_hits/seed1030/` (litmus, failure text, tracer.log, ELF).

## How it was reported
- Campaign `night1b` (naxriscv_mcm, Dartagnan, 2 workers, address fix on), program 31 of the run.
- Dartagnan: `Found MCM violation in step: 1`.
- `analysis/coherence_check.py`: `COHERENCE CYCLE at address b: values 125 -> 134 -> 125`
  (hart 0, CoRR twice). `ADDR_MISMATCH` excluded: 0 address corrections for this seed.
- Time to exposure: t_wall 8448 s with 2 workers = 2.35 h wall, **~4.7 core-hours** (paper: 1-4
  core-hours per N1 exposure). Note the run started at seed 1000, so this includes re-running
  seeds already tested in `night1`.

## Litmus view (step 1, hart 0, address b)
```
sw 134 -> b          (hart 0's own store)
lw b -> 134          own store
lw b -> 125          hart 2's store, so 125 is co-after 134
lw b -> 134          older value again: forbidden by CoRR (RVWMO, any fences)
```

## Raw NaxRiscv trace (b = 0x80026280; LSU load slots 4, 5, 6 of hart 0, in program order)
| trace event | meaning |
|---|---|
| `rv load exe 0 4 ... 86`, `rv load com 0 4` | load 4 (PC 0x80003b2c) reads 134 |
| `rv load exe 0 5 ... 0`, then `... 86` | load 5 (PC 0x80003b40, older) executes, replays |
| `rv load exe 0 6 ... 86` | **load 6 (PC 0x80003b48, younger) executes early, reads 134** |
| `rv store com 2 8..13 ... 78..7d` | hart 2 commits stores 120..125 to b |
| `rv load exe 0 5 ... 7d`, `rv load com 0 5` | load 5 re-executes, reads **125**, commits |
| `rv load com 0 6` | **load 6 commits its stale 134 without being re-executed** |

The younger load was not squashed when the older same-address load re-executed and observed a
newer write. This matches the NaxRiscv maintainer's diagnosis in issue #147: "Nax L1 cache
doesn't fully implement RVWMO CoRR in its LSU. There is no ordering load -> load, only between
store -> load/store".

## Why this is a bug and not legal nondeterminism
Every outcome here is about one address. RVWMO requires a single coherence order per address
that all harts respect; reading 125 and then 134 means 125 <co 134, while reading 134 then 125
(earlier, same hart) means 134 <co 125. No interleaving or relaxed ordering allows both, and no
fence is needed for this rule. Compare the `ADDR_MISMATCH` cases (`addr_mismatch_rootcause.md`),
where the reported violation disappeared once the litmus test described the program that ran.

## Second hit: seed 1151 (same campaign)
- Program 152 of `night1b`, t_wall 39958 s (11.1 h wall, ~22 core-hours since the run started;
  ~8.8 h wall / ~17.6 core-hours after the first hit). Evidence: `run-data/n1_hits/seed1151/`.
- Litmus: hart 1 reads address e as 169, then 138, then 169 (CoRR cycle 138 -> 169 -> 138).
- Raw trace, all at 0x80007fe0 (so independent of the address correction, although 158 other
  addresses in this program were corrected): hart 1 load slot 4 (younger) executes early and reads
  169; hart 2 commits 138; load slot 3 (older) re-executes and reads 138, commits; slot 4 is never
  re-executed and commits the stale 169. Same mechanism as seed 1030.
