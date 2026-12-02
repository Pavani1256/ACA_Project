#!/usr/bin/env python3
"""Restricted Hartbreaker (hartattack) fuzzing campaign driver.

Installed into <hartbreaker>/hartattack/tests/restricted_campaign/main.py by
install_into_upstream.sh and run inside the upstream `run` container. It reuses
upstream's program generation + RTL simulation + MCM verification
(gen_new_test_instance / fuzz_single_from_descriptor) and only adds:
  - named profiles (per-CPU runparams, mirroring upstream tests/stats_tte),
  - a time / program budget,
  - one JSON line per tested program (seed, outcome, duration, wall time),
    so analysis/summarize.py can compute throughput and time-to-exposure.

Written against upstream commit 414d2f5 (see README).
"""
import argparse
import json
import multiprocessing as mp
import os
import signal
import sys
import time

from hartattack.fuzzfromdescriptor import (
    fuzz_single_from_descriptor,
    gen_new_test_instance,
)
from hartattack.instgen import ISAInstrClass
import hartattack.runparams as rp
from tests.stats_tte.main import BASE_DISTRIBUTION  # upstream's MCM-fuzzing weights

PER_TEST_TIMEOUT_S = 100 * 60  # same bound upstream uses for solver hangs


def _set_profile(name, args):
    """Set runparams for a profile. Returns (design_name, boosters)."""
    boosters = dict(BASE_DISTRIBUTION)
    rp.NO_FINAL_CHECK = True  # as upstream's TTE runs
    rp.FUZZ_INTERRUPT = False
    rp.SKIP_NO_INTERRUPT = False
    rp.JIT_SCENARIO = False
    rp.FUZZ_MCM = True
    if name == "naxriscv_mcm":  # == upstream configure_design('naxriscv_mcm')
        design = "naxriscv"
        rp.USE_ADDR_REGS = True
        rp.VERIFY_MEMORY_TRACE = "dat"  # Dartagnan backend
        rp.MAX_N_CONSECUTIVE_MEMOPS = 70
        boosters[ISAInstrClass.AMO64] = 0.1
    elif name == "naxriscv_int":  # == upstream configure_design('naxriscv_int'): bug N2
        design = "naxriscv"
        rp.FUZZ_MCM = False
        rp.USE_ADDR_REGS = False
        rp.FUZZ_INTERRUPT = True
        rp.SKIP_NO_INTERRUPT = True
        rp.JIT_SCENARIO = True
        rp.MAX_N_CONSECUTIVE_MEMOPS = 70
        from hartattack.toleratebugs import tolerate_bug_for_bug_timing
        # Despite its name, this flag is the N2 TRIGGER: it makes the generator write the CLINT's
        # MSIP registers with sb instead of sw (geninterruptop.py), and NaxRiscv's CLINT faults on
        # sub-word stores (paper: "CLINT access size restriction (N2)"). Upstream's N2 setting is on.
        # --no-clint-tolerance keeps sw: control run without the trigger (notes/n2_results.md).
        tolerate_bug_for_bug_timing("naxriscv", "n1", not args.no_clint_tolerance)
        return design, boosters  # upstream's TTE weights unchanged (no fence/mem boost)
    elif name == "rocket_mcm":  # control: in-order core, no bug expected
        design = "dualrocket"
        rp.USE_ADDR_REGS = False
        rp.VERIFY_MEMORY_TRACE = None  # upstream's custom solver
        rp.MAX_N_CONSECUTIVE_MEMOPS = 5
    else:
        sys.exit(f"unknown profile {name}")
    if args.max_consecutive_memops is not None:
        rp.MAX_N_CONSECUTIVE_MEMOPS = args.max_consecutive_memops
    # Project focus: shared memory + fences. Upstream's TTE run leaves FENCE ~0.
    boosters[ISAInstrClass.FENCE] = args.fence_weight
    boosters[ISAInstrClass.MEM] = max(boosters[ISAInstrClass.MEM], args.mem_weight)
    boosters[ISAInstrClass.MEM64] = max(boosters[ISAInstrClass.MEM64], args.mem_weight)
    return design, boosters


