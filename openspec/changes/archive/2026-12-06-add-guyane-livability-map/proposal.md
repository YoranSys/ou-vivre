# Proposal

## Why

Choosing where to live in Guyane means checking many criteria by hand: drive time to schools, shops and an equestrian centre, house prices, and the type of neighbourhood. No tool shows on one map the areas that meet all of them. Guyane is small (14 MB of OSM data, mostly a coastal road network), so the full approach can be built and run on a laptop.

## What Changes

- Add an offline data pipeline that covers Guyane (973) with a 200 m grid and stores, per cell, the car drive time to the nearest amenity of each category.
- Add per-cell area indicators: DVF median price per m² and a census-based "neighbourhood" proxy for safety and neighbours.
- Add exclusion layers that grey out cells near a major road, in or near informal housing, or without road access.
- Add a static web map where the user sets a maximum drive time per amenity and maximum price and proxy values. The map colours the cells that pass and greys out the excluded ones.
- Car only. Times in minutes. Guyane only. The pipeline must accept another territory later without a redesign.

## Capabilities

### New Capabilities

- `travel-time-grid`: the 200 m cell grid and the car drive time from each cell to the nearest amenity of each category.
- `area-indicators`: DVF price and census neighbourhood proxy values attached to each cell.
- `exclusion-zones`: rules that mark a cell as excluded (major road nearby, informal housing, no road access), with the reason.
- `livability-map`: the web map, its filters, and how it shows passing, near-miss and excluded cells.

### Modified Capabilities

None. This is a new project.

## Impact

- New project content: Python pipeline (`pipeline/`), static web app (`web/`), generated data (`data/`, not versioned).
- External data, all open: OSM Guyane extract (Geofabrik), INSEE BPE 2024, geo-dvf (Etalab), INSEE census at IRIS level, and an informal-housing layer still to identify.
- Local tools: Docker (OSRM backend), uv (Python), Node (web app, OpenSpec).
