# Design

## Context

- See proposal.md. The web app is Vite + TypeScript + MapLibre and reads `territories.json` and `<dep>/*.json|geojson` with relative fetches.
- Data per territory: Guyane 22 MB of GeoJSON (38,510 cells), Guadeloupe 17.5 MB (30,873 cells).
- Measured on Guyane `cells.geojson` (2026-12-06): gzip -9 942 KB (24 B/cell), Brotli 11 647 KB (17 B/cell), zstd 19 676 KB. The geometry makes up most of the 573 B per raw cell.
- France estimate: about 12 M cells (13.8 M mainland cells of 200 m, about 85 % within 500 m of a road). GeoJSON: about 7 GB raw, about 240 MB with Brotli. Too large for one file, for the 200 ms recolour, and for browser memory.
- GitHub Pages limits: 1 GB per site, 100 MB per file (git rejects larger files), about 100 GB of traffic per month (soft). The free plan needs a public repository.
- Basemap: OpenFreeMap, free, no key.

## Goals / Non-Goals

**Goals:**
- Free hosting, one link, no server.
- Data refresh = run the pipeline locally, commit `web/public/`, push.

**Non-Goals:**
- Running the pipeline in GitHub Actions (Docker, OSRM, 250 MB of national INSEE files: slow and fragile for no gain).
- Live routing from an arbitrary address. That would need an in-browser router (WebAssembly), which OSRM does not offer. It is a separate product.
- Custom domain, analytics.

## Decisions

### D1. Deploy with the official Pages actions
- `actions/upload-pages-artifact` + `actions/deploy-pages`, triggered on push to `main`.
- The workflow runs `npm ci`, `npm test` and `npm run build` in `web/`, then uploads `web/dist`.
- Rejected: a `gh-pages` branch. It adds a second branch holding build output.

### D2. Data committed, pipeline local
- `web/public/<dep>/` and `territories.json` are versioned. `data/` stays ignored.
- Why: the data changes rarely, and committing it makes every deploy reproducible without Docker.

### D3. Base path
- `vite.config.ts` sets `base: './'` so relative asset and data paths work under `/<repo>/` and locally.

### D4. Binary cell format, one file per department
- Format OVC1 (`pipeline/src/ouvivre/export_bin.py`, browser decoder `web/src/cells.ts`): `OVC1`, uint32 header length, JSON header (department, EPSG, UTM zone, cell size, origin x0/y0, cell count, commune table, exclusion reasons, column list), then one little-endian array per column.
- Columns: grid position `i`, `j` (uint16 from the origin), `com` (index into the commune table), every value column, `excl` (bit field). Each value column takes the smallest unsigned type that fits; the type's maximum means null; proxies keep one decimal (scale 10).
- No geometry: the browser rebuilds each 200 m square from `i`, `j` with an inverse UTM projection (Krüger series, GRS80; vertices shared by neighbours are projected once). Corners are within 2 m of the GeoJSON export (`web/src/cells.test.ts`).
- Measured 2026-12-06:

  | Territory | Cells | GeoJSON | OVC1 raw | gzip -9 | Brotli 11 |
  |---|---|---|---|---|---|
  | Guyane (973) | 38,510 | 23.2 MB | 1,234 KB (32 B/cell) | 211 KB | 139 KB |
  | Guadeloupe (971) | 30,873 | 18.5 MB | 959 KB (31 B/cell) | 128 KB | 108 KB |

  Browser (Chromium, Guyane): gunzip 2 ms, decode and square rebuild 34–61 ms. `JSON.parse` of the GeoJSON takes 30 ms, but its download is 23 MB raw or about 0.94 MB gzip.
- **Decision: gzip.** The file ships as `cells.bin.gz`. The browser checks the gzip magic bytes and decompresses with `DecompressionStream('gzip')` (all current browsers, no WASM, no dependency). When a server already sends `Content-Encoding: gzip` (Vite dev and preview do), the browser has decompressed it and the decoder reads the bytes directly. Brotli would save about 30 % more (139 vs 211 KB), not worth a WASM decoder.
- Debugging: `python -m ouvivre.run --geojson` also writes `cells.geojson`; the app falls back to it when `cells.bin.gz` is missing.
- Rejected: PMTiles vector tiles. They work, but they add tippecanoe and still carry the geometry. Rebuilding the geometry from the grid is simpler and smaller.
- Rejected: keeping GeoJSON for France (about 240 MB compressed, too slow to parse).

### D5. Size guard
- A workflow step fails when any file in `web/dist` exceeds 50 MB.
- With D4 a department file is about 1 MB, far below the limit.

## Risks / Trade-offs

- [Public repository exposes code and data] → only open data is published. Doctor names come from INSEE BPE, which is already open data. Decide before the first push whether to keep them.
- [Binary format is harder to debug than GeoJSON] → keep the GeoJSON export behind a flag, and a round-trip test that compares both.
- [Browser Brotli support varies] → measure; fall back to gzip-served raw binary (still about 3× smaller than GeoJSON + gzip) or a WASM decoder.
- [Traffic over the soft limit] → unlikely for a personal tool. Otherwise move to Cloudflare Pages, which serves the same files.

## Migration Plan

1. `git init`, first commit, create the public repository, push.
2. Enable Pages in the repository settings with source "GitHub Actions".
3. Rollback: disable Pages, or revert the commit and push.

## Open Questions

- Repository name and owner account. This sets the URL only, not the build.