def classify(ret):
    """Map fuzz_single_from_descriptor's return value to an outcome label."""
    if not isinstance(ret, str):
        return "pass"  # non-str = test completed with no violation
    if "Found MCM violation" in ret:
        return "mcm_violation"  # Dartagnan: observed outcome forbidden by RVWMO
    if "MCM mismatch" in ret:
        return "mcm_hang" if "hang" in ret else "mcm_mismatch"  # custom solver
    # upstream's run_rtl prefixes EVERY failed RTL run with "timeout for testcase:", and its TTE
    # harness counts any of them as N2 ('timeout' in result). Split them by actual cause:
    if "simulation timed out" in ret:
        return "rtl_timeout"  # hit Hartbreaker's 10-minute limit
    if "commited anything since too long" in ret:
        return "rtl_nocommit"  # NaxRiscv's own watchdog: no instruction committed (hang)
    if "timeout for testcase" in ret:
        return "rtl_fail"  # other RTL failure (NO TEST PASS, missing trace, ...)
    if "timeout" in ret.lower():
        return "rtl_timeout"
    return "error"


BUG_OUTCOMES = {"mcm_violation", "mcm_mismatch", "rtl_timeout", "rtl_nocommit", "rtl_fail"}


def main():
    ap = argparse.ArgumentParser(description="Restricted Hartbreaker campaign")
    ap.add_argument("profile", choices=["naxriscv_mcm", "naxriscv_int", "rocket_mcm"])
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--run-id", default="run0", help="label for this run (one JSONL file)")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("HARTATTACK_CORES", 8)))
    ap.add_argument("--budget-hours", type=float, default=1.0)
    ap.add_argument("--max-programs", type=int, default=None)
    ap.add_argument("--seed-offset", type=int, default=0,
                    help="use disjoint offsets (e.g. 1000000*k) for independent runs")
    ap.add_argument("--stop-on-bug", action="store_true")
    ap.add_argument("--fence-weight", type=float, default=0.1,
                    help="FENCE weight (upstream TTE uses ~0; upstream toml uses 0.1)")
    ap.add_argument("--mem-weight", type=float, default=0.5,
                    help="lower bound for MEM/MEM64 weights")
    ap.add_argument("--max-consecutive-memops", type=int, default=None)
    ap.add_argument("--no-addr-fix", action="store_true",
                    help="do not correct Hartbreaker's recorded addresses from the NaxRiscv trace")
    ap.add_argument("--no-clint-tolerance", action="store_true",
                    help="naxriscv_int CONTROL run: keep MSIP writes as sw instead of upstream's "
                         "sb, i.e. do not trigger N2")
    ap.add_argument("--no-keep-traces", action="store_true",
                    help="do not keep raw NaxRiscv traces under run-data/traces/<run-id>")
    args = ap.parse_args()

    design, boosters = _set_profile(args.profile, args)
    out = os.path.join(args.out_dir, args.profile)
    os.makedirs(os.path.join(out, "failures"), exist_ok=True)

    # Our upstream patches (patches/hartbreaker-aca.patch) are switched on by env vars; set them
    # here so pool workers inherit them.
    if design == "naxriscv":
        from hartattack.params.get_designparams import get_design_hartids
        want = 3 if rp.FUZZ_MCM else 2  # fuzzsim.py simulates 3 harts for MCM, 2 for interrupts
        have = len(get_design_hartids(design))
        if have != want:
            sys.exit(f"simulators/naxriscv/cfg.json has {have} hartids, profile {args.profile} "
                     f"needs {want}: use scripts/run_campaign.sh (copies the right cfg)")
        if not args.no_keep_traces:
            os.environ.setdefault("ACA_KEEP_TRACES", os.path.join(
                os.path.dirname(os.path.abspath(args.out_dir)), "traces", args.run_id))
        if rp.FUZZ_MCM and not args.no_addr_fix:
            os.environ.setdefault("ACA_FIX_ADDRS", "1")
            os.environ.setdefault("ACA_ADDR_FIX_LOG", os.path.join(out, f"{args.run_id}_addrfix.jsonl"))
    log_path = os.path.join(out, f"{args.run_id}.jsonl")
    meta = dict(profile=args.profile, design=design, run_id=args.run_id,
                workers=args.workers, fence_weight=args.fence_weight,
                mem_weight=args.mem_weight,
                max_consecutive_memops=rp.MAX_N_CONSECUTIVE_MEMOPS,
                verify=rp.VERIFY_MEMORY_TRACE, use_addr_regs=rp.USE_ADDR_REGS,
                seed_offset=args.seed_offset, budget_hours=args.budget_hours,
                clint_tolerance=(args.profile == "naxriscv_int" and not args.no_clint_tolerance),
                addr_fix=bool(os.environ.get("ACA_FIX_ADDRS")),
                traces=os.environ.get("ACA_KEEP_TRACES"))
    with open(log_path, "w") as f:
        f.write(json.dumps({"meta": meta}) + "\n")

    pool = mp.Pool(args.workers, initializer=signal.signal,
                   initargs=(signal.SIGINT, signal.SIG_IGN))
    t0 = time.time()
    deadline = t0 + args.budget_hours * 3600
    inflight = {}  # seed -> (AsyncResult, start time)
    next_seed = args.seed_offset
    submitted = done = 0
    stop = False

    def submit():
        nonlocal next_seed, submitted
        tp = gen_new_test_instance(design, next_seed, True, custom_boosters=boosters)
        inflight[next_seed] = (pool.apply_async(fuzz_single_from_descriptor, (tp, None)),
                               time.time())
        next_seed += 1
        submitted += 1

    def record(seed, start, ret, outcome=None):
        nonlocal done, stop
        outcome = outcome or classify(ret)
        now = time.time()
        rec = dict(seed=seed, outcome=outcome, dur_s=round(now - start, 2),
                   t_wall_s=round(now - t0, 2), workers=args.workers)
        if outcome != "pass" and isinstance(ret, str):
            fpath = os.path.join(out, "failures", f"{args.run_id}_seed{seed}.txt")
            with open(fpath, "w") as fh:
                fh.write(ret[:200000])
        with open(log_path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        done += 1
        if outcome in BUG_OUTCOMES and args.stop_on_bug:
            stop = True
        print(f"[{rec['t_wall_s']:.0f}s] seed {seed}: {outcome} ({rec['dur_s']}s)", flush=True)

    try:
        while True:
            for seed in list(inflight):
                res, start = inflight[seed]
                if res.ready():
                    try:
                        ret = res.get()
                    except Exception as e:  # worker crashed
                        ret = f"worker exception: {e}"
                    del inflight[seed]
                    record(seed, start, ret)
                elif time.time() - start > PER_TEST_TIMEOUT_S:
                    del inflight[seed]  # worker stays busy; counts as solver timeout
                    record(seed, start, None, outcome="solver_timeout")
            budget_left = time.time() < deadline and not stop
            capped = args.max_programs is not None and submitted >= args.max_programs
            while budget_left and not capped and len(inflight) < args.workers:
                submit()
                capped = args.max_programs is not None and submitted >= args.max_programs
            if not inflight and (not budget_left or capped):
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print("interrupted", flush=True)
    finally:
        pool.terminate()
        pool.join()
    with open(log_path, "a") as f:
        f.write(json.dumps({"end": dict(wall_s=round(time.time() - t0, 2),
                                        programs=done)}) + "\n")


if __name__ == "__main__":
    if "HARTATTACK_ENV_SOURCED" not in os.environ:
        sys.exit("source upstream scripts/env.sh first (run_campaign.sh does this)")
    main()
