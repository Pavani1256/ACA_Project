# N2 reproduced on NaxRiscv: CLINT access size restriction (2026-12-02)

**Verdict: N2 reproduced.** With upstream's `naxriscv_int` settings, every NaxRiscv program
(56/56 in run `n2b`, 2/2 in the smoke test) hangs after a byte store (`sb`) to the CLINT's MSIP
register raises a store access fault. Both `rtl_timeout` programs time out again when run alone.
The same 56 seeds all **pass** when MSIP is written with `sw` (control run `n2a`, 315/315 pass).
Time to first N2: the first program (≈10 min wall / 0.17 core-hours alone; 4.2 min / 0.28
core-hours in `n2b`). The paper's Fig. 15 gives ≈0 core-hours.

## What N2 is (paper)
Bordier, Kovats, Solt, Razavi, "HartBreaker: Deterministic Fuzzing of Multi-Hart RISC-V CPUs with
Non-Deterministic Programs", ISCA '26 (PDF on the ETH COMSEC project page, not committed).
- Table IV: NaxRiscv, "CLINT access size", **N2** (N1 = illegal load-load re-ordering).
- §V-D: "The RISC-V specification requires the CLINT to support store operations of any size (byte,
  halfword, or word). However, we found that NaxRiscv's CLINT implementation only accepts full-word
  stores, incorrectly raising an exception when a program attempts to use a store-byte instruction."
- Fig. 15: N2 time to exposure ≈ 0 core-hours over 20 runs (N1: ~1-4 core-hours).
- Upstream's `plot_tte.py` labels the `naxriscv_int` run "N2"; the Fig. 15 caption calls it "the
  NaxRiscv interrupt bug". The brief's "N2 = interrupt bug, the core hangs" is this bug: the hang is
  how the fault shows up in Hartbreaker's harness.
- First reported as NaxRiscv issue #142 (Jul 2025, by Q. Bordier): "Store to the CLINT using a store
  byte or half-word instruction does not work", from a fuzzer-generated 2-hart program. Maintainer:
  "Always use 32 bits access to peripherals that expect it ... It is by design." Closed without a
  code change. **The paper says N2 was "confirmed and fixed", but current master (9f452d5, which we
  built) still faults.**

### How upstream triggers it
`tests/stats_tte/main.py` configures `naxriscv_int` with
`tolerate_bug_for_bug_timing('naxriscv', 'n1', True)`. Despite the name, that flag
(`__TOLERATE_NAXRISCV_CLINT`) makes `proggen/instrgen/geninterruptop.py` (lines 350, 573) write MSIP
(send IPI, clear pending IPI) with **`sb` instead of `sw`**, which is the N2 trigger. Upstream's TTE
harness then counts any result containing "timeout" as N2 (every failed RTL run, because `run_rtl`
prefixes failures with `timeout for testcase:`).

NaxRiscv's CLINT (`SpinalHDL lib/misc/Clint.scala`) has a 32-bit TileLink slave port with no
partial-width support; a byte store returns a bus error, reported as store access fault (mcause 7).

## Machine
| | |
|---|---|
| Host | laptop, NixOS, Linux 6.18.44 |
| CPU | Intel Core i5-10300H, 4 cores / 8 threads |
| RAM | 15.5 GB (about 12 GB usable for the campaign), 20 GB swap |
| Disk | 79 GB free before setup, 37 GB after the images |
| Docker | 29.7.2, user in the `docker` group |

## Setup
`HARTATTACK_CORES=8 J=6 scripts/setup_server.sh`: upstream Hartbreaker 414d2f5; images `base:v1`
(15 min), `run:v1` (7 min), `naxriscv:v1` (18 min). NaxRiscv in the image: master 9f452d5
(2026-01-23); upstream's Dockerfile also clones master unpinned. `patches/hartbreaker-aca.patch`
applied. No Rocket/Chipyard.

