# Spec Delta

## MODIFIED Requirements

### Requirement: Territory selector
The map SHALL let the user search and switch between the territories that have data (the mainland departments, Guadeloupe, Martinique, Guyane and La Réunion), by name, department code or region, keeping the criteria. The territory SHALL be stored in the URL.

#### Scenario: Switch to Guadeloupe
- **WHEN** the user picks Guadeloupe in the selector
- **THEN** the map shows Guadeloupe cells and markers with the same criteria, and the URL holds `dep=971`

#### Scenario: Search by region
- **WHEN** the user types "pays de la loire" in the selector
- **THEN** the list shows Loire-Atlantique, Maine-et-Loire, Mayenne, Sarthe and Vendée
