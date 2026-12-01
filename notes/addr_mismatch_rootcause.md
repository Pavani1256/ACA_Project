# ADDR_MISMATCH false alarms: root cause and fix (2026-12-01)

## Symptom
In campaign `night1` (NaxRiscv, Dartagnan backend) 7 of 25 programs were reported as
`mcm_violation`, and in all 7 some stores/loads went to a different address in hardware than
Hartbreaker recorded (`analysis/classify_run.py` -> `ADDR_MISMATCH`). Smoke seed 0 was the
first case (see `triage_smoke_seed0.md`).

## Root cause: Hartbreaker bookkeeping, not NaxRiscv
Seed 1004 in detail (`run-data/triage/s1004/`):
1. The exact RTL ELF that NaxRiscv ran was executed on **Spike** (golden ISA model), with
   NaxRiscv's CLINT range mapped as RAM: `spike -l --log-commits -p3 --isa=rv64gc
   -m0x10010000:0x10000,0x80000000:0x80000000 <elf>`.
2. Per-hart PC streams of Spike and NaxRiscv are identical (spin loops collapsed;
   `analysis/pc_diverge.py`) up to the final synchronisation code.
3. At all mismatching stores (`sw a0,0(s0)`, PCs 0x800e2df8, 0x800e2f0c, 0x800e302c,
   0x800e3088) **Spike stores to 0x800d5e80, the same address as NaxRiscv**. Hartbreaker's record
   says 0x80094220.
4. `s0` is loaded once from the address table (slot 0x80000388 -> 0x800d5e80) and later only
   combined with zero registers (`add s0,s0,s6`, s6 = 0). 0x80094220 is the address of a
   different register (`s1`, slot 0x80000390).
So the program really accesses 0x800d5e80; Hartbreaker's internal record (`memop.dest`) for
those accesses is wrong. All runs were in M-mode without paging, so privilege/MMU settings in our
`cfg.json` are not involved. Our Spike (b185929, 27 May 2026) is from the same week as
Hartbreaker's last commit (29 May 2026).

## Fix (local patches in the upstream checkout, enabled with `ACA_FIX_ADDRS=1`)
- `rtlsim/parsesim.py` (`[ACA-addrfix]`): while parsing the NaxRiscv trace, record the real
  address of each load (`rv load exe ... <addr> <value>`) and store (`rv store com ... <addr>`) and
  overwrite `memop.dest` before the litmus test is built. Every correction is logged
  (`$ACA_ADDR_FIX_LOG`, one JSON line per program with old/new address), so a genuine NaxRiscv
  address bug would remain visible.
- `mcm/dartagnan.py` (`[ACA-addrfix]`): the litmus initial state also maps addresses a hart
  accesses after correction but that are not in its address-register map.
Caveat: this trusts the hardware's addresses. That was checked against Spike for seed 1004;
any surprising correction in the log can be re-checked the same way.

## Second issue found: orphaned simulator containers
When a NaxRiscv simulation hits Hartbreaker's 10-minute limit, only the `docker run` client is
killed; the container keeps running (memory leak, swap filled up) and leaves root-owned files,
so the temp-dir cleanup crashes (seed 1024 -> `error`). Patched in `rtlsim/fuzzsim.py`
(`[ACA-killonto]`): containers get a unique name and are removed on timeout, output made
removable.

Note: `memop.dest` is an offset from 0x80000000. The first night1b processes compared it with
absolute trace addresses, so their fix log also lists every unchanged access (litmus still
correct: all accesses consistently use absolute addresses). Patched to compare offsets; 
`classify_run.py` counts only real corrections for both log formats.

## First results with the fix (night1b, same seeds as night1)
| seed | night1 (no fix) | night1b (fix) | real corrections |
|---|---|---|---|
| 1000-1003, 1006 | pass | pass | 0 |
| 1004 | ADDR_MISMATCH | **pass** | 24 |
| 1005 | ADDR_MISMATCH | **pass** | 333 |

## Campaigns
`night1` stopped after 25 programs (pass 17, ADDR_MISMATCH 7, error 1). Restarted as
`night1b` with both fixes and the **same seeds from 1000**, giving a before/after comparison
for the 7 ADDR_MISMATCH programs.
