#!/bin/bash
# Build Hartbreaker's base, run and naxriscv Docker images from upstream's Dockerfiles,
# with two fixes for tool drift since upstream's last commit (414d2f5, 2026-05-29):
#  - Spike is pinned to b185929 (2026-05-27): spike master later moved softfloat to a
#    submodule and upstream's plain clone no longer builds.
#  - Java 11 comes from Ubuntu's openjdk-11 package: sdkman no longer lists 11.0.x-tem, so
#    upstream's command installs Java 25, which sbt 1.6 / Scala 2.12.15 cannot run on.
# NaxRiscv is built from master: bug N1 (issue #147) is still open there, no pin needed.
#
# Usage: scripts/build_images.sh            (all three images, ~1-1.5 h)
#        START=naxriscv scripts/build_images.sh   (resume from one image)
#        J=4 scripts/build_images.sh        (parallel make jobs; lower it on small-RAM machines)
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
OUT="${PROJECT_DIR}/scripts/.generated"
mkdir -p "${OUT}"
J=${J:-${HARTATTACK_CORES}}
SPIKE=b18592919966af8a7363f68d37ff0a8fb42898ff
START=${START:-base}
GO=
for d in base run naxriscv; do
  [ "$d" = "$START" ] && GO=1; [ -z "$GO" ] && continue
  sed -E -e "s/make -j ?[0-9]+/make -j$J/g" \
    -e "s#^(RUN git clone https://github.com/riscv-software-src/riscv-isa-sim.git) \\\\#\1 \&\& (cd riscv-isa-sim \&\& git checkout $SPIKE) \\\\#" \
    "${WORKDIR}/docker/Dockerfile.$d" > "${OUT}/Dockerfile.$d"
  python3 - "${OUT}/Dockerfile.$d" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = 'sdk install java $(sdk list java | grep -o "\\b11\\.0\\.[0-9]*\\-tem" | head -1)'
if old in s:
    s = s.replace(old, '(apt-get update && apt-get install -y openjdk-11-jdk-headless)')
    open(p, "w").write(s); print("patched java 11 in", p)
PY
  [ "$d" != base ] || grep -q "git checkout $SPIKE" "${OUT}/Dockerfile.base" || { echo "spike pin failed" >&2; exit 1; }
  echo "=== building $d:v1 $(date +%T) (log: ${OUT}/build_$d.log)"
  docker build --network host --build-arg HARTATTACK_CORES="$J" \
    --build-arg USER_ID="$(id -u)" --build-arg GROUP_ID="$(id -g)" --build-arg WORKDIR="${WORKDIR}" \
    -f "${OUT}/Dockerfile.$d" -t "$d:v1" "${WORKDIR}/docker" > "${OUT}/build_$d.log" 2>&1 \
    || { echo "FAILED $d"; tail -30 "${OUT}/build_$d.log"; exit 1; }
  echo "=== done $d:v1 $(date +%T)"
done
docker images | grep -E "^(base|run|naxriscv) "
