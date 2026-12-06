# Proposal

## Why

The map runs only on the owner's machine (`npm run dev`). The app is already static: drive times are computed offline, and the browser loads only HTML, JS and GeoJSON. GitHub Pages can therefore host it for free, so the map opens from a link without any local setup.

Status: future work. Not started. Publishing makes code and data public and needs the owner's explicit go-ahead.

## What Changes

- Put the project under git, with `data/`, `node_modules/` and generated files ignored.
- Add a GitHub Actions workflow that builds `web/` and deploys `web/dist` (app + per-territory data) to GitHub Pages.
- Keep the data pipeline (Docker, OSRM, national INSEE files) on the owner's machine. Commit only its web output (`web/public/<dep>/`, `territories.json`).
- Make asset paths work under the Pages sub-path (`/<repo>/`).
- Keep source attribution visible (OpenStreetMap ODbL, INSEE, DVF, Éducation nationale).
- Replace the per-territory `cells.geojson` with a compact binary file per department: the cell square is rebuilt from its id, values are 1–2 byte integers, and the file is gzip-compressed (`cells.bin.gz`; measured: Guyane 211 KB against 23.2 MB of GeoJSON). This keeps all of France within GitHub Pages limits (estimate: about 60–100 MB in total, about 1 MB per department, against about 240 MB as GeoJSON + Brotli and about 7 GB raw).

## Capabilities

### New Capabilities

- `static-hosting`: how the map is published as a static site, what it contains, and what stays local.

### Modified Capabilities

None.

## Impact

- New: `.github/workflows/pages.yml`, git repository, public GitHub repository.
- `web/vite.config.ts`: `base` set from the repository name.
- `.gitignore`: stop ignoring `web/public/<dep>/*.geojson` (the published data).
- Pipeline export (`run.py`) writes the binary format; the web app decodes it. The map's behaviour does not change.
