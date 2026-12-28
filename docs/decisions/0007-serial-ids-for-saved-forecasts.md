# 7. Save forecasts under serial IDs

**Status:** Proposed, December 2026

## Context

Forecasts were not kept. Scenarios need a saved base case to compare with, and every past SNAP
month has already been used in testing, so only forecasts saved before the figures arrive can
show whether a method works.

## Decision

- Each saved forecast gets one serial number, such as F-0042. Its cases sit under it: one Base,
  then U1, U2 and D1, D2. We did not give every case its own number, which would hide which
  scenarios belong to which base case.
- Upside means higher than the base case and downside lower, by the total over all areas and
  months. It says nothing about good or bad.
- Versions have their own table, with a type, a description and who ran each one.
- Saved rows are only added. New figures or methods make a new number.
- Values are stored by case, area and month, with room for a low and high estimate.
- The weekly load saves a base case when the SNAP figures change it, starting with "nothing
  changes".

## Consequences

- Any figure someone quotes can be traced to what was known and which code made it.
- A scenario belongs to one forecast. Reusing it with each new base case needs a separate table
  of scenario definitions, to be added with the scenarios project.
- Numbers may skip, and only one writer should save at a time.
