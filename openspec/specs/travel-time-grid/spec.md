# travel-time-grid Specification

## Purpose

Gives every 200 m cell of a territory the car drive time to the nearest amenity of each category, so the map can filter places by access without routing at query time.

## Requirements

### Requirement: Territory grid
The pipeline SHALL cover with square 200 m cells, in the territory's metric projection (EPSG:2972 for Guyane), the band within 2 km of a drivable road. Areas outside this band have no cells. Each cell SHALL have a stable identifier derived from its coordinates.

#### Scenario: Area far from roads
- **WHEN** a point lies 5 km from the nearest drivable road
- **THEN** no cell covers it

#### Scenario: Stable cell identifiers
- **WHEN** the pipeline runs twice on the same inputs
- **THEN** each cell has the same identifier and geometry in both outputs

### Requirement: Amenity categories
Amenity categories SHALL be defined in one configuration file: id, label, and source selectors (BPE type codes and/or OSM tags). The initial set is nursery school (maternelle), elementary school, collège, lycée, grocery store, hypermarket, equestrian centre, general practitioner, pharmacy. A primary school (BPE C108) counts as both nursery and elementary.

#### Scenario: Category added by configuration
- **WHEN** the user adds a category (for example a pharmacy) to the configuration file and reruns the pipeline
- **THEN** each cell gets a drive time for it and the map shows a control for it, with no code change

#### Scenario: Category source is documented
- **WHEN** a reader opens the category configuration
- **THEN** each category lists its source dataset and the exact codes or tags it selects

### Requirement: Nearest drive time per category
For each road-accessible cell and each category, the pipeline SHALL store the car drive time in whole minutes to the nearest amenity of that category, measured on the road network.

#### Scenario: Amenity reachable
- **WHEN** a cell is road-accessible and at least one amenity of the category is reachable by road
- **THEN** the cell stores the smallest drive time to that category, in minutes

#### Scenario: Amenity not reachable
- **WHEN** no amenity of the category is reachable by road from the cell
- **THEN** the cell stores no value for that category, and the map treats the category as failed

### Requirement: Output dataset
The pipeline SHALL write one cell dataset holding geometry, identifier, drive times, area indicators and exclusion reasons, plus a run manifest with the source file names, dates and checksums.

#### Scenario: Reproducible run
- **WHEN** a reader opens the run manifest
- **THEN** it names every source file used, its download date and its checksum
