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
  rent and energy prices by census region, because BLS publishes none by state. The first real BLS load succeeded the same day, with 70,266 values.
- **25 December 2026, [#25](https://github.com/chris-poulsen/forecaster/issues/25):** personal
  income, benefits and Medicaid each quarter, and population each year, from BEA.
- **25 December 2026, [#27](https://github.com/chris-poulsen/forecaster/issues/27):** state
  waivers of the SNAP work time limit since 2019, and a list of national rule changes. Two of
  USDA's reports turned out to leave out or repeat a state.
- **25 December 2026, [#31](https://github.com/chris-poulsen/forecaster/issues/31):** monthly
  Medicaid enrollment by state since June 2017. USAFacts, Our World in Data and Google Trends were
  checked too. The agencies they draw on are the better source.

## Where it stands

Jobs, prices, income, population, Medicaid and SNAP rules load. Next is USDA's sample of SNAP
households, which has to be downloaded by hand, and then older state policy choices. Claims and
income have been tested as drivers of SNAP ([project 7](07-forecast-snap.md)).
