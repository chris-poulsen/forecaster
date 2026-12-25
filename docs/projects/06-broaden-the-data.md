# 6. Broaden the data

**Status:** In progress

## What

Load many more public data series in one shared format: jobs, prices, income, population, benefit
rules and related programs.

## Why

SNAP is the first series to forecast, but a good forecast is not expected until the things that
move it are in the warehouse too.

## What happened

- **25 December 2026, [#21](https://github.com/chris-poulsen/forecaster/issues/21):** shared
  format and catalogue ([decision 5](../decisions/0005-one-format-for-every-series.md)), and a
  loader for state unemployment and employment. FRED was ruled out because of its terms.
- **25 December 2026, [#23](https://github.com/chris-poulsen/forecaster/issues/23):** food,
  rent and energy prices by census region, because BLS publishes none by state.

## Where it stands

The BLS loader has been tested only on made-up replies, because BLS needs a key that is not set up
yet ([Operations](../operations.md)). Next are income and population.
