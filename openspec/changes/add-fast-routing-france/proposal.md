# Proposal

## Why

OSRM `/table` from every cell to every amenity took 591–669 s for 31–39k cells. A mainland department has 100–200k cells and thousands of amenities per category: hours of routing on this Mac. A multi-source Dijkstra on the OSM road graph gives every road point its time to the nearest amenity in one pass: 1–2 s per territory today, 0.5 s per category on the 3.8 M-node Pays de la Loire graph (spike, 2026-12-06).

## What Changes

- Drive times come from an in-process road graph (OSM, OSRM car-profile speeds) and one reversed multi-source Dijkstra per category. Docker and OSRM leave the build; OSRM stays an optional accuracy check.
- The grid holds only cells within 500 m of a road (the available-area limit); the 2 km band goes.
- Territories: every metropolitan department (96, Corsica included), plus Martinique and La Réunion. A mainland department is routed on its own OSM extract: the department plus 40 km, cut from the France extract with osmium-tool, so drive times and amenities cross department borders.
- Builds run one process per department, several in parallel (scripts/build_all.py).
- Mainland sources: BPE in Lambert-93 reprojected to the department's UTM zone, IGN IRIS FXX, Éducation nationale codes per department; departments without DVF (57, 67, 68) keep unknown prices.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `travel-time-grid`: grid extent, routing method, regional amenity set.
- `livability-map`: territory selector lists about 100 departments and searches them.
- `exclusion-zones`: Corsica's former national roads (`T 10`–`T 50`) count as major roads.

## Impact

- `pipeline/src/ouvivre/`: new `routing.py`; `times.py`, `grid.py`, `config.py`, `amenities.py`, `schools.py`, `indicators.py`, `land.py`, `download.py` changed; `pipeline/osrm/` kept for checks only.
- New dependencies: `scipy` (sparse graph, Dijkstra, KD-tree); osmium-tool (Homebrew) to cut the France extract.
- `pipeline/departements.json` (from `scripts/departements.py`), `scripts/extract_departements.py`, `scripts/build_all.py`.
- `web/public/`: one folder per department, about 1 MB each.
