#!/usr/bin/env bash
# Usage: scripts/run_campaign.sh <profile> [campaign.py options]
#   profiles: naxriscv_mcm (bug N1) | naxriscv_int (bug N2) | rocket_mcm (control)
# Examples:
#   scripts/run_campaign.sh naxriscv_mcm --budget-hours 12 --workers 2 --run-id n1a --seed-offset 1000
#   scripts/run_campaign.sh naxriscv_int --budget-hours 8  --workers 2 --run-id n2a --seed-offset 5000000
# Output: run-data/campaigns/<profile>/<run-id>.jsonl (+ failures/), traces in run-data/traces/<run-id>/.
# Do not run naxriscv_mcm and naxriscv_int at the same time from one checkout: they need
# different simulators/naxriscv/cfg.json (3 vs 2 harts), copied here at launch.
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
"${PROJECT_DIR}/scripts/install_into_upstream.sh" >/dev/null
PROFILE="$1"; shift
mkdir -p "${HARTATTACK_SIMULATORS_DIR}/naxriscv"
case "${PROFILE}" in
  naxriscv_int) cp "${PROJECT_DIR}/campaigns/naxriscv/cfg_int.json" "${HARTATTACK_SIMULATORS_DIR}/naxriscv/cfg.json" ;;
  naxriscv_*)   cp "${PROJECT_DIR}/campaigns/naxriscv/cfg.json"     "${HARTATTACK_SIMULATORS_DIR}/naxriscv/cfg.json" ;;
esac
# via bash: upstream's #!/bin/bash shebang does not exist on e.g. NixOS
bash "${WORKDIR}/scripts/run_docker.sh" run \
  "cd ${HARTATTACK_ROOT} && python3 -u tests/restricted_campaign/main.py ${PROFILE} \
   --out-dir ${HARTATTACK_DATADIR}/campaigns $*"
