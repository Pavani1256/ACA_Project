#!/bin/bash
# Usage: scripts/run_campaign.sh <profile> [campaign.py options]
#   profiles: naxriscv_mcm | rocket_mcm   (see campaigns/*/config.json)
# Examples:
#   scripts/run_campaign.sh rocket_mcm   --budget-hours 1
#   scripts/run_campaign.sh naxriscv_mcm --budget-hours 24 --workers 20 --run-id seed0
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
"${PROJECT_DIR}/scripts/install_into_upstream.sh" >/dev/null
PROFILE="$1"; shift
"${WORKDIR}/scripts/run_docker.sh" run \
  "cd ${HARTATTACK_ROOT} && python3 -u tests/restricted_campaign/main.py ${PROFILE} \
   --out-dir ${HARTATTACK_DATADIR}/campaigns $*"
