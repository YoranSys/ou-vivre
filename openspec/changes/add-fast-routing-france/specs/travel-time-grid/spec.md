# Spec Delta

## MODIFIED Requirements

### Requirement: Territory grid
The pipeline SHALL cover with square 200 m cells, in the territory's metric projection (EPSG:2972 for Guyane, EPSG:5490 for Guadeloupe and Martinique, EPSG:2975 for La Réunion, the department's ETRS89 / UTM zone on the mainland), the part of the department within 500 m of a drivable road. Areas farther from a road have no cells. Each cell SHALL have a stable identifier derived from its coordinates.

#### Scenario: Area far from roads
- **WHEN** a point lies 800 m from the nearest drivable road
- **THEN** no cell covers it

#### Scenario: Stable cell identifiers
- **WHEN** the pipeline runs twice on the same inputs
- **THEN** each cell has the same identifier and geometry in both outputs

### Requirement: Nearest drive time per category
For each cell and each category, the pipeline SHALL store the car drive time in whole minutes to the nearest amenity of that category, measured on the OSM road network of the territory's area (overseas: its extract; mainland: the department plus 40 km), with OSRM car-profile speeds. Amenities in that area SHALL count, whatever their department. On a sample of cells, the times SHALL stay within 2 minutes of OSRM for at least 90 % of cells.

#### Scenario: Amenity reachable
- **WHEN** at least one amenity of the category is reachable by road from the cell
- **THEN** the cell stores the smallest drive time to that category, in minutes

#### Scenario: Amenity not reachable
- **WHEN** no amenity of the category is reachable by road from the cell
- **THEN** the cell stores no value for that category, and the map treats the category as failed

#### Scenario: Amenity in the neighbouring department
- **WHEN** a Sarthe cell lies 5 min from a pharmacy in Mayenne and 20 min from the nearest one in Sarthe
- **THEN** the cell stores 5 min
