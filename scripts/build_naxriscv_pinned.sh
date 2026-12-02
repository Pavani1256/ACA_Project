#!/usr/bin/env bash
# Build the naxriscv:v1 image at a pinned NaxRiscv commit.
# Upstream's Dockerfile clones NaxRiscv master. The paper's bugs N1/N2 were
# reported and FIXED upstream, so master may no longer exhibit them.
# Set NAX_COMMIT to a commit before the fix (find it in NaxRiscv's history,
# around the paper's bug reports). Without NAX_COMMIT this builds master and
# prints a warning: a clean campaign is then expected, not a failure of the tool.
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

GEN="${PROJECT_DIR}/scripts/.generated"
mkdir -p "${GEN}"
SRC="${WORKDIR}/docker/Dockerfile.naxriscv"
OUT="${GEN}/Dockerfile.naxriscv.pinned"

if [ -z "${NAX_COMMIT}" ]; then
  echo "WARNING: NAX_COMMIT not set; building NaxRiscv master (bugs likely fixed)." >&2
  cp "${SRC}" "${OUT}"
else
  # insert a checkout right after 'cd NaxRiscv' in the clone step
  sed "s#&& cd NaxRiscv \\#\&\& cd NaxRiscv \&\& git checkout ${NAX_COMMIT} \&\& git submodule update --init --recursive \\#" \
    "${SRC}" > "${OUT}"
  grep -q "git checkout ${NAX_COMMIT}" "${OUT}" || { echo "pin patch failed" >&2; exit 1; }
fi

docker build --network host \
  --build-arg HARTATTACK_CORES="${HARTATTACK_CORES}" \
  --build-arg USER_ID="$(id -u)" --build-arg GROUP_ID="$(id -g)" \
  --build-arg WORKDIR="${WORKDIR}" \
  -f "${OUT}" -t naxriscv:v1 "${WORKDIR}/docker"
