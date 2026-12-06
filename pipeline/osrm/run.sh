#!/usr/bin/env bash
# Start osrm-routed (MLD) for a territory in a container named ouvivre-osrm-<dep>. Usage: run.sh [dep] (default 973).
# The port comes from config.TERRITORIES (5000 is held by macOS AirPlay).
set -euo pipefail
DEP="${1:-973}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PORT="$(cd "$ROOT/pipeline" && OUVIVRE_DEP="$DEP" uv run python -c 'from ouvivre.config import T; print(T["port"])')"
docker rm -f "ouvivre-osrm-$DEP" >/dev/null 2>&1 || true
docker run -d --name "ouvivre-osrm-$DEP" -p "$PORT:5000" -v "$ROOT/data/osrm/$DEP:/data" osrm/osrm-backend \
  osrm-routed --algorithm mld --max-table-size 10000 "/data/osm_$DEP.osrm"
