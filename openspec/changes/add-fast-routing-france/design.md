# Design

## Context

- Spike (scratchpad, 2026-12-06), against the OSRM times of the current build:

  | Territory | Mean error | Within 2 min | Same verdict at 30 min | Time |
  |---|---|---|---|---|
  | Guyane | 0.5–1.0 min | 93–97 % | 97–100 % | 1 s (OSRM 669 s) |
  | Guadeloupe | 0.35–0.7 min | 96–99 % | 98–100 % | 2 s (OSRM 591 s) |

- Pays de la Loire OSM extract: 357 MB, 3.8 M road nodes, 7.3 M directed edges; graph built in 8 s, Dijkstra 0.5 s with 3,000 sources, peak memory 3.1 GB.

## Goals / Non-Goals

**Goals:** build a region in minutes; keep times within a minute or two of OSRM; no Docker.

**Non-Goals:** turn penalties, traffic lights, ferries, traffic; Mayotte.

## Decisions

### D1. Road graph
- Nodes: OSM nodes of ways with a drivable `highway` tag (`DRIVABLE_TAGS`). Edges: consecutive way nodes, both directions unless one-way (`oneway=yes|1|true|-1`, motorways and roundabouts are one-way by default).
- Edge time = length in the metric CRS / speed. Speed: `maxspeed` × 0.8 when numeric, else the OSRM car-profile default for the class (motorway 90 … service 15 km/h).
- Only strongly connected components of 200 nodes or more take part (islands keep their own network).

### D2. Nearest time
- Per category: one Dijkstra on the reversed graph from all amenity nodes (`min_only`): every node gets its time to the nearest amenity.
- A cell takes the time of the graph node nearest its centre; an amenity sits on the graph node nearest to it. As OSRM, the snap distance adds no time. Minutes are ceiled.
- Bac-level pseudo categories are routed the same way.

### D3. Territory = department, area = department + 40 km
- Overseas (971, 972, 973, 974): the Geofabrik extract of the island or territory.
- Mainland: `osm_dep_<code>.osm.pbf` = bounding box of the department's communes plus 40 km, cut from the France extract (openstreetmap.fr mirror, 14 MB/s against 2 MB/s at Geofabrik) by osmium-tool, 12 extracts per pass, `simple` strategy. Roads cut at the box edge lie 40 km from the department.
- Amenities: BPE of every department whose box meets the buffered box, clipped to it. School facts (bac levels, students) are fetched for the same departments.
- CRS: ETRS89 / UTM zone of the department's centre (EPSG:25830/25831/25832); Réunion is UTM 40 south. The browser decoder handles both hemispheres.
- A department builds in 25–110 s; 6 run in parallel (one core each, about 5 GB each).

### D4. Grid
- Candidate cells cover the department's communes bounding box; a cell is kept when its centre lies within 500 m of a drivable road (STRtree nearest with `max_distance`). Ids, geometry and `road_dist_m` keep their meaning.

### D5. Mainland data
- BPE: points carry their own `EPSG` (2154 on the mainland): reprojected per EPSG to the territory CRS.
- IRIS: `CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01` (42 MB, all mainland), cached once and filtered by department.
- Éducation nationale: the directory uses a 3-digit department code (`044`); the other datasets use `44`.

## Risks / Trade-offs

- [Amenity more than 40 km beyond the border] → a border cell can miss it; such trips exceed the 90 min slider range only in rare cases.
- [No turn or signal penalties] → times slightly shorter in dense towns; measured bias within ±1 min.
- [Large departments recolour slower than the 200 ms target] → Gironde (196k cells): 250–460 ms to idle after a slider move (state 46–59 ms), 3.8 s first draw. Follow-up: evaluate the criteria in a MapLibre paint expression, or split the GeoJSON source.
- [OSRM drops out of the build] → `osrm_check` compares a random sample when a container runs.

## Migration Plan

Rebuild 973 and 971 with the new routing, compare with the OSRM results, then build 972, 974 and the mainland. Rollback: the OSRM code path stays in `osrm_check.py`.
