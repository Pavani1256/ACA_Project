# Triage: smoke test, seed 0, NaxRiscv (2026-12-01)

**Verdict so far: very likely NOT a NaxRiscv memory-model bug. The violation comes from a
mismatch between the store/load addresses Hartbreaker *expects* and the ones NaxRiscv *used*,
for one address register on hart 1. Root cause not yet settled.**

## What was reported
`scripts/run_campaign.sh naxriscv_mcm --workers 1 --max-programs 3 --run-id smoke`:
seed 0 -> `mcm_violation` (Dartagnan FAIL), seeds 1, 2 -> pass. ~4-6 min per program.
Re-running seed 0 reproduces it exactly (deterministic).

## Checks
1. **Dartagnan semantics.** On our 7 hand-written litmus tests Dartagnan agrees with herd7:
   FAIL = forbidden (SB+fences, MP+fences, CoRR, N1), PASS = legal (SB, MP, LB).
2. **Not a coherence (N1-style) violation.** `analysis/coherence_check.py` finds no
   per-location coherence cycle in the failing litmus test.
3. **Minimal core = one load value.** `analysis/minimize_violation.py` (ddmin with Dartagnan,
   13 calls) shrinks the `exists` clause to `2:x23=33`: hart 2's load from litmus address `a`
   returning value 33 is forbidden on its own, because in the litmus test 33 is only ever
   stored to address `b` (hart 1).
4. **Raw NaxRiscv trace** (kept via the `ACA_KEEP_TRACES` hook, see below):
   - hart 1 stores 0x21 (=33) to **0x8000ac70**; hart 2's load (PC 0x8002dbac) reads 0x21
     from **0x8000ac70**. In hardware this is an ordinary, legal read.
   - Hartbreaker's record says that hart 1 store went to **0x800cc248**.
5. **Systematic for one register.** Comparing every store (Hartbreaker dest vs hardware addr):
   - hart 0, hart 2: all stores where expected.
   - hart 1: all 11 stores Hartbreaker places at 0x800cc248 go to 0x8000ac70 in hardware;
     all others match. These stores use base register `a2` (x12), e.g. PC 0x80000e64 and
     0x80003120 (`sw t2,0(a2)` right before `csrw mtvec; mret`).
6. The address table in the ELF (0x80000368..0x800003b0) is loaded **correctly** by all three
   harts (committed values equal the ELF contents). So `a2` diverges later, through the
   generated register arithmetic/trap code, not at initialisation.

## Possible causes (not yet distinguished)
- **Our `cfg.json` for NaxRiscv** (upstream ships none, see `campaigns/naxriscv/cfg_README.md`)
  does not match the core, so Hartbreaker's internal model takes a different path than the
  hardware (e.g. trap delegation, misaligned handling) and ends up with a different `a2`.
- **A Hartbreaker modelling/translation bug** for NaxRiscv.
- **A real NaxRiscv bug in address/register computation** (not N1). Note: upstream runs the
  NaxRiscv sim with `--no-rvls`, i.e. without the Spike lockstep checker that would catch
  wrong register values.

## Next steps to settle it
1. Run more programs and classify every violation with `coherence_check.py`:
   real N1 hits show a coherence cycle; this class shows none.
2. Re-run seed 0 with Spike lockstep (drop `--no-rvls`, needs rvls in the image) to see if the
   hardware's `a2` diverges from the ISA.
3. Ask the authors (issue on comsec-group/hartbreaker) for their NaxRiscv `cfg.json`.

## Local changes made for triage (upstream checkout, not committed)
- `hartbreaker/hartattack/hartattack/rtlsim/fuzzsim.py`: if `ACA_KEEP_TRACES=<dir>` is set,
  copies each NaxRiscv `tracer.log` and ELF there.
- Artifacts: `run-data/traces/`, `run-data/litmus/step0_928244_naxriscv_0_177_True.litmus`,
  `run-data/triage/smoke_seed0_min.litmus`.
