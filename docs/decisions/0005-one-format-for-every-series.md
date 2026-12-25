# 5. One format for every data series

**Status:** Accepted, December 2026

## Context

A useful forecast needs many more data series than claims and SNAP. Each of those has its own table, period column and publication delay, so every new source would need changes throughout the code.

## Decision

Keep every series in one `observations` table: series, region, period and value. Describe each one in a catalogue in the code, with its unit, frequency, publication delay, category and terms. A new series needs a catalogue entry and a reader.

Load figures that are not seasonally adjusted where there is a choice, because adjusted figures are recalculated using later periods.

## Consequences

- Drivers can be compared with outcomes without special code for each source.
- One source failing no longer stops the others.
- Claims and SNAP are stored twice until the app reads the shared table.
- Publication delay is one cautious number per series, not the actual release dates.
