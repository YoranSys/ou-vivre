# Tasks

Future work: start only after the owner approves publishing a public repository.

## 1. Repository

- [ ] 1.1 Update `.gitignore` so `web/public/<dep>/` and `territories.json` are versioned while `data/`, `node_modules/` and `web/dist/` stay ignored; verify `git status` lists the per-territory GeoJSON and no file from `data/`
- [ ] 1.2 `git init` and first commit; verify no file over 50 MB is committed (`git ls-files | xargs du -m | sort -n | tail`)

## 2. Build for Pages

- [x] 2.1 Set `base: './'` in `web/vite.config.ts`; verify `npm run build && npx vite preview --base /ouvivre/` loads the map and a territory switch works
- [x] 2.2 Add a visible credits line (OSM ODbL, INSEE, DGFiP/Etalab DVF, Éducation nationale); verify it is visible on load

## 3. Compact cell format

- [x] 3.1 Write the binary encoder in `pipeline/src/ouvivre/export_bin.py` (header + columns per design D4); verify a pytest round trip against the GeoJSON export on Guyane, nulls included
- [x] 3.2 Write the browser decoder in `web/src/cells.ts` that rebuilds the squares from the grid position; verify a vitest round trip on a small fixture and that the map shows the same states as with GeoJSON
- [x] 3.3 Measure Guyane and Guadeloupe: raw binary, gzip, Brotli sizes and decode time; choose the compression path (in-browser Brotli or raw + Pages gzip) and record the numbers in design.md
- [x] 3.4 Switch the export and the app to the binary files and keep GeoJSON behind a flag; verify the recolour stays under 200 ms

## 4. Workflow

- [x] 4.1 Add `.github/workflows/pages.yml`: checkout, Node 24, `npm ci`, `npm test`, `npm run build` in `web/`, 50 MB size guard, upload-pages-artifact, deploy-pages; verify with `actionlint` or a first run on the repository
- [ ] 4.2 Create the public GitHub repository, enable Pages (source: GitHub Actions) and push; verify the Pages URL loads Guyane and Guadeloupe

## Workflow follow-up

- Archive the change once the site is live and checked.
