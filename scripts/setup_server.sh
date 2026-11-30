#!/bin/bash
# One-time setup on the server: Docker images + the two simulators we use.
# Needs Docker, ~50 GB disk, and several hours (Chipyard build is the slow part).
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "${PROJECT_DIR}"

[ -d hartbreaker ] || git clone https://github.com/comsec-group/hartbreaker hartbreaker

"${WORKDIR}/scripts/build_docker.sh" base
"${WORKDIR}/scripts/build_docker.sh" run

# Rocket control design (builds all Chipyard designs; we only use dualrocket)
"${WORKDIR}/scripts/build_chipyard.sh"

# NaxRiscv: MUST be a pre-fix commit, see build_naxriscv_pinned.sh
"${PROJECT_DIR}/scripts/build_naxriscv_pinned.sh"

# Upstream lists designs by directory name; NaxRiscv runs in its own container,
# so only the directory has to exist.
mkdir -p "${HARTATTACK_SIMULATORS_DIR}/naxriscv"

"${PROJECT_DIR}/scripts/install_into_upstream.sh"
echo "Setup done. Next: scripts/run_campaign.sh <profile>"
