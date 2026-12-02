#!/usr/bin/env bash
# Project environment. Source this (do not execute) on the server.
# Data/bug dirs live in this repo (outside upstream's tree), so upstream's
# run_docker.sh mounts them. Simulators stay in upstream's default
# <hartbreaker>/simulators because the run container mounts only that tree.
export PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export WORKDIR="${PROJECT_DIR}/hartbreaker"            # upstream checkout
export HARTATTACK_CORES="${HARTATTACK_CORES:-15}"       # set to the server's core count
export HARTATTACK_DATADIR="${PROJECT_DIR}/run-data"
export HARTATTACK_BUGDIR="${PROJECT_DIR}/bug_backup"
mkdir -p "${HARTATTACK_DATADIR}" "${HARTATTACK_BUGDIR}"
# Upstream env.sh honors the overrides above.
source "${WORKDIR}/scripts/env.sh"
