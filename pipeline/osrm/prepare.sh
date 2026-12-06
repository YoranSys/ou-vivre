#!/usr/bin/env bash
# Build the OSRM car graph (MLD) of a territory into data/osrm/<dep>/. Usage: prepare.sh [dep] (default 973).
set -euo pipefail
DEP="${1:-973}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
IMAGE=osrm/osrm-backend
OUT="$ROOT/data/osrm/$DEP"
mkdir -p "$OUT"
cp "$ROOT/data/raw/osm_$DEP.osm.pbf" "$OUT/osm_$DEP.osm.pbf"
run() { docker run --rm -t -v "$OUT:/data" "$IMAGE" "$@"; }
run osrm-extract -p /opt/car.lua "/data/osm_$DEP.osm.pbf"
run osrm-partition "/data/osm_$DEP.osrm"
run osrm-customize "/data/osm_$DEP.osrm"
