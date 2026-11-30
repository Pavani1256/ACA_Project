#!/bin/bash
# Copy our driver into the upstream tree so it runs inside the `run` container
# (which only mounts the upstream checkout).
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
D="${WORKDIR}/hartattack/tests/restricted_campaign"
mkdir -p "${D}"
touch "${D}/__init__.py"
cp "${PROJECT_DIR}/scripts/campaign.py" "${D}/main.py"
echo "installed driver -> ${D}/main.py"
