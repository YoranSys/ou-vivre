# Tasks

KISS scope for the first result: Guyane only, one command per side, no GeoParquet, no PMTiles, no territory abstraction.

## 1. Common base (orchestrator)

- [x] 1.1 Create `pipeline/` uv project (Python 3.12, geopandas, shapely, pyogrio, pandas, requests, pyosmium, pytest) and `pipeline/ouvivre/config.py` with constants (EPSG 2972, buffers, URLs); verify `uv run pytest` runs
- [x] 1.2 Write `schema/cells.json`: the cell property keys shared by pipeline and web; verify it parses as JSON
- [x] 1.3 Write the download module and fetch OSM Guyane, BPE 2024, geo-dvf 973 2021–2025 into `data/raw/`; verify a second run downloads nothing
- [x] 1.4 Build the grid (200 m, EPSG:2972, 2 km road band, stable ids) and drivable-road distance; verify tests for id stability and band clipping
- [x] 1.5 Add `.gitignore` and README run commands; verify the commands run as written

## 2. Travel times (agent A)

- [x] 2.1 Write `pipeline/categories.yaml` (id, label, BPE codes, OSM tags) from the BPE 2024 nomenclature, with OSM tags for equestrian centres; the pipeline emits `web/public/meta.json` listing categories so the web builds its controls from it; verify non-zero counts per category in 973 and a test that a new YAML entry yields a new `t_<id>` field
- [x] 2.2 OSRM in Docker (car, MLD) and batched `/table` to the nearest amenity per category, in minutes; verify a mocked-response test and Cayenne–Kourou in 40–70 min
- [x] 2.3 Mark `no_road_access` (centre > 1 km from a road); verify a test on both sides of 1 km

## 3. Area indicators (agent B)

- [x] 3.1 DVF median €/m² per commune per specs/area-indicators; verify tests for a multi-local mutation and a commune with 9 sales
- [x] 3.2 Census IRIS proxy (unemployment, no diploma 15+, homeowners, year); verify a missing value stays null

## 4. Exclusions (agent C)

- [x] 4.1 Major road: motorway/trunk, 150 m buffer; verify the specs/exclusion-zones scenarios as tests
- [x] 4.2 Informal housing: find a polygon source (GéoGuyane, AUDeG, INSEE repo), else census fallback; 200 m buffer for polygons; verify a buffer test and record the source in `pipeline/SOURCES.md`
- [x] 4.3 Keep all reasons per cell; verify a two-reason test

## 5. Web map (agent D)

- [x] 5.1 Vite + TS + MapLibre + OpenFreeMap, loading `web/public/cells.geojson` (fixture first); verify `npm run build`
- [x] 5.2 Controls generated from `meta.json` (one per category, plus price and proxies) with off state, cell states, unknown-as-met, excluded toggle, URL state; verify vitest tests for the specs/livability-map scenarios
- [x] 5.3 Cell details on click; token colours; verify by screenshot

## 6. Integration (orchestrator)

- [x] 6.1 Merge stage outputs into `web/public/cells.geojson` with one `uv run python -m ouvivre.run`; verify the file matches `schema/cells.json`
- [x] 6.2 Run end to end with the user's example criteria; verify pass and near-miss cells show near Cayenne/Kourou and save a screenshot in `docs/`

## 7. Follow-ups

- [x] 7.1 Maternelle and collège categories (drive times recomputed for 973 and 971); student counts for every school type in marker popups (`schools.py`, replaces `lycees.py`); verify `tests/test_schools.py`
- [x] 7.2 Address search with the IGN geocoder, map centred with a pin; verify in the browser for Guyane and Guadeloupe
- [x] 7.3 Reset button for criteria, excluded toggle, amenity types and search; verify in the browser
