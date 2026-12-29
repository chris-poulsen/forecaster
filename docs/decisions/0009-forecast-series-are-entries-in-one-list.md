# 9. Forecast series are entries in one list

**Status:** Proposed, December 2026. The method each series uses is now set by [decision 10](0010-one-method-for-any-series.md)

## Context

SNAP households was the only forecast series, and saving, scenarios and pages assumed it. A second
series, the unemployment rate, differs in ways that matter: rates cannot be added across states,
and the unadjusted figures swing with the time of year.

## Decision

- `targets.py` lists each forecast series with its wording, color, icon, method, how states combine
  and whether it has a season. Loads, backtests and pages read it.
- Each series has its own base-case method, chosen by backtest, and its own scenario files.
- In the app, series are told apart by color, icon and name together. Each has its own scale. They
  share a chart only as change from their latest figure, never on two axes.

## Consequences

- Another monthly series by state needs an entry, a backtest module and, if wanted, scenario files.
- Weekly or quarterly series, or ones without states, need more work.
- Stories, and the SNAP story test, still cover SNAP only.
- Three series colors have been checked for color-blind readers. A fourth needs checking.
