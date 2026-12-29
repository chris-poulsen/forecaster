# 12. Forecast series can be weekly or quarterly

**Status:** Proposed, December 2026. Extends [decision 9](0009-forecast-series-are-entries-in-one-list.md)

## Context

Unemployment claims are weekly and personal income is quarterly. Both beat "no change" with the one
method ([decision 10](0010-one-method-for-any-series.md)), but saving and the app assumed months.

## Decision

- A series takes its frequency from the catalogue. It sets how far ahead a base case goes: 52 weeks,
  24 months or 4 quarters.
- Saved values keep the column `month`, which now holds the first day of the period. Renaming it
  would mean changing tables that cannot be rebuilt.
- Money is saved in the source's unit and shown in dollars.

## Consequences

- Another weekly, monthly or quarterly series by state needs one entry in `targets.py` and a way to
  read it from local files.
- Scenarios and the state by state track record still need monthly figures.
- Quarterly series look only a year ahead, until a method handles growth over longer.
