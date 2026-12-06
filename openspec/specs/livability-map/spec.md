# livability-map Specification

## Purpose

Lets a person set their criteria and see at once, on a map of the territory, the cells that meet all of them, the near misses, and the excluded cells.

## Requirements

### Requirement: Criteria controls
The map SHALL offer one control per criterion: a maximum drive time in minutes for each amenity category, a maximum price per m², a maximum unemployment rate, a maximum share without a diploma, and a minimum share of homeowners. Each control SHALL have an off state that ignores the criterion.

#### Scenario: Criterion turned off
- **WHEN** the user turns off the equestrian centre control
- **THEN** no cell fails because of equestrian centre drive time

### Requirement: Instant update
The map SHALL recolour the cells within 200 ms of a control change, without a server round trip.

#### Scenario: Slider moved
- **WHEN** the user moves the lycée slider from 30 to 20 minutes
- **THEN** the cell colours update within 200 ms on a recent laptop

### Requirement: Cell states
Each cell SHALL show one of four states: pass (all active criteria met), near miss (exactly one active criterion failed), fail (two or more failed), excluded (any exclusion reason). Fail cells SHALL be hidden. Excluded cells SHALL be grey.

#### Scenario: Near miss
- **WHEN** a cell meets every criterion except lycée
- **THEN** the cell shows the near-miss colour

#### Scenario: Excluded cell meets all criteria
- **WHEN** a cell meets every criterion and has reason `major_road`
- **THEN** the cell is grey, not the pass colour

### Requirement: Show excluded cells toggle
The map SHALL offer a toggle that shows excluded cells in their filter state colour, with a grey outline, instead of plain grey. The toggle SHALL be off by default.

#### Scenario: Toggle on
- **WHEN** the toggle is on and an excluded cell meets every criterion
- **THEN** the cell shows the pass colour with a grey outline

### Requirement: Unknown values
A criterion with an unknown value for a cell (no price, no indicator) SHALL count as met, and the cell details SHALL flag it as unknown.

#### Scenario: Unknown price
- **WHEN** a cell has no price and the price filter is on
- **THEN** the price criterion does not fail the cell, and the details show "price unknown"

### Requirement: Cell details
Clicking a cell SHALL show its drive time per category, its price and sale count, its proxy values with census year, its exclusion reasons, and which active criteria it fails and by how much.

#### Scenario: Inspect a near miss
- **WHEN** the user clicks a near-miss cell that fails lycée by 4 minutes
- **THEN** the details show "lycée: 34 min (limit 30, +4)"

### Requirement: Shareable criteria
The current criteria SHALL be stored in the page URL, so the same view opens from a copied link.

#### Scenario: Open a copied link
- **WHEN** the user opens a link copied from another session
- **THEN** the controls and the map show the same criteria

### Requirement: Amenity markers
The map SHALL show each amenity as a marker with its category colour and short letters, and SHALL let the user hide each category independently of the criteria. Hidden categories SHALL be stored in the URL.

#### Scenario: Hide a category
- **WHEN** the user unticks "Pharmacie" in the amenity list
- **THEN** pharmacy markers disappear, the pharmacy criterion is unchanged, and the URL holds `hide=pharmacie`

### Requirement: Lycée results
Clicking a lycée marker SHALL show its name and its latest published bac success rate (general/technological and vocational, with year and value added), or state that results are not published.

#### Scenario: Lycée with both tracks
- **WHEN** the user clicks a lycée with general and vocational results
- **THEN** the popup shows both rates with their year and value added

### Requirement: School student counts
Clicking a maternelle, école, collège or lycée marker SHALL show its number of students at the latest published rentrée (Éducation nationale), with the number of classes for écoles, or state that counts are not published when the school is matched but has no count.

#### Scenario: Collège with a published count
- **WHEN** the user clicks a collège whose latest published count is 581 students in rentrée 2025
- **THEN** the popup shows "Élèves : 581 (rentrée 2025)"

### Requirement: Lycée bac level filter
The lycée drive-time criterion SHALL offer a minimum bac success level (indifferent, 80, 85, 90 or 95 %). With a level set, the criterion SHALL use the drive time to the nearest lycée whose best published rate (general/technological or vocational) reaches that level. The level SHALL be stored in the URL.

#### Scenario: Level 90 %
- **WHEN** the user sets lycée to 30 min with bac ≥ 90 % and the nearest such lycée is 40 min away
- **THEN** the cell fails the lycée criterion by 10 min, even if another lycée is 10 min away

### Requirement: Territory selector
The map SHALL let the user switch between the territories that have data (Guyane, Guadeloupe), keeping the criteria. The territory SHALL be stored in the URL.

#### Scenario: Switch to Guadeloupe
- **WHEN** the user picks Guadeloupe in the selector
- **THEN** the map shows Guadeloupe cells and markers with the same criteria, and the URL holds `dep=971`

### Requirement: Address search
The map SHALL let the user type an address, list matching addresses of the current territory from the IGN Géoplateforme geocoder (Base Adresse Nationale), and centre the map with a pin on the chosen one. Enter SHALL pick the first match. Only the typed text, the department code and the territory centre SHALL be sent to the geocoder.

#### Scenario: Centre on an address
- **WHEN** the user types "12 rue Lallouette Cayenne" in Guyane and presses Enter
- **THEN** the map flies to that address at street zoom and shows a pin there

#### Scenario: Address outside the territory
- **WHEN** the geocoder returns no address whose commune code starts with the territory's department
- **THEN** the list states that no address was found in the territory

### Requirement: Reset criteria
A reset button SHALL restore the default criteria (bac level indifferent), hide excluded cells, show every amenity type and clear the address search. It SHALL keep the territory and the map view.

#### Scenario: Reset after changes
- **WHEN** the user has set lycée to 10 min with bac ≥ 90 %, shown excluded cells and hidden épiceries, then clicks reset
- **THEN** lycée is back to 30 min with any bac level, excluded cells are hidden, épiceries are shown, and the URL holds the default criteria
