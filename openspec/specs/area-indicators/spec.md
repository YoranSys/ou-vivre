# area-indicators Specification

## Purpose

Attaches property price and a census-based neighbourhood proxy to each cell, so the map can filter places by budget and by the kind of neighbourhood.

## Requirements

### Requirement: DVF median price per m²
Each cell SHALL carry the median price per m² of house and apartment sales in its commune, over the last five full years of geo-dvf data, with the number of sales used.

#### Scenario: Enough sales
- **WHEN** the commune has at least 10 qualifying sales in the period
- **THEN** the cell stores the median price per m² and the sale count

#### Scenario: Too few sales
- **WHEN** the commune has fewer than 10 qualifying sales
- **THEN** the cell stores no price, stores the sale count, and the map shows the price as unknown

### Requirement: Qualifying sales
A qualifying sale SHALL be a mutation of nature "Vente" with exactly one built local of type house or apartment and a non-zero built surface. Mutations with several built locals SHALL be excluded.

#### Scenario: Multi-local mutation excluded
- **WHEN** one mutation covers two apartments
- **THEN** that mutation is not used for the median

### Requirement: Neighbourhood proxy
Each cell SHALL carry census indicators of its IRIS (or commune when the commune has no IRIS split): unemployment rate, share of people aged 15+ out of school without a diploma, and share of homeowners. The source year SHALL be stored.

#### Scenario: Cell inside an IRIS
- **WHEN** a cell centre falls inside an IRIS
- **THEN** the cell stores that IRIS's indicator values and the census year

#### Scenario: Indicator missing
- **WHEN** the census does not publish an indicator for the area
- **THEN** the cell stores no value, and the map shows it as unknown rather than as zero
