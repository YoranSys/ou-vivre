# exclusion-zones Specification

## Purpose

Marks cells that are unsuitable whatever the filters say (next to a major road, in informal housing), so the map greys them out and states why, and removes cells that are not habitable land near a road.

## Requirements

### Requirement: Major road proximity
A cell SHALL be excluded with reason `major_road` when any part of it lies within the road buffer distance of an OSM way tagged `highway=motorway` or `trunk`, or that is a national road (`ref` starting with `N `; RN1 and RN2 are tagged `primary` in Guyane). The default buffer SHALL be 150 m and SHALL be set in the pipeline configuration.

#### Scenario: Primary road ignored
- **WHEN** a cell lies 50 m from a `primary` way without a national `ref`, and from no major road
- **THEN** the cell is not excluded for `major_road`

#### Scenario: Cell next to RN1
- **WHEN** a cell edge lies 100 m from the RN1 (`primary`, `ref=N 1`) and the buffer is 150 m
- **THEN** the cell is excluded with reason `major_road`

#### Scenario: Buffer changed
- **WHEN** the buffer is set to 50 m and the pipeline reruns
- **THEN** that same cell is no longer excluded for `major_road`

### Requirement: Informal housing
A cell SHALL be excluded with reason `informal_housing` when its IRIS has a share of makeshift dwellings (INSEE census "habitations de fortune", per main residences) above the configured threshold (default 10 %). The source SHALL be listed in the map metadata.

#### Scenario: IRIS above threshold
- **WHEN** a cell lies in an IRIS where 12 % of main residences are makeshift dwellings and the threshold is 10 %
- **THEN** the cell is excluded with reason `informal_housing`

#### Scenario: IRIS below threshold
- **WHEN** a cell lies in an IRIS with 4 % makeshift dwellings
- **THEN** the cell is not excluded for `informal_housing`

### Requirement: Available area
A cell SHALL be removed from the output, not shown even in grey, when its centre is more than 500 m from the nearest drivable road, or lies on water (sea, river, lake).

#### Scenario: Cell far from a road
- **WHEN** a cell centre lies 600 m from the nearest drivable road
- **THEN** the cell is not in the output

#### Scenario: Cell on a river
- **WHEN** a cell centre lies inside an OSM water area or outside the land boundary of the communes
- **THEN** the cell is not in the output

### Requirement: Reasons kept separately
A cell SHALL keep every exclusion reason that applies, not only the first one.

#### Scenario: Two reasons
- **WHEN** a cell is next to a trunk road and intersects informal housing
- **THEN** the cell lists both `major_road` and `informal_housing`
