# 10. One method for any series

**Status:** Proposed, December 2026

## Context

Each forecast series had a base-case method written in after its own backtest. That takes a person
and new code for every series, and cannot work for figures someone uploads. Base cases also had no
range.

## Decision

- `method.py` takes only the figures. It tests four simple methods on up to 240 past dates and uses
  the simplest one whose average miss is within 5% of the best. Public and uploaded series are
  treated alike.
- Misses are shares of the area's average over the year before, so that a zero does not break them.
- The range comes from the chosen method's past misses, the middle 80% at each step ahead.
- The choice is tested too: at each past date it uses only the misses known by then. That result,
  "no change" and how often the range held are saved in the forecast's description.
- With fewer than 12 past dates to test, it uses "no change" and gives no range. A shorter history
  is tested with fewer methods, leaving out those that need years of figures.
- Models with drivers, such as claims, are not in it yet. They have to win the same test first.

## Consequences

- A series needs no method of its own. SNAP and unemployment get the same methods as before.
- The method can change when new figures change the test. The new version says so.
- The range is too narrow in shocks such as 2020, and for SNAP and unemployment it held about 7 in
  10 outcomes over two years, not 8.
- For all states together the app adds up the states' ranges. On past dates that held 73% (SNAP) and
  77% (unemployment) of outcomes over two years.
- The four methods, the 5% rule and the 80% range were set before looking at results. A limit on
  repeated growth, from half to double, was added after one series started from almost nothing.
