# 3. Data explorer app

**Status:** First version built, not yet deployed

## What

A Streamlit app showing SNAP households and unemployment claims by state, with disaster markers
and a searchable list of events.

## Why

To look at the data before modelling it, and to give the later scenario app a place to live.

## What happened

All on 24 December 2026.

- [#15](https://github.com/chris-poulsen/forecaster/pull/15): first version, with claims and
  events. Checked locally and once against Databricks.
- [#16](https://github.com/chris-poulsen/forecaster/pull/16): SNAP households became the opening
  view.

**26 December 2026, menu ([#42](https://github.com/chris-poulsen/forecaster/issues/42)).** The app
now has five pages in two groups, Analyze and Forecast, to make room for stories. The events list
moved from Overview to its own page, and a Data page lists every series.
That page became the Series library in [project 12](12-many-series.md).

## Where it stands

It runs locally. Deployment to Streamlit Community Cloud has not been recorded; see
[Operations](../operations.md). The Track record page shows the SNAP test results
([project 7](07-forecast-snap.md)), and the rest of the app work
is in [project 5](05-markets-and-scenarios.md).
