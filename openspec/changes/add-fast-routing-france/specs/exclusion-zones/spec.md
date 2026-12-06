# Spec Delta

## MODIFIED Requirements

### Requirement: Major road proximity
A cell SHALL be excluded with reason `major_road` when any part of it lies within the road buffer distance of an OSM way tagged `highway=motorway` or `trunk`, or that is a national road: `ref` holding `N <number>` (RN1 and RN2 are tagged `primary` in Guyane) or, in Corsica, a two-digit route territoriale `T 10` to `T 50` (the former national roads). The default buffer SHALL be 150 m and SHALL be set in the pipeline configuration.

#### Scenario: Primary road ignored
- **WHEN** a cell lies 50 m from a `primary` way without a national `ref`, and from no major road
- **THEN** the cell is not excluded for `major_road`

#### Scenario: Cell next to RN1
- **WHEN** a cell edge lies 100 m from the RN1 (`primary`, `ref=N 1`) and the buffer is 150 m
- **THEN** the cell is excluded with reason `major_road`

#### Scenario: Corsican former national road
- **WHEN** a cell edge lies 100 m from the `T 20` (`primary`) and the buffer is 150 m
- **THEN** the cell is excluded with reason `major_road`; a cell 50 m from the branch `T 101` is not

#### Scenario: Buffer changed
- **WHEN** the buffer is set to 50 m and the pipeline reruns
- **THEN** that same cell is no longer excluded for `major_road`
