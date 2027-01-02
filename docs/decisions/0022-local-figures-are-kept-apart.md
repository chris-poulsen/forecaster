# 22. County and city figures use Census codes and are kept apart

**Status:** Proposed, January 2027

## Context

Organizations work by county or city, and figures were stored only by state or census region. The
app, the forecasts and the event checks all read every row of a series as one state or region. A
county row among them would be counted twice in a total. The history tables cannot be rebuilt.

## Decision

- A county is its 5-digit Census (FIPS) code and a city its 7-digit place code. States keep their
  two-letter codes, and regions their names. The shape of a code says what kind of area it is.
- County and city figures have the columns of `observations` plus `level`, are checked by
  `series.validate_local`, and will be stored in their own table.
- The state and region table, its history and saved forecasts do not change.

## Consequences

- Nothing that works today can break or double count.
- A source with both state and county figures is loaded into two tables.
- Forecasting a county needs code that reads the local table. That is still to build.
- Connecticut has two sets of county codes, and a source may use either.
