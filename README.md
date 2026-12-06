# Où vivre

Map for choosing where to live in France: **https://yoransys.github.io/ou-vivre/**

![Map of the Rhône department](web/public/og.jpg)

- Covers every department of mainland France and Corsica, plus Guadeloupe, Martinique, Guyane and La Réunion.
- Each 200 m cell shows:
  - car drive time to the nearest school (maternelle, élémentaire, collège, lycée), doctor, pharmacy, shop, hypermarket and riding centre;
  - the median DVF property price;
  - INSEE neighbourhood indicators: unemployment, people without a diploma, home owners.
- Cells near major roads or informal housing are greyed out.
- Cells far from a road or on water are dropped.
- You set the limits; the map shows the cells that meet all of them.

## Run

```
cd pipeline && uv sync
export OUVIVRE_DEP=72                                # any code of config.TERRITORIES
uv run python -m ouvivre.run --all                   # downloads sources once, writes web/public/<dep>/
cd ../web && npm install && npm run dev
```

- Build every territory in parallel: `uv run python scripts/build_all.py -j 6`. Mainland extracts are cut from the France OSM file with osmium-tool (`scripts/extract_departements.py`).
- Drive times come from an in-process road graph: OSM roads with OSRM car-profile speeds. Each department is routed with a 40 km margin, so the nearest amenity can lie across a border. No Docker is needed.
- Merge and export only (stages already in `data/stages/`): `uv run python scripts/build_all.py --export-only`.
- Optional accuracy check against OSRM: `bash osrm/prepare.sh $OUVIVRE_DEP && bash osrm/run.sh $OUVIVRE_DEP`, then `uv run python -m ouvivre.osrm_check`.
- Tests: `cd pipeline && uv run pytest`, `cd web && npm test`.

## Deploy

A push to `main` runs `.github/workflows/pages.yml`, which tests the web app, builds it and publishes it to GitHub Pages. The pipeline runs locally; its output in `web/public/` is committed.

## Configure

- Amenity categories: `pipeline/categories.yaml` (BPE codes, OSM tags). A new entry adds a drive time and a map control.
- Buffers and limits: `pipeline/src/ouvivre/config.py`.
- Sources and licences: `pipeline/SOURCES.md`.
- Specs: `openspec/specs/`. Changes in progress: `openspec/changes/`.

## Data and licences

- © OpenStreetMap contributors (ODbL).
- INSEE: BPE 2025 and the 2022 census.
- DGFiP / Etalab: DVF.
- Ministère de l'Éducation nationale.
- IGN: address search.
- Doctors' names are left out of the published data.
