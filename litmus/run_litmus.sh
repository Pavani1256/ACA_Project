#!/usr/bin/env bash
# Run every litmus test through herd7's RISC-V (RVWMO) model and print whether the
# `exists` outcome is reachable ("Observation ... Sometimes/Never").
# Uses a local herd7 if installed, otherwise the Docker image herd7:local
# (build: docker build -t herd7:local -f ../../tools/Dockerfile.herd7 .,
#  i.e. ocaml/opam:ubuntu-22.04-ocaml-4.14 + `opam install herdtools7`).
cd "$(dirname "$0")"
if command -v herd7 >/dev/null; then
  HERD=(herd7)
else
  HERD=(docker run --rm -v "$PWD":/work:Z herd7:local herd7)
fi
for t in *.litmus; do
  printf '%-18s ' "$t"
  "${HERD[@]}" -model riscv.cat "$t" 2>&1 | grep -E "^Observation" || echo "herd7 error"
done
