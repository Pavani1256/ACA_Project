# Hartbreaker study: multi-hart RISC-V fuzzing

Course project (ACA). We study **Hartbreaker** (Bordier et al., ISCA 2026), run a
restricted fuzzing campaign with the **upstream tool** (not a reimplementation),
and examine how it separates legal non-deterministic outcomes from CPU bugs.
Focus: shared-memory accesses and fences.

## CPUs under test

| CPU | Role | Why |
|---|---|---|
| **NaxRiscv** (out-of-order) | main target | Paper bug N1 (illegal load-load reordering, PPO rule 1) is a shared-memory bug with a short time-to-exposure (roughly 1-4 core-hours, read off the paper's Fig. 15). |
| **Rocket** (`dualrocket`, in-order) | control | Paper found no bugs; a clean run checks that legal outcomes are not flagged. |
| BOOM v4 | optional stretch | Bug B1, but median time-to-exposure ~15 core-hours; likely too long. |

NaxRiscv master still has N1 (issue #147 is open; see `notes/n1_status.md`), so no commit pin
is needed. **N1 has been reproduced** (`notes/n1_hit_seed1030.md`).

## Steps

1. **Study** the paper and RVWMO (PPO rules, FENCE). Hand-check the litmus tests in `litmus/`
   (`litmus/run_litmus.sh`, uses herd7 or the `herd7:local` image from `tools/Dockerfile.herd7`).
2. **Setup** (Linux + Docker, user in the `docker` group, ~50 GB disk, 16 GB+ RAM recommended):
   `scripts/setup_server.sh`. It clones upstream at commit `414d2f5` into `hartbreaker/`
   (gitignored), builds the `base`, `run` and `naxriscv` images (`scripts/build_images.sh`, with
   fixes for Spike and Java drift, ~1-1.5 h), and applies our patches
   (`patches/hartbreaker-aca.patch`). `WITH_ROCKET=1` also builds the Rocket control design (hours).
3. **N1 run (NaxRiscv, memory model)**:
   `scripts/run_campaign.sh naxriscv_mcm --budget-hours 12 --workers 2 --run-id n1a --seed-offset 1000`
4. **N2 run (NaxRiscv, interrupts)**:
   `scripts/run_campaign.sh naxriscv_int --budget-hours 8 --workers 2 --run-id n2a --seed-offset 5000000`
   Do not run 3 and 4 at the same time from one checkout (different simulator cfg).
5. **Monitor**: `python3 scripts/progress.py <run-id> --profile <profile>` (live progress) and
   `scripts/watch_campaign.sh <profile> <run-id>` (one line per problem).
6. **Classify**: `python3 analysis/classify_run.py run-data/campaigns/<profile> <run-id>` sorts every
   program into pass / N1_CANDIDATE / ORDERING / ADDR_MISMATCH / rtl_timeout / error.
7. **Triage** N1 candidates with the raw trace (`run-data/traces/<run-id>/`), as in
   `notes/n1_hit_seed1030.md`; minimise with `analysis/minimize_violation.py` (in the `run` container).
8. **Summarize**: `python analysis/summarize.py run-data/campaigns/<profile> --out ... --plot`
   (throughput, time-to-exposure); compare with the paper's Fig. 11 and Fig. 15.

Memory: each worker needs roughly 2.5-3 GB (sbt/Verilator simulation + Java verifier). Use
`--workers 2` on 8 GB, about (RAM_GB - 2) / 3 otherwise.

## What we wrote

| Path | Purpose |
|---|---|
| `scripts/campaign.py` | Driver around upstream's generate + simulate + verify. Profiles `naxriscv_mcm` (N1), `naxriscv_int` (N2), `rocket_mcm`; time budget; one JSON line per program. |
| `scripts/run_campaign.sh`, `setup_server.sh`, `build_images.sh`, `install_into_upstream.sh`, `env.sh` | Setup and launch glue. |
| `patches/hartbreaker-aca.patch` | Our changes to upstream: address correction from the NaxRiscv trace, removal of timed-out simulator containers, keeping raw traces. |
| `campaigns/naxriscv/cfg.json`, `cfg_int.json` | NaxRiscv simulator config (upstream ships none), 3 / 2 harts. Sources in `cfg_README.md`. |
| `scripts/progress.py`, `scripts/watch_campaign.sh` | Live progress view and watchdog. |
| `analysis/classify_run.py`, `coherence_check.py`, `minimize_violation.py`, `pc_diverge.py`, `summarize.py` | Classification, coherence-cycle check, ddmin of violations, Spike vs NaxRiscv PC comparison, statistics. |
| `litmus/` | SB, MP, LB, CoRR, N1 and fenced variants, plus herd7 runner. |
| `notes/` | Findings: N1 status, triage, address-mismatch root cause, N1 hit. |
| `singularity/` | Untested: running the images with Singularity (e.g. on Turing). |

## Status

- Images build and campaigns run (laptop, 2 workers, ~8-10 min per program).
- **N1 reproduced** (campaign `night1b`, seed 1030, ~4.7 core-hours): `notes/n1_hit_seed1030.md`.
- Hartbreaker reported false MCM violations on NaxRiscv because its recorded addresses did not
  match the generated program (checked against Spike). Fixed by our patch:
  `notes/addr_mismatch_rootcause.md`.
- N2 (`naxriscv_int`) profile is ready; generation tested, campaign not yet run.

Upstream code is GPL-3.0; the paper PDF is not committed.
