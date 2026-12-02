#!/usr/bin/env bash
# Prepare the upstream checkout (hartbreaker/, upstream commit 414d2f5):
#  1. apply our patches (patches/hartbreaker-aca.patch), idempotent:
#     - rtlsim/parsesim.py + mcm/dartagnan.py [ACA-addrfix]: correct Hartbreaker's recorded
#       memory addresses from the NaxRiscv trace (env ACA_FIX_ADDRS=1), see notes/addr_mismatch_rootcause.md
#     - rtlsim/fuzzsim.py [ACA-killonto]: remove the simulator container when a simulation times out
#     - rtlsim/fuzzsim.py [ACA]: keep raw NaxRiscv traces (env ACA_KEEP_TRACES=<dir>)
#  2. copy our driver into the tree so it runs inside the `run` container
#     (which only mounts the upstream checkout).
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
P="${PROJECT_DIR}/patches/hartbreaker-aca.patch"
if git -C "${WORKDIR}" apply --reverse --check "$P" 2>/dev/null; then
  echo "upstream patch already applied"
else
  git -C "${WORKDIR}" apply "$P" && echo "applied $P"
fi
D="${WORKDIR}/hartattack/tests/restricted_campaign"
mkdir -p "${D}"
touch "${D}/__init__.py"
cp "${PROJECT_DIR}/scripts/campaign.py" "${D}/main.py"
echo "installed driver -> ${D}/main.py"
