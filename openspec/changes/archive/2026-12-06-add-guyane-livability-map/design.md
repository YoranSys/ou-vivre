# Design

## Context

- The project folder is empty apart from the OpenSpec setup. See proposal.md for the motivation.
- Guyane's OSM extract is 14 MB (Geofabrik, checked 2026-12-06). Most drivable roads run along the coast (RN1, RN2). Inland communes have no road link.
- Data checked on 2026-12-06:
  - geo-dvf publishes `973.csv.gz` for each year from 2021 to 2025.
  - INSEE does not publish the Filosofi 200 m grid for Guyane (only mainland France, Martinique and La Réunion). The user chose a census proxy for the income criterion.
  - No informal-housing layer was found ready to download. Candidates: GéoGuyane, AUDeG (Observatoire de l'habitat), INSEE `detection-habitat-spontane`.
  - BPE 2024 has coordinates for all territories except Mayotte. Type codes change between years.
- Machine: macOS, 64 GB RAM, Docker CLI (daemon stopped at check time), uv, Node 24.

## Goals / Non-Goals

**Goals:**
- A full pipeline run on Guyane in under 15 minutes on a laptop.
- A static site: one HTML app plus data files, with no backend.
- Territory-agnostic pipeline: a territory is one entry of `config.TERRITORIES` (EPSG, OSM extract, IRIS file, OSRM port), chosen with `OUVIVRE_DEP`. Guyane (973) and Guadeloupe (971) are built.

**Non-Goals:**
- Modes other than car (bus, bike, walking).
- Live data or automatic refresh.
- Territories other than Guyane and Guadeloupe in this change.
- User accounts or saved searches beyond the URL.

## Decisions

### D1. Precomputed grid, not live isochrones
- Choice: compute drive times per cell offline, and filter in the browser.
- Why: instant sliders, and the "near miss" display needs per-cell values, which isochrone polygons do not give.
- Rejected: live isochrones (Valhalla/ORS) + polygon intersection. Slower, and no per-cell values.

### D2. Our own 200 m grid in EPSG:2972
- Choice: generate the grid ourselves (RGFG95 / UTM 22N). Keep only cells within 2 km of a drivable road. Mark cells further than 1 km from a road `no_road_access`.
- Why: INSEE's 200 m grid has no Guyane data. Dropping cells far from roads keeps the dataset small (estimated 50–150k cells).
- Cell id: `973_{x_min}_{y_min}` in metres.

### D3. Routing with OSRM via Docker
- Choice: image `osrm/osrm-backend`, car profile, MLD pipeline, local server.
- Drive time per category: `/table` requests with one batch of cell centres as sources and all amenities of the category as destinations. Keep the minimum per row. Batch size is tuned so URLs stay under the server limit (`--max-table-size` raised).
- Why: Guyane has few amenities per category (tens to a few hundred), so a full table is cheap.
- Snapping: OSRM snaps each cell centre to the nearest road. The road-distance check in D2 runs first, so snapping is never far.

### D4. Amenity sources
| Category | Primary source | Fallback |
|---|---|---|
| Elementary school | BPE 2024 | Annuaire de l'éducation |
| Lycée | BPE 2024 | Annuaire de l'éducation |
| Grocery store | BPE 2024 | OSM `shop=convenience` / `supermarket` |
| Hypermarket | BPE 2024 | OSM `shop=supermarket` with area check |
| Equestrian centre | BPE 2024 sports type, if present | OSM `leisure=horse_riding`, RES |

- Exact BPE codes are read from the BPE 2024 "table de passage" in task 2.1 and written to `pipeline/config/categories.yaml`. They are not guessed here.

### D5. DVF price per commune
- Rules in specs/area-indicators. Commune level because sales per IRIS are too few in Guyane.
- Price per m² = `valeur_fonciere / surface_reelle_bati` per qualifying mutation. Median, not mean.

### D6. Neighbourhood proxy from census IRIS tables
- Choice: latest INSEE census IRIS base tables (activity, education, housing), joined to IRIS contours (IGN Contours…IRIS).
- Indicators: unemployment rate, share of 15+ out of school without a diploma, share of homeowners. Shown separately, not combined into a score, to keep them easy to read.

### D7. Informal-housing layer
- Choice (user, 2026-12-06): INSEE census 2022 per IRIS, `P22_RP_HABFOR / P22_RP` > 10 % flags the whole IRIS. No buffer.
- Rejected: AUDeG bâti spontané 2015 points (GéoGuyane). Unpermitted buildings include ordinary houses: greyed 74 % of Cayenne.

### D8. Web app
- Vite + TypeScript + MapLibre GL JS, no UI framework. OpenFreeMap basemap (free, no key).
- Data: one GeoJSON of cell squares with short property keys, defined once in `schema/cells.json` and read by both pipeline and web (DRY).
- Filtering: compute each cell's state in JS on control change, then push it through `feature-state` (or a regenerated filter expression). No reload of the source.
- Styling: colours, type and controls come from a small set of CSS tokens. The map-state colours derive from the semantic tokens (success, warning, neutral).

### D9. Pipeline stack
- Python 3.12 via uv. Libraries: geopandas, shapely, pyogrio, pandas, requests, pyyaml. OSM roads extracted with `pyosmium` (no system osmium needed).
- Stages are idempotent and cached in `data/` by input checksum: download → grid → amenities → routing → indicators → exclusions → export.

### D10. Near miss and unknown values
- Near miss = exactly one active criterion failed (the user had asked for strict overlap; near misses are shown in a separate colour so they can be ignored).
- Unknown value = criterion met, flagged in the details (see specs/livability-map). Choice made because DVF has many communes with few sales; failing them would hide large areas.

## Risks / Trade-offs

- [BPE has no equestrian category, or misses some centres] → merge OSM `leisure=horse_riding`, dedupe within 300 m, and list the sources in the cell details.
- [No informal-housing layer] → census fallback (D7). It is coarse (IRIS level), and the details say so.
- [Commune-level DVF hides price differences inside Cayenne or Kourou] → show the sale count. Section-level prices are a later change.
- [OSRM speeds on unpaved roads (pistes) are wrong] → accepted for v1. Spot-check Cayenne–Kourou.
- [Census proxy is a weak stand-in for safety] → show the raw indicators and their year, and never call it a safety score in the UI.

## Migration Plan

Not applicable: new project, nothing deployed.

## Open Questions

- Hosting of the static site (local only, or a static host). It does not change the build.
