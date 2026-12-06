# Tasks

## 1. Fast routing

- [x] 1.1 `routing.py`: road graph (D1) and reversed multi-source nearest time (D2), `scipy` added; verify a pytest on a small hand-made graph (one-way, unreachable, two sources)
- [x] 1.2 `times.py` uses `routing.py`; OSRM code moved to `osrm_check.py` (sample comparison); verify 973 and 971 rebuilt and within 2 min of OSRM for >= 90 % of cells
- [x] 1.3 Grid within 500 m of a road over the department extent (D4); verify `test_grid` and the same available-cell count for 973 and 971

## 2. Area-aware pipeline

- [x] 2.1 Config: area per territory; OSM, roads and water cached per area; verify 973 and 971 unchanged
- [x] 2.2 Mainland sources: BPE reprojected per EPSG, amenities from every area department, IRIS FXX, Éducation nationale department codes; verify pytest
- [x] 2.3 Department table (`scripts/departements.py`), per-department extracts with a 40 km buffer (`scripts/extract_departements.py`), parallel builds (`scripts/build_all.py`); verify all extracts exist
- [x] 2.4 Build Martinique, La Réunion and the 94 mainland departments; verify each build succeeds, the Mayenne/Sarthe border scenario on real data, and a few departments in the browser
- [x] 2.5 Corsica (2A, 2B): built; two-digit `T` roads as national roads; verify `test_exclusions` and the map
