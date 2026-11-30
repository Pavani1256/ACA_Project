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

Caveat: upstream's NaxRiscv Dockerfile builds NaxRiscv `master`, and N1/N2 were fixed
upstream. For bug exposure, build a pre-fix commit with `NAX_COMMIT=<sha>`
(`scripts/build_naxriscv_pinned.sh`). We have not yet identified that commit.
Without it, expect a clean NaxRiscv run.

## Steps

1. **Study** the paper and RVWMO (PPO rules, FENCE). Hand-check the litmus tests in `litmus/`.
2. **Server setup**: `scripts/setup_server.sh` clones upstream into `hartbreaker/`
   (gitignored), builds the Docker images, the Rocket simulator and the pinned NaxRiscv image.
   Needs Docker, 16 GB+ RAM, ~50 GB disk, several hours.
3. **Control run (Rocket)**: `scripts/run_campaign.sh rocket_mcm --budget-hours 1`
   Expect no violations.
4. **Main run (NaxRiscv)**: several independent runs with different `--run-id` and
   `--seed-offset` (e.g. 1000000*k):
   `scripts/run_campaign.sh naxriscv_mcm --budget-hours 24 --workers 20 --run-id r0 --seed-offset 0`
   Options `--fence-weight` and `--mem-weight` bias generation toward fences and memory ops.
5. **Summarize**: `python analysis/summarize.py run-data/campaigns/naxriscv_mcm --out campaigns/naxriscv/summary.json --plot`
   gives outcome counts, throughput and time-to-exposure per run. Compare with the paper's
   Fig. 11 and Fig. 15. PPO-rule coverage: see `analysis/ppo_coverage.md`.
6. **Triage** any failure in `run-data/campaigns/<profile>/failures/` against the paper's N1
   (Fig. 17/18). Write up in `notes/`.
7. **Legal vs. bug analysis**: `litmus/` (herd7), and the paper's pipeline: trace -> litmus
   test -> `exists` check with Dartagnan. Allowed by RVWMO = legal; forbidden outcome = bug.
   RTL hangs/timeouts flag control-flow (interrupt) bugs.

## What we wrote

| Path | Purpose |
|---|---|
| `scripts/campaign.py` | Driver around upstream's generate + simulate + verify. Profiles, time budget, one JSON line per program. |
| `scripts/run_campaign.sh`, `setup_server.sh`, `build_naxriscv_pinned.sh`, `install_into_upstream.sh`, `env.sh` | Setup and launch glue. |
| `analysis/summarize.py` | Outcome counts, throughput, time-to-exposure, plot. |
| `litmus/` | SB, MP, LB, CoRR and fenced variants, plus herd7 runner. |
| `campaigns/*/config.json` | What each profile runs and why. |

## Status

Code is written but **nothing has been run on the server yet**. Only `summarize.py`
was smoke-tested (on synthetic logs). The driver was written against upstream commit `414d2f5`
by reading its source, so expect small fixes on the first real run. Differences from the
paper: NaxRiscv runs with 3 harts in upstream's setup, and our budget is far smaller than the
paper's.

Upstream code is GPL-3.0; the paper PDF is not committed.
