# 7. Forecast SNAP households

**Status:** In progress

## What

Forecast the number of households receiving SNAP in each state, six months ahead.

## Why

It is the first series for the general forecasting tool. A good forecast is not expected yet. The
first test is meant to show which data is worth adding.

## What happened

**25 December 2026, first backtest on real data
([#29](https://github.com/chris-poulsen/forecaster/issues/29)).** On the first of each month from
January 2000, it forecast that month and the next five for 50 states and the District of Columbia,
using only months published by then. Average percentage error, where lower is better:

| Forecasts made | No change | Seasonal baseline | Past growth | With claims | With income | With both |
| --- | --- | --- | --- | --- | --- | --- |
| 2000 to 2019 | 5.3 | 5.0 | 5.0 | **4.2** | 4.8 | 4.2 |
| 2020 to 2022 | **6.7** | 10.6 | 8.9 | 13.6 | 8.9 | 13.8 |
| 2023 to June 2025 | **3.7** | 6.2 | 5.1 | 5.3 | 5.1 | 5.2 |
| July 2025 on | **8.6** | 9.7 | 11.0 | 10.8 | 10.6 | 10.7 |
| All | **5.4** | 5.9 | 5.7 | 5.6 | 5.5 | 5.6 |

- **No model is good enough to use.** Since 2020, assuming that nothing changes has beaten them all.
- **Unemployment claims helped until 2019.** They beat the seasonal baseline in 17 of those 20
  years. In 2020 claims jumped far more than SNAP did, and the link broke.
- **Every method missed the recent fall.** Forecasts made since July 2025 put the national total 3%
  to 12% too high, depending on the method and the month they were made.
- **Losing a statewide waiver went with a larger fall.** From June 2025 to September 2026 the
  typical (median) state fell by about 18% if it had a statewide time limit waiver in July 2025 and
  less or none a year later (6 states and territories). It fell by about 11% if it had no waiver in
  either (23). This looks back at few states, so it is a lead and not proof. The largest fall,
  Arizona at 46%, was not explained by it alone.

**25 December 2026, results in the app.** The Forecast tab now shows the test results by state:
errors by period and year, and past forecasts against what happened. The results are saved in
`app/backtest/` by `python app/export_backtest.py`, so they change only when that is run again.

**26 December 2026, How it works page
([#34](https://github.com/chris-poulsen/forecaster/issues/34)).** The Forecast tab explains the
logic in plain language, with diagrams, and marks what works today and what is planned. It is
updated with every change to the logic.

**27 December 2026, tested with stories
([#39](https://github.com/chris-poulsen/forecaster/issues/39)).** The phases of four stories made
the forecasts worse. The results are in [project 8](08-events-and-stories.md).

## Limits

- Claims, income and SNAP are the latest revised figures, so live forecasts would do somewhat worse.
- State unemployment and prices were not tested. They are in Databricks, and this ran on downloaded
  files.
- Waivers and national rule changes were not used in a forecast, because there are too few past
  examples to fit.
- The settings were fixed before looking at any results, and only one version was run. The years to
  September 2026 have now been seen, so later choices need new months to test on.

## Where it stands

Next is measuring how many people each rule change can reach in each state, from USDA's yearly
sample of SNAP households. Pandemic years also need separate treatment before the models are
fitted again.

To repeat the test, run `python -m forecaster.pull` and then `python -m forecaster.backtest.snap`.
