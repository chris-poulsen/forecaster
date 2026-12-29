# 11. More than one forecast series

**Status:** Built

## What

Forecast the unemployment rate beside SNAP households, and make another series cheap to add. How it
works: [saved forecasts](../forecasts.md) and
[decision 9](../decisions/0009-forecast-series-are-entries-in-one-list.md).

## Why

SNAP was the test series. The tool is meant to forecast whatever matters to an organization.

## What happened

**29 December 2026, unemployment added.** Saved forecasts, scenarios, the backtest and the app now
work from a list of series. The Forecasts page shows each on its own scale, or all as change from
their latest figure.

Plain "no change" did poorly on the unadjusted rate, off by 14.9% on average from 1995 to 2026.
Adding back the usual swing of each month cut that to 10.3%, better than the seasonal baseline
(16.4%) and models using past growth (13.1%) or claims (13.3%). That method was tried after seeing
the first three, so months from now on are its real test. All methods used revised figures, and
every one missed 2020 to 2022 badly.

**29 December 2026, claims and personal income added.** Both use the one method, so neither needed
a method of its own ([decision 12](../decisions/0012-forecast-series-of-any-frequency.md)). On past
dates claims were off by 37% of the usual level a year ahead, against 47% for "no change", and
personal income by 2.5% against 4.4%. The claims forecast is still weak: it starts from one noisy
week, and on current figures its year adds up to 14% less than the year before.

## Where it stands

| Task | State |
| --- | --- |
| Unemployment forecast, two scenarios, backtest | Built. First saved on Databricks as F-0003, 29 December 2026 |
| Stories for unemployment | Not started |
| Unemployment claims and personal income forecasts | Built, not yet run on Databricks |
| Scenarios and a track record for claims and income | Not started |