### Problems fixed (script fixes, committed)
| Problem | Fix |
|---|---|
| NixOS has no `/bin/bash`: every `#!/bin/bash` script fails with "No such file or directory" | our scripts use `#!/usr/bin/env bash`; `run_campaign.sh` runs upstream's `run_docker.sh` through `bash` |
| No `python3` on the NixOS host (needed by `build_images.sh`, `progress.py`, `classify_run.py`, `watch_campaign.sh`) | host-only, no repo change: Python from nix, GC-rooted at `.venv/python3` (gitignored), on PATH |
| `groupadd --gid 100` fails in ubuntu:22.04 (GID 100 = `users`, the NixOS user's group) | `build_images.sh` patches `groupadd -o` |
| RISC-V toolchain download (450 MB) hung on an unreachable GitHub CDN node; wget waits 15 min (read) / ~2 min (connect) | `build_images.sh` patches `wget --timeout=60 --tries=20 --continue` |
| Docker 29 lists images as `base:v1`; the final `grep "^(base\|run\|naxriscv) "` failed and `set -e` ended `setup_server.sh` before the cfg copy and patch | format-independent check (`--format "{{.Repository}}:{{.Tag}}"`); remaining two setup steps run by hand |
| `campaign.py` labelled every failed RTL run `rtl_timeout` (upstream prefix, see above) | outcomes split into `rtl_timeout` (10-min limit), `rtl_nocommit` (NaxRiscv watchdog: "Nax didn't commited anything since too long"), `rtl_fail` (other); all are bug outcomes |
| No way to run the profile without the N2 trigger | `campaign.py --no-clint-tolerance` (control: MSIP via `sw`); recorded as `clint_tolerance` in the run's meta line |

Docs corrected: `campaigns/naxriscv/config.json` (N2 description, signal) and `notes/n1_status.md`
(N1/N2 naming question resolved).

## Runs
All runs: profile `naxriscv_int` (2 harts, `cfg_int.json`), seeds from 5000000.

| run | CLINT flag | workers | programs | wall | result |
|---|---|---|---|---|---|
| `n2smoke` | on (upstream) | 1 | 2 (5000000-01) | 11.7 min | 2/2 N2 (recorded before the outcome split as `rtl_timeout`; really 1 `rtl_timeout` + 1 `rtl_nocommit`) |
| `n2smoke_sw` | off | 2 | 2 (5000000-01) | 2.3 min | 2/2 pass |
| `n2a` | off (control) | 4 | **315** (5000000-314) | 5.62 h (04:20:48-09:58:00) | **315 pass** |
| `n2b` | on (upstream) | 4 | **56** (5000000-55) | 1.03 h (10:03:53-~11:06) | **54 `rtl_nocommit` + 2 `rtl_timeout`, 0 pass** |

`analysis/classify_run.py`: `n2a` SUMMARY pass=315; `n2b` SUMMARY rtl_nocommit=54, rtl_timeout=2.

**Seed-for-seed A/B:** the 56 seeds 5000000-5000055 pass in `n2a` (`sw`) and all fail in `n2b`
(`sb`). The store width is the only difference.

### Every rtl_timeout and its solo retry (`--workers 1 --max-programs 1`, upstream settings)
| seed | run | dur | retry run | retry result | verdict |
|---|---|---|---|---|---|
| 5000000 | `n2b` (also `n2smoke`) | 602.8 s | `retry5000000` | rtl_timeout, 601.6 s | **N2 candidate (confirmed)** |
| 5000027 | `n2b` | 604.8 s | `retry5000027` | rtl_timeout, 602.6 s | **N2 candidate (confirmed)** |

No rtl_timeout was a load or timing artefact.

### Root cause in the raw traces (seeds rerun by hand with trace kept, `run-data/diag/`)
| seed | first CLINT write | then | why this outcome |
|---|---|---|---|
| 5000000 | hart 1: 1-byte store to 0x10010000 (hart 0's MSIP) | `rv trap 1 0 7` (store access fault at 0x10010000); handler at 0x80031504 traps on itself ~7000 times; hart 0 spins on 0x80180018 waiting for the IPI | loop keeps committing: hits the 10-min limit |
| 5000001 | hart 1: same | store access fault, then repeated instruction access faults | no commits: watchdog |
| 5000027 | hart 1: same | store access fault on the same `sb` **100,709 times** (handler returns to it) | loop keeps committing: 10-min limit |
| 5000010, 5000041, 5000055 | hart 0: 1-byte store to 0x10010004 (hart 1's MSIP) | `rv trap 0 0 7` at 0x10010004, then 832 instruction access faults | no commits: watchdog |

So `rtl_timeout` and `rtl_nocommit` are the same N2 fault. Which limit catches it depends only on
whether the program's recovery loop still commits instructions. In `n2a` traces (299 checked) all
6,628 CLINT writes are 4-byte `sw` with no bus error.

### Time to first N2
| | first N2 | wall clock | core-hours (workers x wall) |
|---|---|---|---|
| `n2smoke` (1 worker) | seed 5000000, program 1 | 10.0 min | 0.17 |
| `n2b`, any N2 outcome | seed 5000001 (`rtl_nocommit`) | 4.2 min | 0.28 |
| `n2b`, first `rtl_timeout` (confirmed by retry) | seed 5000000 | 10.0 min | 0.67 |

Paper (Fig. 15): ≈ 0 core-hours. Every program triggers N2 at its first IPI or MSIP clear, so the
time to exposure is just the time to run one program into a limit.

## What went wrong on the way (and was corrected)
- After the smoke test I misread upstream's flag ("tolerate") as avoiding a known CLINT quirk, called
  the 2 smoke hits artefacts, and ran the 5.6 h `n2a` with `--no-clint-tolerance`. It found nothing
  (315 pass). The paper (Table IV, §V-D) and issue #142 show the flag is the N2 trigger and the smoke
  hits were N2. `n2a` is kept as the control run; `n2b` was then run with upstream's settings.
- `n2a` was launched four times within the first 10 minutes (seed offset changed 6000000 -> 5000000,
  end time changed 07:30 -> 08:00 -> 10:00). Each stopped run's partial data was deleted; the run
  in this report is the last launch (04:20:48).
- A manual diagnostic rerun (seed 5000027) outlived its `timeout 660`: `timeout` only signals the
  `docker run` client, the container ignored it. Removed by hand with `docker rm -f` (the same
  orphan issue that `patches/hartbreaker-aca.patch` handles inside Hartbreaker).

## Load and health
- One program alone: ~2.3 min (sbt + elaboration ~10 s, Verilator compile ~50 s on 5-7 cores, then
  single-threaded simulation). With 4 workers: median 4.3 min (max 4.6 min in `n2a`), far below the
  10-min limit. The machine is CPU-bound: ~55 programs/hour.
- The 4 workers start in lockstep (4 compiles at once) and drift apart by 15-20 s per round.
- RAM (sampled each minute, `run-data/n2a_resources.txt`, `n2b_resources.txt`): average available
  3.4-4.6 GB, no upward trend; minimum 850 MB (`n2a`) and 697 MB (`n2b`) when compile bursts overlap.
  Swap 1.5-3 GB allocated, no sustained swap-out (vmstat). No orphaned simulator containers, no
  leftover tmp dirs, no `error` outcomes.

## Interrupt coverage in the control run (`n2a`, 299 traces)
Every program writes the CLINT (~22 writes each, all `sw`), but only 230 interrupts were taken in
total (all machine software interrupts, cause 3; ~0.8 per program) and 121 programs (40%) took none.
Not relevant to N2 (which fires on the write itself), but relevant if this profile is used to look for
interrupt-timing bugs.

## Files (run-data/ is not committed)
- `run-data/campaigns/naxriscv_int/{n2smoke,n2smoke_sw,n2a,n2b,retry5000000,retry5000027}.jsonl`,
  `failures/<run>_seed*.txt`
- `run-data/traces/n2a/` (raw traces + ELFs of the control run), `run-data/elfs/` (ELFs of the failed
  programs)
- `run-data/diag/s<seed>/` (hand reruns with trace kept: 5000000, 5000001, 5000010, 5000027, 5000041,
  5000055)
- `run-data/n2a_resources.txt`, `n2b_resources.txt`
