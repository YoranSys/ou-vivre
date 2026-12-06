# Spec Delta

## Purpose

Publishes the map as a free static site on GitHub Pages, so anyone with the link can use it without running the pipeline or a server.

## ADDED Requirements

### Requirement: Static site
The published site SHALL consist only of static files: the built web app, `territories.json` and, per territory, `meta.json`, `cells.bin.gz` and `pois.geojson`. It SHALL need no server-side code and no routing service at run time.

#### Scenario: Open the published link
- **WHEN** a visitor opens the GitHub Pages URL
- **THEN** the map loads with every built territory and works without any request to OSRM or to the pipeline

### Requirement: Deploy on push
A push to the default branch SHALL build the web app and deploy it to GitHub Pages. A failed build SHALL leave the previous site in place.

#### Scenario: Data refresh
- **WHEN** the owner reruns the pipeline locally and pushes the new `web/public/<dep>/` files
- **THEN** the site shows the new data after the workflow succeeds

#### Scenario: Broken build
- **WHEN** `npm run build` or `npm test` fails in the workflow
- **THEN** nothing is deployed and the previous site stays online

### Requirement: Size limits
Each published file SHALL stay under 50 MB, so that git and GitHub Pages accept it with no warning.

#### Scenario: Territory too large
- **WHEN** a file in the built site, such as a territory's `pois.geojson`, exceeds 50 MB
- **THEN** the workflow fails with a message naming the file

### Requirement: Compact cell format
The site SHALL publish cell data as one binary file per department, holding no cell geometry: the browser SHALL rebuild each 200 m square from the cell's grid position. Values SHALL be stored as fixed-size integers (drive time in minutes, 255 = unreachable or unknown). The decoded cells SHALL match the GeoJSON export field for field.

#### Scenario: Round trip
- **WHEN** the pipeline exports a department in both GeoJSON and binary (`cells.bin.gz`)
- **THEN** decoding the binary file gives the same cell ids, squares (to the metre) and values, with unknown values still unknown

#### Scenario: Load only what is visible
- **WHEN** the visitor views one department
- **THEN** the browser downloads that department's file and no other

### Requirement: Attribution
The published page SHALL credit OpenStreetMap contributors (ODbL), INSEE (BPE, census), DGFiP/Etalab (DVF) and Éducation nationale.

#### Scenario: Credits visible
- **WHEN** a visitor opens the map
- **THEN** the credits are visible without opening a popup
