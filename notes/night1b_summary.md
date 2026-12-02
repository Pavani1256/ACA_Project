# Campaign night1b summary (NaxRiscv, bug N1)

Laptop (Intel i5-1135G7, 8 threads, 7.5 GB RAM), `naxriscv_mcm` profile, Dartagnan backend,
2 workers, seeds 1000-1158, address correction on (`ACA_FIX_ADDRS`), 2026-12-01 19:16 to
2026-12-02 06:51 (41,725 s wall, ~23 core-hours).

| outcome | programs |
|---|---|
| pass (outcome allowed by RVWMO) | 157 |
| N1_CANDIDATE, confirmed in the raw trace | 2 (seeds 1030, 1151) |
| ADDR_MISMATCH / ORDERING / error / timeout | 0 |
| **total** | **159** |

- Throughput: 8.7 min per program on average (max 18.6), ~13.7 programs/hour with 2 workers.
- Time to exposure: first hit after 2.35 h wall (~4.7 core-hours, program 31); second after a
  further ~8.8 h wall (~17.6 core-hours). Two hits are too few for a reliable median; the paper
  reports roughly 1-4 core-hours per N1 exposure.
- Both hits: same mechanism (younger same-address load commits a stale value after the older
  load re-executes and sees a newer write), see `n1_hit_seed1030.md`.
- Hartbreaker recorded wrong addresses in 34 of 159 programs (21 %); our correction from the
  trace removed all resulting false alarms (before the fix, `night1` flagged 7 of 25 programs).
  See `addr_mismatch_rootcause.md`.
- Earlier run `night1` (same seeds 1000-1024, no fix): pass 17, ADDR_MISMATCH 7, error 1
  (orphaned-container memory leak, also fixed).
