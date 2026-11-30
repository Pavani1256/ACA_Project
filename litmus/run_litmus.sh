#!/bin/bash
# Run every litmus test through herd7's RISC-V (RVWMO) model and print whether the
# `exists` outcome is reachable ("Observation ... Sometimes/Never").
# Expected: SB, MP, LB -> Sometimes (legal); SB+fences, MP+fences, CoRR -> Never (forbidden).
# Needs herdtools7 (opam install herdtools7). Not yet run: expectations come from the
# RVWMO rules, so confirm them against herd7's output.
cd "$(dirname "$0")"
for t in *.litmus; do
  printf '%-18s ' "$t"
  herd7 "$t" 2>&1 | grep -E "^Observation" || echo "herd7 error"
done
