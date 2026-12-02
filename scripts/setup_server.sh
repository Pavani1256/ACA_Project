#!/usr/bin/env bash
# One-time setup: upstream checkout, Docker images, NaxRiscv simulator config, our patches.
# Needs Docker (user in the docker group), ~50 GB disk, ~1-1.5 h (NaxRiscv only).
# WITH_ROCKET=1 also builds the Chipyard/Rocket control design (many more hours, very large).
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "${PROJECT_DIR}"
HB_COMMIT=414d2f52022d7c4a915ef9950ac42bba999a2910   # upstream commit our patches are written against

if [ ! -d hartbreaker ]; then
  git clone https://github.com/comsec-group/hartbreaker hartbreaker
  git -C hartbreaker checkout -q "${HB_COMMIT}"
fi

# base, run, naxriscv images (Spike pin + Java 11 fixes, see build_images.sh)
"${PROJECT_DIR}/scripts/build_images.sh"

if [ -n "${WITH_ROCKET}" ]; then
  "${WORKDIR}/scripts/build_chipyard.sh"
fi

# Upstream ships no cfg.json for NaxRiscv; ours is copied in by run_campaign.sh per profile
# (3 harts for naxriscv_mcm, 2 harts for naxriscv_int).
mkdir -p "${HARTATTACK_SIMULATORS_DIR}/naxriscv"
cp "${PROJECT_DIR}/campaigns/naxriscv/cfg.json" "${HARTATTACK_SIMULATORS_DIR}/naxriscv/cfg.json"

"${PROJECT_DIR}/scripts/install_into_upstream.sh"
echo "Setup done. Next: scripts/run_campaign.sh <profile> [options]"
